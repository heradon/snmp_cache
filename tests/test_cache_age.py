import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

CHECK = Path(__file__).resolve().parents[1] / "lib/python3/cmk_addons/plugins/snmp_cache/libexec/check_snmp_cache_age"


class CacheAgeTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.environment = {**os.environ, "OMD_ROOT": folder}
        self.walk = Path(folder) / "var/check_mk/snmpwalks/device"
        self.walk.parent.mkdir(parents=True)

    def check(self, code, message, *args):
        result = subprocess.run([sys.executable, CHECK, *(args or ("600", "900", "--", "device"))],
                                env=self.environment, text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result)
        self.assertIn(message, result.stdout)
        self.assertEqual(result.stderr, "")

    def age(self, seconds):
        self.walk.write_text("complete walk")
        stamp = time.time() - seconds
        os.utime(self.walk, (stamp, stamp))

    def test_thresholds(self):
        for age, code in ((599, 0), (600, 1), (900, 2)):
            with self.subTest(age=age):
                self.age(age)
                self.check(code, "s;600;900;0;")

    def test_missing_empty_and_withdrawn_walks(self):
        self.check(2, "No complete")
        self.walk.touch()
        self.check(2, "empty")
        self.age(901)
        self.walk.rename(self.walk.with_name(".stale-device"))
        self.check(2, "expired walk withdrawn")

    def test_future_timestamp_and_directory(self):
        self.age(-120)
        self.check(3, "future")
        self.walk.unlink()
        self.walk.mkdir()
        self.check(3, "not a regular file")

    def test_invalid_threshold_and_host(self):
        self.check(3, "thresholds", "800", "600", "--", "device")
        self.check(3, "invalid host", "600", "900", "--", "../device")

    def test_missing_site_environment(self):
        del self.environment["OMD_ROOT"]
        self.check(3, "OMD_ROOT is missing")


if __name__ == "__main__":
    unittest.main()
