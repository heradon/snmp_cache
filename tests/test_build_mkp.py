import ast
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tarfile
import unittest

from tools.build_mkp import PLUGIN_ROOT, ROOT, build


class BuildMkpTest(unittest.TestCase):
    def test_archive_matches_manifest_and_sources(self):
        manifest = ast.literal_eval((ROOT / "snmp_cache.MANIFEST").read_text(encoding="utf-8"))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first = build(root)
            self.assertEqual(first.read_bytes(), build(root / "second").read_bytes())
            with tarfile.open(first, mode="r:gz") as archive:
                self.assertEqual(set(archive.getnames()), {"info", "info.json", "cmk_addons_plugins.tar"})
                self.assertEqual(ast.literal_eval(archive.extractfile("info").read().decode()), manifest)
                self.assertEqual(json.load(archive.extractfile("info.json")), manifest)
                with tarfile.open(fileobj=io.BytesIO(archive.extractfile("cmk_addons_plugins.tar").read())) as payload:
                    self.assertCountEqual(payload.getnames(), manifest["files"]["cmk_addons_plugins"])
                    for member in payload:
                        with self.subTest(member=member.name):
                            self.assertTrue(member.isfile())
                            self.assertEqual(payload.extractfile(member).read(), (PLUGIN_ROOT / member.name).read_bytes())
                            expected_mode = 0o755 if member.name.endswith("/check_snmp_cache_age") else 0o644
                            self.assertEqual(member.mode, expected_mode)


if __name__ == "__main__":
    unittest.main()
