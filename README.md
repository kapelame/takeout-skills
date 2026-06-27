# takeout-skills

点外卖 **Gateway** + AI skills 集合 —— 让 AI 一键点菜、扫码支付。

## 目的

把各家外卖/餐饮平台的能力(菜单查询、下单、扫码支付、订单管理)统一封装成一个 **MCP gateway**,AI 客户端(Claude Code / Cursor 等)接上就能「点菜→下单→扫码付款」。首发平台:**瑞幸咖啡**。

## 架构

```
takeout-skills/
├── gateway/           ⭐ MCP server(gateway 本体):7 个 tool,多平台后端可插拔
│   ├── server.py      FastMCP，stdio
│   ├── backends/      base 抽象接口 + luckin_mock(瑞幸 mock)+ 注册表
│   ├── data/          菜单数据
│   ├── store.py qr.py selftest.py mcp_smoketest.py
│   └── README.md      运行 / 注册 / 扩展平台
├── luckin-coffee/     瑞幸点单 skill(SKILL.md)
└── .mcp.json.example  Claude Code 注册示例
```

一句话:`gateway/` 是「菜」端到端的引擎,`<平台>/SKILL.md` 是每个平台的点单说明书。

## 快速开始

```bash
# 全链路自测(列菜单→下单→出二维码→确认支付→查单)
cd gateway && uv run selftest.py
```

注册到 Claude Code:把 `.mcp.json.example` 并入你的 `.mcp.json`(改绝对路径),重启后即可对 AI 说「点两杯冰生椰拿铁少糖」。详见 [`gateway/README.md`](gateway/README.md)。

## 当前收录

| 平台 slug | skill | 状态 |
|---|---|---|
| `luckin-coffee` | 瑞幸点单 | ✅ 可用(**mock 后端**,见下) |

## ⚠️ 关于「真实下单」

瑞幸等平台**没有公开的第三方点单 API**(只有自家 App / 小程序)。当前 gateway 的瑞幸是 **mock 后端**:整套流程(菜单、下单、二维码、支付状态机)都是真的、能跑,但**不连真实瑞幸、不会真扣款、不会真出杯**。

真实接入需走**企业合作 API** 或**逆向小程序私有接口**(灰区,有封号风险)。代码已把后端抽象成统一接口(`gateway/backends/base.py`),真实接入时新增一个 backend 实现并在注册表登记即可,gateway 与 skill 零改动。详见 `luckin-coffee/SKILL.md`。

## 命名约定

每个平台一个子目录,目录名 = 平台 slug,例如 `cha-panda/`、`luckin-coffee/`。新增平台的后端实现放 `gateway/backends/`。
