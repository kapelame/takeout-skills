#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.0.0", "qrcode>=7.4", "pillow>=10"]
# ///
"""点外卖 Gateway — MCP server(瑞幸 Luckin 首发)。

把外卖/咖啡平台的「点菜 → 下单 → 扫码支付 → 查单」能力封装成 MCP tools,
让 AI 客户端(Claude Code / Cursor 等)一键点单。

形态:本地 stdio MCP server。后端通过 TAKEOUT_BACKEND 选择(默认 luckin),
当前为 mock 实现(不连真实瑞幸);真实接入时在 backends/ 实现同接口后端即可替换。

运行:
    uv run gateway/server.py            # uv 按上面的内联依赖自动建环境
环境变量:
    TAKEOUT_BACKEND   平台 slug,默认 "luckin"
    TAKEOUT_CONFIG_DIR 订单/二维码/凭证目录,默认 ~/.config/takeout-gateway
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# 让 backends / store / qr 这些 gateway/ 下的模块可被 import(脚本直跑时 sys.path[0]
# 已是本文件所在目录,这里显式补一次,兼容从别处启动)。
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP

import qr
from backends import available_backends, get_backend
from backends.base import BackendError

DEFAULT_BACKEND = os.environ.get("TAKEOUT_BACKEND", "luckin")

mcp = FastMCP("takeout-gateway")


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def _err(e: Exception) -> str:
    return _dumps({"ok": False, "error": str(e)})


def _backend(platform: str | None):
    return get_backend(platform or DEFAULT_BACKEND)


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------
@mcp.tool()
def list_platforms() -> str:
    """列出 gateway 已接入的外卖/咖啡平台 slug 列表。"""
    return _dumps({"ok": True, "platforms": available_backends(), "default": DEFAULT_BACKEND})


@mcp.tool()
def list_menu(category: str = "", platform: str = "") -> str:
    """列出某平台的菜单。

    category: 可选,只看某分类(用空字符串看全部;分类 id 见返回的 categories)。
    platform: 可选,平台 slug,默认用 TAKEOUT_BACKEND(luckin)。
    """
    try:
        return _dumps({"ok": True, **_backend(platform).list_menu(category or None)})
    except Exception as e:  # noqa: BLE001
        return _err(e)


@mcp.tool()
def search_menu(keyword: str, platform: str = "") -> str:
    """按关键词搜菜品(匹配名称/标签/描述),如 keyword="拿铁"。"""
    try:
        return _dumps({"ok": True, **_backend(platform).search_menu(keyword)})
    except Exception as e:  # noqa: BLE001
        return _err(e)


@mcp.tool()
def create_order(items_json: str, platform: str = "") -> str:
    """下单(点菜)。

    items_json: JSON 字符串,形如
        [{"sku_id": "L001", "qty": 1, "options": {"温度": "冰", "糖度": "少糖", "规格": "大杯"}}]
        - sku_id 来自 list_menu/search_menu
        - options 的 key 是规格中文标签(温度/糖度/规格),value 必须是该商品允许的取值
    返回新订单(含 order_id 和 total,status=awaiting_payment)。下单后用 pay_order 出二维码。
    """
    try:
        items = json.loads(items_json)
        if not isinstance(items, list):
            raise BackendError("items_json 必须是 JSON 数组")
        return _dumps({"ok": True, "order": _backend(platform).create_order(items)})
    except json.JSONDecodeError as e:
        return _err(BackendError(f"items_json 不是合法 JSON: {e}"))
    except Exception as e:  # noqa: BLE001
        return _err(e)


@mcp.tool()
def pay_order(order_id: str, platform: str = "") -> str:
    """对订单发起支付,生成**扫码支付二维码**。

    返回支付链接、订单金额,以及二维码的 ASCII 文本(可直接展示)和 PNG 文件路径(可手机扫描)。
    mock 模式下二维码指向占位收银台;扫码不会真正扣款,需调用 confirm_payment 模拟支付成功。
    """
    try:
        pay = _backend(platform).pay_order(order_id)
        ascii_code = qr.ascii_qr(pay["pay_url"])
        png_path = qr.png_qr(pay["pay_url"], order_id)
        return _dumps(
            {
                "ok": True,
                **pay,
                "qr_ascii": ascii_code,
                "qr_png_path": png_path,
                "hint": "扫码或调用 confirm_payment(order_id) 完成支付(mock)",
            }
        )
    except Exception as e:  # noqa: BLE001
        return _err(e)


@mcp.tool()
def confirm_payment(order_id: str, platform: str = "") -> str:
    """[mock] 模拟用户扫码支付成功,把订单状态推到 paid。

    真实接入时,这里应改为查询真实支付状态(轮询/回调)。
    """
    try:
        return _dumps({"ok": True, "order": _backend(platform).confirm_payment(order_id)})
    except Exception as e:  # noqa: BLE001
        return _err(e)


@mcp.tool()
def get_order(order_id: str, platform: str = "") -> str:
    """查询订单当前状态与明细。"""
    try:
        return _dumps({"ok": True, "order": _backend(platform).get_order(order_id)})
    except Exception as e:  # noqa: BLE001
        return _err(e)


if __name__ == "__main__":
    mcp.run()
