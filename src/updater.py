"""Check GitHub releases to determine if an update is available."""

from __future__ import annotations

import json
import re
import threading
import urllib.request
import webbrowser
from typing import Callable, Optional

REPO = "uxillary/maintenance-goblin"


def compare_versions(left: str, right: str) -> int:
    """SemVer precedence, ignoring build metadata; reject malformed versions."""
    def parse(value):
        match = re.fullmatch(r"v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?", value)
        if not match:
            raise ValueError("Invalid semantic version")
        pre = match[4].split(".") if match[4] else []
        if any(x.isdigit() and len(x) > 1 and x.startswith("0") for x in pre):
            raise ValueError("Invalid prerelease")
        return tuple(map(int, match.group(1, 2, 3))), pre
    a, ap = parse(left)
    b, bp = parse(right)
    if a != b:
        return (a > b) - (a < b)
    if not ap or not bp:
        return (not ap) - (not bp)
    for x, y in zip(ap, bp):
        if x == y:
            continue
        if x.isdigit() and y.isdigit():
            return (int(x) > int(y)) - (int(x) < int(y))
        if x.isdigit() != y.isdigit():
            return -1 if x.isdigit() else 1
        return (x > y) - (x < y)
    return (len(ap) > len(bp)) - (len(ap) < len(bp))


def fetch_latest_version() -> tuple[str, str, str]:
    """Return (version, notes, url) for the latest release."""

    with urllib.request.urlopen(
        f"https://api.github.com/repos/{REPO}/releases/latest", timeout=5
    ) as resp:
        data = json.load(resp)
    version = data.get("tag_name", "").lstrip("v")
    notes = data.get("body", "")
    url = f"https://github.com/{REPO}/releases"
    return version, notes, url


def check_async(current: str, callback: Callable[[Optional[str], str, str], None]) -> None:
    """Check for updates in a background thread and invoke ``callback``."""

    def worker() -> None:
        try:  # pragma: no cover - network optional
            latest, notes, url = fetch_latest_version()
            if latest and compare_versions(latest, current) > 0:
                callback(latest, notes, url)
            else:
                callback(None, "", "")
        except Exception:
            callback(None, "", "")

    threading.Thread(target=worker, daemon=True).start()


def open_download(url: str) -> None:
    try:  # pragma: no cover - defensive
        if url == f"https://github.com/{REPO}/releases":
            webbrowser.open(url)
    except Exception:
        pass
