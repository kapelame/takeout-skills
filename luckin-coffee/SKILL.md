---
name: luckin-coffee
description: 用 takeout-gateway(MCP)点瑞幸咖啡:查菜单→下单→出扫码支付二维码→确认支付→查订单。当用户说「点一杯瑞幸」「来杯生椰拿铁」「瑞幸下单」「点杯咖啡」「扫码付咖啡」「luckin 下单」时使用。⚠️ 当前为 mock 后端(本地模拟,不连真实瑞幸、不会真扣款),真实接入见下。
allowed-tools: Bash, Read
---

# luckin-coffee —— 瑞幸点单(经 takeout-gateway MCP)

把瑞幸的「点菜 → 下单 → 扫码支付」封装成 MCP tools,AI 一键点单。本 skill 是**给瑞幸的使用说明**;能力本体在 `gateway/server.py`(MCP server)。

> ⚠️ **现状 = mock 后端**。瑞幸没有公开第三方点单 API,当前 gateway 用本地模拟后端:菜单/订单/支付**全是假的,不会真扣款、不会真出杯**。整套流程(含二维码)是真的、能跑,只有「瑞幸服务器那一端」是模拟的。真实接入见〈真实接入瑞幸〉。

## 选何时用本 skill

| 场景 | 用 |
|---|---|
| 点瑞幸 / 查瑞幸菜单 / 模拟下单付款 | 本 skill(经 takeout-gateway) |
| 点其他平台(茶颜、其他外卖) | gateway 暂只接了瑞幸;新增平台见 `gateway/backends/` |
| 真实下单真实扣款 | **现在做不到**;见〈真实接入瑞幸〉 |

## 怎么用(两种方式)

### A. 在 AI 客户端里(推荐,正常用法)

先注册 MCP server(见仓库根 `.mcp.json.example`),然后直接对 AI 说「点两杯冰生椰拿铁少糖」,AI 会依次调用这些 tool:

| tool | 作用 |
|---|---|
| `list_menu(category="")` | 列菜单(category 空=全部;分类 id 见返回) |
| `search_menu(keyword)` | 搜菜,如 `keyword="拿铁"` |
| `create_order(items_json)` | 下单,见下方 items 格式 |
| `pay_order(order_id)` | 出**扫码支付二维码**(ASCII + PNG 路径) |
| `confirm_payment(order_id)` | [mock] 模拟扫码支付成功 → paid |
| `get_order(order_id)` | 查订单状态 |

`create_order` 的 `items_json`(JSON 字符串):

```json
[{"sku_id": "L001", "qty": 2, "options": {"温度": "冰", "糖度": "少糖", "规格": "大杯"}}]
```

- `sku_id` 来自 `list_menu`/`search_menu`
- `options` 的 key 是规格中文标签(温度/糖度/规格),value 必须是该商品允许取值;美式等无糖度项的商品别传糖度

### B. 命令行直跑(自测/调试,不经 MCP)

```bash
cd /Users/kape/src/takeout-skills/gateway && uv run selftest.py
```

会跑通 列菜单→下单→出二维码→确认支付→查单 全链路并断言,最后打印一张支付二维码 ASCII + 最终订单 JSON。首次运行 uv 会自动装 `mcp`/`qrcode`/`pillow`(零全局安装)。

## 典型对话流程

1. 「瑞幸有什么拿铁?」→ `search_menu("拿铁")`
2. 「来两杯冰生椰拿铁,少糖」→ `create_order('[{"sku_id":"L001","qty":2,"options":{"温度":"冰","糖度":"少糖"}}]')` → 拿到 `order_id` 和金额
3. 「付款」→ `pay_order(order_id)` → 展示二维码(`qr_ascii`)+ PNG 路径
4. (用户扫码)→ `confirm_payment(order_id)` → 订单变 `paid`
5. 「我的订单好了吗」→ `get_order(order_id)`

## 鉴权坐标(固定)

- mock 后端**不需要任何凭证**,开箱即跑。
- 真实后端预留:`$TAKEOUT_LUCKIN_TOKEN` → `~/.config/takeout-gateway/credentials.json` 的 `luckin` 段(解析逻辑见 `gateway/backends/__init__.py` 的 `load_credentials`)。
- 订单/二维码存 `~/.config/takeout-gateway/`(可用 `TAKEOUT_CONFIG_DIR` 改)。

## 真实接入瑞幸(roadmap,本次未做)

瑞幸只有自家 App / 微信·支付宝小程序,无公开第三方下单 API。真要真实下单,三条路:
1. **企业合作 API**(最干净,需商务拿到对接文档+凭证)
2. **逆向小程序私有接口**(用自己登录态 token;违反瑞幸 ToS、有封号风险)
3. 维持 mock(当前)

接入方式:在 `gateway/backends/` 新建 `luckin_real.py` 实现 `base.TakeoutBackend` 同一接口,在 `backends/__init__.py` 注册表把 `"luckin"` 指向它即可,**server.py 与本 skill 零改动**。
