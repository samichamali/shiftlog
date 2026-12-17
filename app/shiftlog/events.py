from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable

Listener = Callable[[Any], None]


class Observable:
    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = defaultdict(list)

    def subscribe(self, event: str, listener: Listener) -> None:
        self._listeners[event].append(listener)

    def unsubscribe(self, event: str, listener: Listener) -> None:
        self._listeners[event].remove(listener)

    def notify(self, event: str, payload: Any = None) -> None:
        for listener in list(self._listeners[event]):
            listener(payload)
