"""Atomic local report writes shared by the desktop export views."""
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile


@contextmanager
def local_export(path, encoding='utf-8'):
    """Replace an export only when its complete contents have reached disk."""
    path = Path(path)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding=encoding, newline='', dir=path.parent,
                                         prefix='.goblin-export-', delete=False) as handle:
            name = handle.name
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
