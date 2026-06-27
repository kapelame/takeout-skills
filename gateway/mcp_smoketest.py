#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.0.0"]
# ///
"""MCP 协议层冒烟测试 — 以真实 MCP 客户端经 stdio 启动 server.py 并调用 tools。

用法:
    cd gateway && uv run mcp_smoketest.py
验证:server 能启动、tools 已注册、点单→支付→确认→查单经 MCP 闭环。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent


def _text(result) -> str:
    return result.content[0].text


def _parse(result) -> dict:
    return json.loads(_text(result))


async def main() -> int:
    env = dict(os.environ)
    env["TAKEOUT_CONFIG_DIR"] = tempfile.mkdtemp(prefix="takeout-mcp-")

    params = StdioServerParameters(
        command="uv", args=["run", str(HERE / "server.py")], env=env
    )
    failures = 0

    def check(label, cond, detail=""):
        nonlocal failures
        print(("✅" if cond else "❌") + f" {label}" + (f" — {detail}" if detail else ""))
        if not cond:
            failures += 1

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            expected = {
                "list_platforms", "list_menu", "search_menu",
                "create_order", "pay_order", "confirm_payment", "get_order",
            }
            check("tools 全部注册", expected <= names, f"{sorted(names)}")

            menu = _parse(await session.call_tool("list_menu", {}))
            check("list_menu ok", menu["ok"] and len(menu["items"]) > 0)

            order = _parse(await session.call_tool(
                "create_order",
                {"items_json": json.dumps(
                    [{"sku_id": "L001", "qty": 1, "options": {"温度": "冰"}}])},
            ))
            check("create_order ok", order["ok"], order.get("order", {}).get("order_id"))
            oid = order["order"]["order_id"]

            pay = _parse(await session.call_tool("pay_order", {"order_id": oid}))
            check("pay_order 出二维码", pay["ok"] and "qr_ascii" in pay and pay["qr_png_path"])

            conf = _parse(await session.call_tool("confirm_payment", {"order_id": oid}))
            check("confirm_payment paid", conf["ok"] and conf["order"]["status"] == "paid")

            got = _parse(await session.call_tool("get_order", {"order_id": oid}))
            check("get_order paid", got["ok"] and got["order"]["status"] == "paid")

            # 错误路径经 MCP 也应是结构化错误而非崩溃
            bad = _parse(await session.call_tool("get_order", {"order_id": "NOPE"}))
            check("未知订单结构化报错", bad["ok"] is False and "error" in bad)

    print()
    if failures:
        print(f"❌ MCP 冒烟失败:{failures} 项")
        return 1
    print("✅ MCP 冒烟全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
