#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["qrcode>=7.4", "pillow>=10"]
# ///
"""离线自测 — 不经 MCP,直接驱动 backend 跑通全链路并断言。

用法:
    cd gateway && uv run selftest.py
会用一个临时 TAKEOUT_CONFIG_DIR(不污染真实订单),依次:
    list_menu → search_menu → create_order → pay_order(出二维码) → confirm_payment → get_order
断言订单最终状态 = paid,并打印每步关键结果。退出码 0 = 全过。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# 用独立临时目录,避免污染 ~/.config/takeout-gateway 的真实订单
_TMP = tempfile.mkdtemp(prefix="takeout-selftest-")
os.environ["TAKEOUT_CONFIG_DIR"] = _TMP

sys.path.insert(0, str(Path(__file__).resolve().parent))

import qr  # noqa: E402
from backends import get_backend  # noqa: E402
from backends.base import BackendError  # noqa: E402

PASS, FAIL = "✅", "❌"
_failures = 0


def check(label: str, cond: bool, detail: str = "") -> None:
    global _failures
    mark = PASS if cond else FAIL
    print(f"{mark} {label}" + (f" — {detail}" if detail else ""))
    if not cond:
        _failures += 1


def main() -> int:
    print(f"[selftest] 临时数据目录: {_TMP}\n")
    b = get_backend("luckin")

    # 1) 菜单
    menu = b.list_menu()
    check("list_menu 返回菜品", len(menu["items"]) > 0, f"{len(menu['items'])} 个商品")

    latte_only = b.list_menu("latte")
    check("list_menu 按分类过滤", all(it["category"] == "latte" for it in latte_only["items"]),
          f"latte={len(latte_only['items'])}")

    # 2) 搜索
    found = b.search_menu("拿铁")
    check("search_menu 命中", found["count"] > 0, f"'拿铁' 命中 {found['count']}")

    # 3) 下单(含规格)
    order = b.create_order([
        {"sku_id": "L001", "qty": 2, "options": {"温度": "冰", "糖度": "少糖", "规格": "大杯"}},
        {"sku_id": "L011", "qty": 1},
    ])
    expect_total = round(19.0 * 2 + 9.9, 2)
    check("create_order 生成订单号", order["order_id"].startswith("LK"), order["order_id"])
    check("create_order 金额正确", order["total"] == expect_total,
          f"{order['total']} == {expect_total}")
    check("create_order 初始状态", order["status"] == "awaiting_payment", order["status"])
    oid = order["order_id"]

    # 4) 支付(出二维码)
    pay = b.pay_order(oid)
    check("pay_order 返回支付链接", pay["pay_url"].startswith("https://"), pay["pay_url"])
    ascii_code = qr.ascii_qr(pay["pay_url"])
    png_path = qr.png_qr(pay["pay_url"], oid)
    check("二维码 ASCII 生成", len(ascii_code) > 0, f"{len(ascii_code)} chars")
    check("二维码 PNG 落盘", Path(png_path).exists(), png_path)

    # 5) 确认支付(mock 扫码)
    confirmed = b.confirm_payment(oid)
    check("confirm_payment 推到 paid", confirmed["status"] == "paid", confirmed["status"])

    # 6) 查单
    got = b.get_order(oid)
    check("get_order 状态一致", got["status"] == "paid", got["status"])

    # 错误路径
    try:
        b.create_order([{"sku_id": "NOPE", "qty": 1}])
        check("非法 sku 应报错", False, "未抛错")
    except BackendError:
        check("非法 sku 应报错", True)

    try:
        b.create_order([{"sku_id": "L003", "qty": 1, "options": {"糖度": "无糖"}}])
        check("非法规格应报错(美式不支持糖度)", False, "未抛错")
    except BackendError:
        check("非法规格应报错(美式不支持糖度)", True)

    print("\n===== 支付二维码预览(冰生椰拿铁 x2 + 厚乳可颂)=====")
    print(ascii_code)
    print(f"PNG: {png_path}")

    print("\n===== 最终订单 JSON =====")
    print(json.dumps(got, ensure_ascii=False, indent=2))

    print()
    if _failures:
        print(f"{FAIL} selftest 失败:{_failures} 项未通过")
        return 1
    print(f"{PASS} selftest 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
