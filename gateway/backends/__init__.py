"""Backend 注册表 — gateway 多平台扩展点。

slug → TakeoutBackend 实例。新增平台只需:实现 base.TakeoutBackend、在这里注册一行。

凭证(为真实后端预留):镜像 xaminim 模式,按 $ENVVAR → ~/.config/takeout-gateway/credentials.json
顺序解析。mock 后端不需要凭证,缺省也能跑;真实后端可调用 load_credentials() 取 token。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .base import BackendError, TakeoutBackend
from .luckin_mock import LuckinMockBackend

_CREDENTIALS_FILE = (
    Path(os.environ.get("TAKEOUT_CONFIG_DIR", str(Path.home() / ".config" / "takeout-gateway")))
    / "credentials.json"
)

# slug → 构造器。lazy 实例化,避免导入即读文件。
_REGISTRY: dict[str, type[TakeoutBackend]] = {
    "luckin": LuckinMockBackend,
}

_instances: dict[str, TakeoutBackend] = {}


def get_backend(slug: str) -> TakeoutBackend:
    """取(并缓存)一个平台后端实例。slug 未注册 → BackendError。"""
    if slug not in _REGISTRY:
        raise BackendError(
            f"未知平台: {slug}(已注册: {list(_REGISTRY)})"
        )
    if slug not in _instances:
        _instances[slug] = _REGISTRY[slug]()
    return _instances[slug]


def available_backends() -> list[str]:
    return list(_REGISTRY)


def load_credentials(platform: str) -> dict:
    """为真实后端取凭证。解析顺序:$TAKEOUT_<PLATFORM>_TOKEN → credentials.json[platform]。

    mock 后端不调用此函数。找不到时抛 BackendError 并给出补全提示(不回显 token 值)。
    """
    env_key = f"TAKEOUT_{platform.upper()}_TOKEN"
    if os.environ.get(env_key):
        return {"token": os.environ[env_key], "_source": f"env:{env_key}"}
    if _CREDENTIALS_FILE.exists():
        try:
            data = json.loads(_CREDENTIALS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            raise BackendError(f"凭证文件解析失败: {_CREDENTIALS_FILE} ({e})") from e
        if platform in data:
            return {**data[platform], "_source": f"file:{_CREDENTIALS_FILE}"}
    raise BackendError(
        f"未找到 {platform} 凭证。请设置环境变量 {env_key},"
        f"或在 {_CREDENTIALS_FILE} 写入 {{\"{platform}\": {{\"token\": \"...\"}}}}"
    )
