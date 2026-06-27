"""瑞幸咖啡 mock 后端。

实现 TakeoutBackend,菜单读自 data/luckin_menu.json,订单走 store.py 持久化。
纯本地模拟,不连任何真实瑞幸服务。真实接入时新建 luckin_real.py 实现同一接口、
在 backends/__init__.py 注册即可替换。
"""
from __future__ import annotations

import json
from pathlib import Path

from .base import BackendError, TakeoutBackend

# store 是 gateway/ 下的顶层模块。server.py / selftest.py 运行时会把 gateway/ 放进
# sys.path[0],故用绝对 import;避免 `from .. import store`(脚本直跑时 backends 无父包会失败)。
import store

_MENU_PATH = Path(__file__).resolve().parent.parent / "data" / "luckin_menu.json"


class LuckinMockBackend(TakeoutBackend):
    slug = "luckin"
    name = "瑞幸咖啡 Luckin Coffee (mock)"

    def __init__(self) -> None:
        with _MENU_PATH.open("r", encoding="utf-8") as f:
            self._menu = json.load(f)
        self._by_sku = {it["sku_id"]: it for it in self._menu["items"]}

    # ---- 菜单 ----------------------------------------------------------------
    def list_menu(self, category: str | None = None) -> dict:
        items = self._menu["items"]
        if category:
            items = [it for it in items if it["category"] == category]
        return {
            "platform": self.name,
            "currency": self._menu["currency"],
            "categories": self._menu["categories"],
            "option_groups": self._menu["option_groups"],
            "items": items,
        }

    def search_menu(self, keyword: str) -> dict:
        kw = (keyword or "").strip().lower()
        if not kw:
            raise BackendError("搜索关键词不能为空")
        hits = []
        for it in self._menu["items"]:
            haystack = " ".join(
                [it["name"], it.get("desc", ""), " ".join(it.get("tags", []))]
            ).lower()
            if kw in haystack:
                hits.append(it)
        return {"keyword": keyword, "count": len(hits), "items": hits}

    # ---- 下单 ----------------------------------------------------------------
    def create_order(self, items: list[dict]) -> dict:
        if not items:
            raise BackendError("订单为空,请至少选择一件商品")

        line_items = []
        total = 0.0
        for raw in items:
            sku_id = raw.get("sku_id")
            qty = int(raw.get("qty", 1))
            options = raw.get("options", {}) or {}
            if qty < 1:
                raise BackendError(f"商品 {sku_id} 数量非法: {qty}")
            sku = self._by_sku.get(sku_id)
            if not sku:
                raise BackendError(f"商品不存在: {sku_id}(用 list_menu/search_menu 查正确 sku_id)")
            self._validate_options(sku, options)
            line_total = round(sku["price"] * qty, 2)
            total += line_total
            line_items.append(
                {
                    "sku_id": sku_id,
                    "name": sku["name"],
                    "unit_price": sku["price"],
                    "qty": qty,
                    "options": options,
                    "line_total": line_total,
                }
            )

        order = {
            "order_id": store.next_order_id(),
            "platform": self.slug,
            "platform_name": self.name,
            "line_items": line_items,
            "total": round(total, 2),
            "currency": self._menu["currency"],
            "status": "awaiting_payment",
            "pay_url": None,
        }
        store.put_order(order)
        return order

    def _validate_options(self, sku: dict, options: dict) -> None:
        """校验用户传的规格在该 sku 的可选项里,且取值合法。"""
        allowed_groups = sku.get("options", [])
        group_defs = self._menu["option_groups"]
        for label, value in options.items():
            # 用户传的是 label(如「温度」),找到对应 group
            group = next(
                (g for g in allowed_groups if group_defs[g]["label"] == label),
                None,
            )
            if group is None:
                raise BackendError(
                    f"{sku['name']} 不支持规格「{label}」(可选: "
                    f"{[group_defs[g]['label'] for g in allowed_groups] or '无'})"
                )
            choices = group_defs[group]["choices"]
            if value not in choices:
                raise BackendError(f"{sku['name']} 的「{label}」取值非法: {value}(可选: {choices})")

    # ---- 支付 ----------------------------------------------------------------
    def pay_order(self, order_id: str) -> dict:
        order = store.get_order(order_id)
        if not order:
            raise BackendError(f"订单不存在: {order_id}")
        if order["status"] == "paid":
            raise BackendError(f"订单 {order_id} 已支付,无需重复支付")
        # mock 收银台链接;真实接入时换成瑞幸真实收银台 URL
        pay_url = f"https://pay.mock.local/luckin/{order_id}?amt={order['total']}"
        order["pay_url"] = pay_url
        order["status"] = "awaiting_payment"
        store.put_order(order)
        return {
            "order_id": order_id,
            "pay_url": pay_url,
            "amount": order["total"],
            "currency": order["currency"],
            "status": order["status"],
        }

    def confirm_payment(self, order_id: str) -> dict:
        order = store.get_order(order_id)
        if not order:
            raise BackendError(f"订单不存在: {order_id}")
        if order["status"] == "paid":
            return order
        if not order.get("pay_url"):
            raise BackendError(f"订单 {order_id} 尚未发起支付,请先调用 pay_order")
        order["status"] = "paid"
        store.put_order(order)
        return order

    def get_order(self, order_id: str) -> dict:
        order = store.get_order(order_id)
        if not order:
            raise BackendError(f"订单不存在: {order_id}")
        return order
