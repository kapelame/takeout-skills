"""Takeout backend 抽象接口。

所有平台后端(瑞幸 mock、日后真实瑞幸、茶颜悦色…)都实现同一个 TakeoutBackend,
gateway/server.py 只面向这个接口编程 → 换后端零改动。

订单状态机:
    created → awaiting_payment → paid
                              ↘ (mock 下 confirm_payment 推到 paid)
"""
from __future__ import annotations

import abc


class BackendError(Exception):
    """后端可预期错误(如 sku 不存在、订单不存在、状态非法)。

    server.py 捕获它并转成结构化错误返回,而不是让 MCP tool 直接抛栈。
    """


class TakeoutBackend(abc.ABC):
    """一个外卖/咖啡平台的下单能力抽象。"""

    #: 平台 slug,如 "luckin"
    slug: str = ""
    #: 平台展示名,如 "瑞幸咖啡"
    name: str = ""

    @abc.abstractmethod
    def list_menu(self, category: str | None = None) -> dict:
        """列菜单。category 为空则返回全部。

        返回 {"platform", "categories": [...], "items": [...], "option_groups": {...}}。
        """

    @abc.abstractmethod
    def search_menu(self, keyword: str) -> dict:
        """按关键词搜菜品(匹配名称/标签/描述)。返回 {"keyword", "items": [...]}。"""

    @abc.abstractmethod
    def create_order(self, items: list[dict]) -> dict:
        """下单。

        items: [{"sku_id": "L001", "qty": 1, "options": {"温度": "冰", ...}}]
        返回完整 order(含 order_id / line_items / total / status=awaiting_payment)。
        sku 不存在或 items 为空 → 抛 BackendError。
        """

    @abc.abstractmethod
    def pay_order(self, order_id: str) -> dict:
        """对订单发起支付,返回收银台支付链接(供生成扫码二维码)。

        返回 {"order_id", "pay_url", "amount", "status"}。
        订单不存在或已支付 → 抛 BackendError。
        """

    @abc.abstractmethod
    def confirm_payment(self, order_id: str) -> dict:
        """[mock 专用] 模拟用户扫码支付成功,把订单推到 paid。

        真实后端这里应改为查询真实支付状态(轮询/回调),签名同。
        """

    @abc.abstractmethod
    def get_order(self, order_id: str) -> dict:
        """查订单。订单不存在 → 抛 BackendError。"""
