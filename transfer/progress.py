"""Progress bar helper.

Uses tqdm when installed and silently degrades to a no-op otherwise, so the
tool still works without any third-party dependency.
"""

from __future__ import annotations

from typing import Any, Iterator

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - depends on the environment

    class tqdm:  # type: ignore[no-redef]
        def __init__(self, iterable: Any = None, **_: Any) -> None:
            self.iterable = iterable

        def __enter__(self) -> "tqdm":
            return self

        def __exit__(self, *_: Any) -> bool:
            return False

        def __iter__(self) -> Iterator[Any]:
            return iter(self.iterable or ())

        def update(self, _: int = 1) -> None:
            pass

        def close(self) -> None:
            pass


__all__ = ["tqdm"]
