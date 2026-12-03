"""Keep destroyed test interpreters from being finalized by the next worker."""
import gc
import unittest


class TkTestCase(unittest.TestCase):
    def run(self, result=None):
        # Test methods and addCleanup callbacks can leave root/widget reference
        # cycles. Tcl interpreters must be finalized on their creating thread,
        # before a later test starts a worker that can trigger cyclic collection.
        gc.collect()
        try:
            return super().run(result)
        finally:
            gc.collect()
