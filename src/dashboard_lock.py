"""Per-user dashboard exclusion, with a short wait for elevated handoff."""
import ctypes


class DashboardLock:
    def __init__(self, timeout_ms=3000):
        self.handle = None
        kernel = ctypes.windll.kernel32
        name = ctypes.create_unicode_buffer(257)
        length = ctypes.c_uint(len(name))
        if not ctypes.windll.advapi32.GetUserNameW(name,ctypes.byref(length)):
            raise OSError('Cannot identify the Windows account for the dashboard lock.')
        create = kernel.CreateMutexW
        create.restype = ctypes.c_void_p
        create.argtypes = [ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p]
        wait = kernel.WaitForSingleObject
        wait.argtypes = [ctypes.c_void_p,ctypes.c_uint]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.ReleaseMutex.argtypes = [ctypes.c_void_p]
        handle = create(None,False,'Local\\MaintenanceGoblin.Dashboard.'+name.value)
        if not handle:
            raise OSError('Cannot acquire the dashboard lock.')
        if wait(handle,timeout_ms) not in (0,0x80):  # owned or abandoned
            kernel.CloseHandle(handle)
            raise OSError('Maintenance Goblin is already open, or its dashboard lock is unavailable. Use the existing window.')
        self.handle = handle

    def close(self):
        if self.handle is not None:
            kernel = ctypes.windll.kernel32
            kernel.ReleaseMutex(self.handle)
            kernel.CloseHandle(self.handle)
            self.handle = None
