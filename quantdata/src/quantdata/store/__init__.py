"""QD-003 local fixture store. PyArrow is imported lazily by store operations."""

from __future__ import annotations

__all__ = [
    "publish_fixture",
    "read_fixture_window",
    "read_research_window",
]


def __getattr__(name: str):
    if name == "publish_fixture":
        from quantdata.store.publish import publish_fixture

        return publish_fixture
    if name == "read_fixture_window":
        from quantdata.store.reader import read_fixture_window

        return read_fixture_window
    if name == "read_research_window":
        from quantdata.store.reader import read_research_window

        return read_research_window
    raise AttributeError(name)
