"""插件元信息和配置定位。"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict


class PluginMeta(TypedDict, total=False):
    """插件元信息，写在模块顶层的 ``__plugin__`` 里。"""

    author: str
    version: str
    description: str


def plugin_name_of(module_name: str) -> str:
    """``plugins.echo`` / ``plugins.echo.sub`` → ``echo``。非插件模块原样返回。"""
    parts = module_name.split(".")
    return parts[1] if len(parts) > 1 and parts[0] == "plugins" else module_name


class Plugin:
    """一个插件。"""

    def __init__(self, name: str, path: Path | None = None) -> None:
        self.name = name
        self.path = path
        self.author = ""
        self.version = ""
        self.description = ""

    def __repr__(self) -> str:
        return f"<Plugin {self.name}>"
