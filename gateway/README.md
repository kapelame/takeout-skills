# takeout-gateway — 点外卖 Gateway(MCP server)

把外卖/咖啡平台的「点菜 → 下单 → 扫码支付 → 查单」封装成 MCP tools。本地 stdio 形态,AI 客户端(Claude Code / Cursor 等)直接调用。首发平台:**瑞幸咖啡(mock)**。

## 运行

```bash
# 离线自测全链路(最快验证,不经 MCP)
cd /Users/kape/src/takeout-skills/gateway && uv run selftest.py

# MCP 协议层冒烟(以真实 MCP 客户端经 stdio 调 tools)
cd /Users/kape/src/takeout-skills/gateway && uv run mcp_smoketest.py

# 直接当 MCP server 跑(一般由客户端按 .mcp.json 拉起,无需手动)
uv run /Users/kape/src/takeout-skills/gateway/server.py
```

首次 `uv run` 会按脚本头部 PEP-723 内联依赖自动建临时环境装 `mcp`/`qrcode`/`pillow`,**不污染全局**。

## 在 Claude Code 注册

把仓库根 `.mcp.json.example` 的内容并入你的 `.mcp.json`(改成你的绝对路径),重启客户端即可看到 `takeout-gateway` 的 tools。

## Tools

| tool | 作用 |
|---|---|
| `list_platforms()` | 列已接入平台 |
| `list_menu(category, platform)` | 列菜单 |
| `search_menu(keyword, platform)` | 搜菜品 |
| `create_order(items_json, platform)` | 下单 |
| `pay_order(order_id, platform)` | 出扫码支付二维码(ASCII + PNG) |
| `confirm_payment(order_id, platform)` | [mock] 模拟扫码支付成功 |
| `get_order(order_id, platform)` | 查订单 |

`platform` 省略时用环境变量 `TAKEOUT_BACKEND`(默认 `luckin`)。

## 架构

```
server.py (FastMCP, 7 tools)
   └─ backends/__init__.py   注册表 slug→backend + 凭证解析(多平台扩展点)
        ├─ base.py           TakeoutBackend 抽象接口 + BackendError
        └─ luckin_mock.py    瑞幸 mock 实现(菜单 data/luckin_menu.json)
   ├─ store.py               订单持久化 ~/.config/takeout-gateway/orders.json
   └─ qr.py                  支付链接 → 二维码(ASCII + PNG)
```

订单状态机:`awaiting_payment → paid`(mock 下 `confirm_payment` 推进)。

## 新增一个平台

1. `backends/<slug>_xxx.py` 实现 `base.TakeoutBackend` 全部方法
2. `backends/__init__.py` 的 `_REGISTRY` 加一行 `"<slug>": YourBackend`
3. server.py / skill **零改动**,用 `platform="<slug>"` 或设 `TAKEOUT_BACKEND` 即生效

## 配置(环境变量)

| 变量 | 默认 | 说明 |
|---|---|---|
| `TAKEOUT_BACKEND` | `luckin` | 默认平台 slug |
| `TAKEOUT_CONFIG_DIR` | `~/.config/takeout-gateway` | 订单/二维码/凭证目录 |
| `TAKEOUT_<PLATFORM>_TOKEN` | — | 真实后端凭证(mock 不需要) |

## 关于瑞幸真实接入

当前 `luckin` 是 **mock 后端**(本地模拟,不连真实瑞幸、不会真扣款)。瑞幸无公开第三方下单 API;真实接入需走企业合作 API 或逆向小程序(灰区,有风险)。详见 `../luckin-coffee/SKILL.md` 的〈真实接入瑞幸〉。
