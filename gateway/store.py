"""订单持久化 — stdlib only。

订单存到 ~/.config/takeout-gateway/orders.json,保证跨 MCP tool 调用状态连续。
非加密、单用户本地存储;真实多用户托管场景需换成数据库,这里够用且零依赖。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_DIR = Path(
    os.environ.get("TAKEOUT_CONFIG_DIR", str(Path.home() / ".config" / "takeout-gateway"))
)
ORDERS_FILE = CONFIG_DIR / "orders.json"


def _ensure_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_orders() -> dict:
    """读取全部订单 {order_id: order_dict}。文件不存在/损坏则返回空 dict。"""
    if not ORDERS_FILE.exists():
        return {}
    try:
        with ORDERS_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_orders(orders: dict) -> None:
    """原子写回全部订单(先写临时文件再 rename,防写一半损坏)。"""
    _ensure_dir()
    tmp = ORDERS_FILE.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)
    tmp.replace(ORDERS_FILE)


def get_order(order_id: str) -> dict | None:
    return load_orders().get(order_id)


def put_order(order: dict) -> None:
    orders = load_orders()
    orders[order["order_id"]] = order
    save_orders(orders)


def next_order_id() -> str:
    """生成下一个订单号。基于已有订单数自增,避免依赖 time/random(便于测试可复现)。

    格式 LK + 6 位零填充序号,如 LK000001。
    """
    orders = load_orders()
    seq = len(orders) + 1
    # 防止删改后撞号:递增到一个未占用的号
    while f"LK{seq:06d}" in orders:
        seq += 1
    return f"LK{seq:06d}"
