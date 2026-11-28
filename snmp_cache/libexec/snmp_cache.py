#!/usr/bin/env python3
"""Refresh native Checkmk stored SNMP walks for hosts selected by the built-in rule."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from dataclasses import replace
import fcntl
import logging
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time

from cmk.base import config
from cmk.base.app import make_app
from cmk.base.modes.check_mk import _do_snmpwalk_on
from cmk.ccc import debug, version
from cmk.ccc.hostaddress import HostName
from cmk.fetchers.snmp import make_backend
from cmk.helper_interface import SourceType
from cmk.snmplib import SNMPBackendEnum
from cmk.utils import ip_lookup, paths

INTERVAL = 60
MAX_CACHE_AGE = 900
WALK_BUDGET = 600
WORKERS = 4
LOGGER = logging.getLogger("snmp_cache")


def config_cache():
    app = make_app(version.edition(paths.omd_root))
    return config.load(discovery_rulesets=(), get_builtin_host_labels=app.get_builtin_host_labels).config_cache


def selected_hosts(cache):
    return {
        str(host) for host in cache.hosts_config.hosts
        if cache.is_active(host) and cache.is_online(host)
        and cache.computed_datasources(host).is_snmp
        and cache.get_snmp_backend(host) == SNMPBackendEnum.STORED_WALK
    }


@contextmanager
def host_lock(host):
    directory = paths.omd_root / "var/snmp-cache"
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / host).open("a+") as state:
        fcntl.flock(state, fcntl.LOCK_EX)
        state.seek(0)
        yield state, set(state.read().splitlines()) == {"managed"}


def write_walk(snmp_config, destination, *, managed=False):
    contexts = snmp_config.snmpv3_contexts_of(None).contexts
    if len(contexts) != 1 or any(context.section is not None for context in snmp_config.snmpv3_contexts):
        raise ValueError("Stored walks cannot preserve multiple SNMP contexts")

    debug.enable()  # Checkmk's walk helper must propagate a failed subtree.
    backend = make_backend(snmp_config, LOGGER, stored_walk_path=destination.parent)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(prefix=".snmp-cache-", dir=destination.parent, delete=False) as staged:
        temporary = Path(staged.name)
    try:
        _do_snmpwalk_on({}, temporary, backend=backend)
        if not temporary.stat().st_size:
            raise ValueError("SNMP walk returned no data")
        os.utime(temporary, None)
        if managed:
            with host_lock(destination.name) as (state, owned):
                if destination.exists() and not owned:
                    raise ValueError("Existing manually maintained SNMP walk")
                if not owned:
                    state.seek(0)
                    state.truncate()
                    state.write("managed\n")
                    state.flush()
                os.replace(temporary, destination)
        else:
            os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def refresh(name):
    if name in ("", ".", "..") or Path(name).name != name:
        raise ValueError("Invalid host name")
    directory = paths.omd_root / "var/snmp-cache"
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / f".refresh-{name}").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        refresh_locked(name)


def refresh_locked(name):
    cache = config_cache()
    if name not in selected_hosts(cache):
        return

    destination = paths.snmpwalks_dir / name
    with host_lock(name) as (_, owned):
        if destination.exists() and not owned:
            return
    host = HostName(name)
    # Checkmk uses loopback for stored-walk readers. The collector needs the device IP.
    lookup = replace(cache.ip_lookup_config(), is_use_walk_host=lambda _: False)
    if lookup.ip_stack_config(host) is ip_lookup.IPStackConfig.NO_IP:
        raise ValueError("Host is configured without an IP address")
    family = lookup.default_address_family(host)
    address = ip_lookup.make_lookup_ip_address(lookup)(host, family)
    if not address:
        raise ValueError("Host has no resolved IP address")
    native = cache.make_snmp_config(host, family, address, SourceType.HOST,
                                    backend_override=SNMPBackendEnum.INLINE)
    timing = {**native.timing, "timeout": max(150, native.timing.get("timeout", 0)), "retries": 0}
    write_walk(replace(native, timing=timing), destination, managed=True)


def refresh_in_child(host):
    try:
        subprocess.run([sys.executable, __file__, "--refresh", host],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=WALK_BUDGET, check=True)
    except subprocess.TimeoutExpired:
        LOGGER.warning("%s: SNMP refresh exceeded %s s", host, WALK_BUDGET)
    except subprocess.CalledProcessError as exc:
        LOGGER.warning("%s: SNMP refresh failed with exit status %s", host, exc.returncode)


def expire(host):
    cache_file = paths.snmpwalks_dir / host
    with host_lock(host) as (_, owned), suppress(FileNotFoundError):
        if owned and time.time() - cache_file.stat().st_mtime > MAX_CACHE_AGE:
            os.replace(cache_file, cache_file.with_name(f".stale-{cache_file.name}"))
            LOGGER.warning("%s: stored SNMP walk expired", host)


def clean_abandoned_walks():
    for staged in paths.snmpwalks_dir.glob(".snmp-cache-*"):
        with suppress(FileNotFoundError):
            if staged.is_file() and time.time() - staged.stat().st_mtime > WALK_BUDGET + 60:
                staged.unlink()


def serve():
    next_poll = {}
    hosts = set()
    running = {}
    reload_at = 0.0
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        while True:
            now = time.monotonic()
            if now >= reload_at:
                try:
                    hosts = selected_hosts(config_cache())
                    removed = set(next_poll) - hosts
                    for host in removed:
                        del next_poll[host]
                except (Exception, SystemExit):
                    LOGGER.error("Could not reload Checkmk host selection")
                clean_abandoned_walks()
                reload_at = now + 30
            for host in hosts:
                expire(host)
                next_poll.setdefault(host, 0.0)
            for host, future in list(running.items()):
                if not future.done():
                    continue
                del running[host]
                if host in hosts:
                    next_poll[host] = now + INTERVAL
                if future.exception():
                    LOGGER.error("%s: could not start or supervise the SNMP refresh", host)
            due = sorted(h for h in hosts if h not in running and next_poll[h] <= now)
            due.sort(key=next_poll.__getitem__)
            for host in due[:WORKERS - len(running)]:
                running[host] = executor.submit(refresh_in_child, host)
            time.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--refresh")
    group.add_argument("--list", action="store_true")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if options.list:
        print("\n".join(sorted(selected_hosts(config_cache()))))
    elif options.refresh:
        try:
            refresh(options.refresh)
        except Exception as exc:
            LOGGER.error("%s: SNMP refresh failed (%s)", options.refresh, type(exc).__name__)
            return 1
    else:
        serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
