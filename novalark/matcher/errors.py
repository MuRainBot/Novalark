"""订阅层的控制流信号。"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .scope import Scope


class NotMatched(Exception):
    """依赖的前提不成立。

    依赖用它表示「这个事件不满足条件」：门禁会跳过该订阅，注入依赖会跳过
    该 handler，``Or`` 会继续试下一个分支。框架把它和真正的异常分开处理。
    """


class StopPropagation(Exception):
    """停止当前事件继续传播。默认停止根作用域。"""

    def __init__(self, scope: "Scope | None" = None) -> None:
        super().__init__("停止传播")
        self.scope = scope
