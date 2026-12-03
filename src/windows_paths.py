"""Resolve built-in Windows tools without trusting PATH or the working directory."""
import ctypes
import os
from pathlib import Path


def system_directory():
    if os.name != 'nt':
        raise OSError('Windows system tools are unavailable on this platform.')
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer,len(buffer))
    if not 0 < length < len(buffer):
        raise OSError('Windows system directory is unavailable.')
    return Path(buffer.value)
