from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Concatenate, Sequence, cast

from ..model.events import MessageEvent
from .depend import Depend, call_depend
from .deps import Depends

if TYPE_CHECKING:
    from ..model.events import Event
    from .subscription import E, P, Registry, Subscription


class Scope:
    """一组订阅的作用域。

    未指定父级时，构造出来的是全局 ``root`` 的子作用域；整棵树共用一张订阅表。
    """

    def __init__(
        self,
        *,
        depends: Sequence[Depend | Callable[..., Any]] = (),
        priority: int | None = None,
        prefix: str | Sequence[str] = (),
        parent: "Scope | None" = None,
    ) -> None:
        self.depends: list[Depend] = [Depends(item) for item in depends]
        self.priority = priority
        # 写 "admin" 和写 ("admin",) 都行
        self.prefix = (prefix,) if isinstance(prefix, str) else tuple(prefix)
        if parent is None:
            parent = _default_root
        self.parent = parent
        if parent is None:
            from .subscription import Registry

            self._registry: Registry = Registry()
        else:
            self._registry = parent._registry
        self.enabled = True

    def __repr__(self) -> str:
        where = " ".join(self.full_prefix()) or "-"
        return f"<Scope {where} depends={len(self.depends)} enabled={self.enabled}>"

    # ── 嵌套 ───────────────────────────────────────────────

    def scope(
        self,
        *,
        depends: Sequence[Depend | Callable[..., Any]] = (),
        priority: int | None = None,
        prefix: str | Sequence[str] = (),
    ) -> "Scope":
        """建一个子作用域。条件沿父链累积。"""
        return Scope(depends=depends, priority=priority, prefix=prefix, parent=self)

    # ── 运行期调整 ─────────────────────────────────────────

    def add(self, dependency: Depend | Callable[..., Any]) -> Depend:
        """加一条门禁，立刻对本作用域的所有订阅生效。"""
        item = Depends(dependency)
        self.depends.append(item)
        return item

    def remove(self, dependency: Depend) -> None:
        self.depends = [item for item in self.depends if item is not dependency]

    def clear(self) -> None:
        """注销这个作用域及其后代的订阅；在 ``root`` 上就是全部。"""
        if self.parent is None:
            self._registry.clear()
        else:
            self._registry.remove_scope(self)

    def match(self, event: "Event") -> list["Subscription"]:
        """返回这个作用域及其后代里匹配该事件的订阅。"""
        subscriptions = self._registry.match(event)
        if self.parent is None:
            return subscriptions
        return [
            subscription
            for subscription in subscriptions
            if subscription.scope is not None
            and subscription.scope.is_within(self)
        ]

    def is_within(self, other: "Scope") -> bool:
        """自己是不是 ``other`` 本身或它的后代。"""
        node: Scope | None = self
        while node is not None:
            if node is other:
                return True
            node = node.parent
        return False

    # ── 注册 ───────────────────────────────────────────────

    def on(
        self,
        event_type: type[E],
        *,
        depends: Sequence[Depend | Callable[..., Any]] = (),
        priority: int | None = None,
    ) -> Callable[
        [Callable[Concatenate[E, P], Any]], Callable[Concatenate[Event, P], Any]
    ]:
        """在这个作用域里订阅事件。条件叠加作用域自己的门禁。"""
        from .subscription import make_subscription

        def decorator(
            fn: Callable[Concatenate[E, P], Any],
        ) -> Callable[Concatenate[Event, P], Any]:
            self._registry.add(
                make_subscription(
                    event_type, fn, scope=self, depends=depends, priority=priority
                )
            )
            # 和 ``@on`` 同理：对外放宽，handler 叠几层时第二层才不会撞类型。
            return cast("Callable[Concatenate[Event, P], Any]", fn)

        return decorator

    def command(
        self,
        *template: Any,
        depends: Sequence[Depend | Callable[..., Any]] = (),
        priority: int | None = None,
        starts: str | Sequence[str] | None = None,
        at: bool | None = None,
        reply: bool | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """在这个作用域里注册一个命令。作用域的前缀拼在命令词前面。

        ::

            @on_command("ping")
            async def ping(event): ...

            @on_command("ban", AtArg("target"), OptionalArg(GreedyTextArg("reason"), "未说明"))
            async def ban(event, target, reason): ...

            不同写法走同一条命令
            @on_command(Cmd("kick", AtArg("target")) | Cmd("kick", IntArg("target")))
            async def kick(event, target): ...

        字符串自动当字面量。模板里的参数按名字变成 handler 的关键字参数。

        解析前会自动剥掉消息开头的 ``@机器人`` 和引用回复段；没 ``@机器人`` 时
        必须带起始符（``core.command_starts``，默认 ``/``）。这三样都能按命令覆盖：
        ``starts="!"``、``starts=()``（关掉）、``at=False``、``reply=False``。
        """
        from ..command import compile_command
        from .subscription import make_subscription

        command = compile_command(
            *template,
            prefix=self.full_prefix(),
            starts=starts,
            at=at,
            reply=reply,
        )

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._registry.add(
                make_subscription(
                    MessageEvent,
                    fn,
                    scope=self,
                    depends=depends,
                    command=command,
                    priority=priority,
                    specificity=command.specificity,
                )
            )
            return fn

        return decorator

    # ── 求值 ───────────────────────────────────────────────

    async def matches(self, event: "Event") -> bool:
        """父子链上任何一环不满足就算不匹配。``NotMatched`` 照常抛出。"""
        if not self.enabled:
            return False
        if self.parent is not None and not await self.parent.matches(event):
            return False
        for item in self.depends:
            await call_depend(item, event)
        return True

    # ── 继承 ───────────────────────────────────────────────

    def effective_priority(self, own: int | None = None) -> int:
        """自己的优先，没写就沿父链找。"""
        if own is not None:
            return own
        node: Scope | None = self
        while node is not None:
            if node.priority is not None:
                return node.priority
            node = node.parent
        return 0

    def full_prefix(self) -> tuple[str, ...]:
        """命令词前缀，从最外层往里拼。"""
        parts: list[str] = []
        node: Scope | None = self
        while node is not None:
            parts[:0] = node.prefix
            node = node.parent
        return tuple(parts)


_default_root: "Scope | None" = None
root = Scope()
_default_root = root
