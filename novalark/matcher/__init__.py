"""订阅层。全局 ``root`` 持有订阅表，``on`` 就是 ``root.on``。"""

from __future__ import annotations

from .depend import Depend, FromGroup, FuncDepend, ToMe, depends
from .deps import Depends, DependencyPlan, build_plan, resolve
from .dispatch import dispatch, emit
from .errors import NotMatched, StopPropagation
from .scope import Scope, root
from .subscription import Registry, Subscription

on = root.on


__all__ = [
    "Depend",
    "Depends",
    "DependencyPlan",
    "FromGroup",
    "FuncDepend",
    "NotMatched",
    "Registry",
    "Scope",
    "StopPropagation",
    "Subscription",
    "ToMe",
    "build_plan",
    "depends",
    "dispatch",
    "emit",
    "on",
    "root",
    "resolve",
]
