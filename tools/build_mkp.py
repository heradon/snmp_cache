"""Build a Checkmk MKP from the versioned manifest and plugin sources."""
import argparse
import ast
import gzip
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = ROOT / "lib/python3/cmk_addons/plugins"


def add_file(archive, name, data, mode=0o644):
    member = tarfile.TarInfo(name)
    member.mode = mode
    member.size = len(data)
    archive.addfile(member, io.BytesIO(data))


def build(output_dir):
    manifest = ast.literal_eval((ROOT / "snmp_cache.MANIFEST").read_text(encoding="utf-8"))
    name, version = manifest["name"], manifest["version"]
    if name != "snmp_cache" or not re.fullmatch(r"\d+(?:\.\d+){2}", version):
        raise ValueError("Invalid package name or version in snmp_cache.MANIFEST")
    files = manifest["files"]
    if set(files) != {"cmk_addons_plugins"}:
        raise ValueError("This package builder expects the cmk_addons_plugins section")
    paths = files["cmk_addons_plugins"]
    if not paths or len(paths) != len(set(paths)):
        raise ValueError("The manifest must list unique package files")

    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w", format=tarfile.GNU_FORMAT) as archive:
        for entry in paths:
            parts = PurePosixPath(entry).parts
            if not parts or parts[0] != name or ".." in parts or "\\" in entry:
                raise ValueError(f"Invalid package member: {entry}")
            source = PLUGIN_ROOT.joinpath(*parts).resolve(strict=True)
            if not source.is_relative_to(PLUGIN_ROOT / name) or not source.is_file():
                raise ValueError(f"Invalid package source: {entry}")
            data = source.read_bytes()
            compile(data, entry, "exec")
            mode = 0o755 if entry == f"{name}/libexec/check_snmp_cache_age" else 0o644
            add_file(archive, entry, data, mode)

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{name}-{version}.mkp"
    with output.open("wb") as raw, gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.GNU_FORMAT) as archive:
            add_file(archive, "info", (repr(manifest) + "\n").encode("utf-8"))
            add_file(archive, "info.json", (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
            add_file(archive, "cmk_addons_plugins.tar", payload.getvalue())
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "mkps")
    print(build(parser.parse_args().output_dir))
