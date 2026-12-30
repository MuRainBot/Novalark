"""插件系统。"""

from .config import PluginConfig
from .context import Plugin, PluginMeta
from .manager import PluginManager, manager

__all__ = [
    "Plugin",
    "PluginConfig",
    "PluginManager",
    "PluginMeta",
    "manager",
]
