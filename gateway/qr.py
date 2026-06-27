"""二维码渲染 — 把支付链接转成可见/可扫的二维码。

依赖 `qrcode`(在 server.py / selftest.py 的 PEP-723 头里声明,uv 自动装)。
提供两种产物:
  - ASCII 文本:文本客户端(终端、Claude Code)直接能看
  - PNG 文件:写到临时目录,可用手机真实扫描
"""
from __future__ import annotations

import io
import os
from pathlib import Path

import qrcode

_QR_DIR = Path(
    os.environ.get("TAKEOUT_CONFIG_DIR", str(Path.home() / ".config" / "takeout-gateway"))
) / "qr"


def ascii_qr(data: str) -> str:
    """返回二维码的 ASCII 文本表示。"""
    qr = qrcode.QRCode(border=1)
    qr.add_data(data)
    qr.make(fit=True)
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    return buf.getvalue()


def png_qr(data: str, order_id: str) -> str:
    """生成 PNG 二维码写入临时目录,返回绝对路径。"""
    _QR_DIR.mkdir(parents=True, exist_ok=True)
    img = qrcode.make(data)
    path = _QR_DIR / f"{order_id}.png"
    img.save(path)
    return str(path)
