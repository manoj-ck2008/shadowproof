"""Check plugin protocol and entry-point discovery registry."""

import asyncio
from dataclasses import dataclass, field
from importlib.metadata import entry_points
import logging
from typing import Any, Awaitable, Callable, Literal, Protocol, runtime_checkable

from shadowproof.core.models import Case, CheckResult, Evidence, QuestionGroup
from shadowproof.core.profiles import ForensicProfile

logger = logging.getLogger("shadowproof.registry")


@dataclass
class CheckContext:
    """Immutable context passed to each check plugin."""

    case: Case
    evidence_list: list[Evidence]
    profile: ForensicProfile
    store: Any
    scene_reads: dict[str, Any] = field(default_factory=dict)
    pool_entries: list[dict[str, Any]] = field(default_factory=list)
    offline_mode: bool = True


@runtime_checkable
class CheckPlugin(Protocol):
    """Protocol implemented by built-in and third-party forensic checks."""

    id: str
    question: QuestionGroup
    scope: Literal["item", "case"]

    def run(self, ctx: CheckContext) -> list[CheckResult] | Awaitable[list[CheckResult]]:
        ...


@dataclass
class FunctionCheckPlugin:
    """Adapter wrapping a plain sync or async callable as a CheckPlugin."""

    id: str
    question: QuestionGroup
    scope: Literal["item", "case"]
    fn: Callable[[CheckContext], list[CheckResult] | Awaitable[list[CheckResult]]]

    def run(self, ctx: CheckContext) -> list[CheckResult] | Awaitable[list[CheckResult]]:
        return self.fn(ctx)


class PluginRegistry:
    """Registry of built-in checks and setuptools entry-point plugins."""

    def __init__(self) -> None:
        self._plugins: dict[str, CheckPlugin] = {}

    def register(self, plugin: CheckPlugin) -> None:
        self._plugins[plugin.id] = plugin

    def get(self, check_id: str) -> CheckPlugin | None:
        return self._plugins.get(check_id)

    def all_ids(self) -> list[str]:
        return list(self._plugins.keys())

    def discover_entry_points(self, group: str = "shadowproof.checks") -> int:
        """Discover external check plugins via importlib.metadata entry points."""
        loaded = 0
        try:
            eps = entry_points(group=group)
            for ep in eps:
                plugin_obj = ep.load()
                plugin = plugin_obj() if isinstance(plugin_obj, type) else plugin_obj
                if isinstance(plugin, CheckPlugin):
                    self.register(plugin)
                    loaded += 1
        except Exception as exc:
            logger.warning("Failed discovering entry points for group '%s': %s", group, exc)
        return loaded

    async def execute(self, check_id: str, ctx: CheckContext) -> list[CheckResult]:
        plugin = self._plugins[check_id]
        res = plugin.run(ctx)
        if asyncio.iscoroutine(res) or isinstance(res, Awaitable):
            return await res  # type: ignore[return-value]
        return res  # type: ignore[return-value]
