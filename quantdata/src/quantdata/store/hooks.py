"""Optional test-only fault injection. Production paths leave hooks unset."""

from __future__ import annotations

from typing import Callable

Hook = Callable[[str], None]

_HOOKS: dict[str, Hook] = {}


def set_hook(name: str, hook: Hook | None) -> None:
    if hook is None:
        _HOOKS.pop(name, None)
    else:
        _HOOKS[name] = hook


def fire(name: str) -> None:
    hook = _HOOKS.get(name)
    if hook is not None:
        hook(name)


def clear_hooks() -> None:
    _HOOKS.clear()
