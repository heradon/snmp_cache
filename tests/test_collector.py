import fcntl
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

COLLECTOR = Path(__file__).resolve().parents[1] / "lib/python3/cmk_addons/plugins/snmp_cache/libexec/snmp_cache.py"


class CollectorTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "var").mkdir()
        self.walk = self.root / "walks/device"
        self.vars = runpy.run_path(str(COLLECTOR))["write_walk"].__globals__
        self.config = SimpleNamespace(snmpv3_contexts_of=lambda _: SimpleNamespace(contexts=[""]),
                                      snmpv3_contexts=[])
        self.backend = Mock(return_value=object())
        self.writer = Mock(side_effect=lambda _, path, **kw: path.write_text("walk"))
        self.enterContext(patch.dict(self.vars, {"make_backend": self.backend,
            "_do_snmpwalk_on": self.writer,
            "paths": SimpleNamespace(omd_root=self.root, snmpwalks_dir=self.walk.parent)}))

    def write(self):
        self.vars["write_walk"](self.config, self.walk, managed=True)

    def test_repeated_publication_and_old_marker(self):
        for _ in range(4):
            self.write()
        marker = self.root / "var/snmp-cache/device"
        self.assertEqual(marker.read_text(), "managed\n")
        marker.write_text("managed\nmanaged\n")
        self.write()
        self.assertEqual(self.walk.read_text(), "walk")

    def test_mid_walk_failure_keeps_previous_file(self):
        self.write()
        before = self.walk.stat().st_mtime_ns
        def fail(_, path, **kw):
            path.write_text("partial")
            raise TimeoutError("downstream failed")
        self.writer.side_effect = fail
        with self.assertRaises(TimeoutError):
            self.write()
        self.assertEqual(self.walk.read_text(), "walk")
        self.assertEqual(self.walk.stat().st_mtime_ns, before)
        self.assertEqual(list(self.walk.parent.glob(".snmp-cache-*")), [])

    def test_publication_timestamp_and_expiry(self):
        def write_old(_, path, **kw):
            path.write_text("walk")
            stamp = time.time() - 120
            os.utime(path, (stamp, stamp))
        self.writer.side_effect = write_old
        self.write()
        self.assertLess(time.time() - self.walk.stat().st_mtime, 5)
        stamp = time.time() - 901
        os.utime(self.walk, (stamp, stamp))
        self.vars["expire"]("device")
        self.assertFalse(self.walk.exists())
        self.assertTrue(self.walk.with_name(".stale-device").is_file())
        self.write()
        self.assertTrue(self.walk.is_file())

    def test_external_walk_is_preserved(self):
        self.walk.parent.mkdir()
        self.walk.write_text("manual")
        with self.assertRaisesRegex(ValueError, "manually maintained"):
            self.write()
        self.assertEqual(self.walk.read_text(), "manual")

    def test_empty_walk_and_context_guard(self):
        self.writer.side_effect = None
        with self.assertRaisesRegex(ValueError, "no data"):
            self.write()
        self.assertFalse(self.walk.exists())
        self.config.snmpv3_contexts = [SimpleNamespace(section="interface")]
        with self.assertRaisesRegex(ValueError, "multiple SNMP contexts"):
            self.write()

    def test_deduplicates_manual_and_scheduled_refresh(self):
        locks = self.root / "var/snmp-cache"
        locks.mkdir()
        refresh = Mock()
        self.vars["refresh_locked"] = refresh
        with (locks / ".refresh-device").open("a") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            self.vars["refresh"]("device")
        refresh.assert_not_called()
        self.vars["refresh"]("device")
        refresh.assert_called_once_with("device")


if __name__ == "__main__":
    unittest.main()
