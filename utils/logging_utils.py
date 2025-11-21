"""
Utility helpers for logging/printing without crashing due to console encodings.
"""
from __future__ import annotations

import builtins
import sys
from typing import Any


def safe_print(*args: Any, **kwargs: Any) -> None:
    """
    Wrapper around built-in print that gracefully degrades characters
    not supported by the current console encoding (e.g. Windows cp1252).
    """
    target = kwargs.get("file") or sys.stdout
    encoding = getattr(target, "encoding", None) or sys.getdefaultencoding() or "utf-8"

    safe_args = []
    for value in args:
        text = str(value)
        try:
            text.encode(encoding)
            safe_args.append(text)
        except UnicodeEncodeError:
            safe_text = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
            safe_args.append(safe_text)

    builtins.print(*safe_args, **kwargs)

