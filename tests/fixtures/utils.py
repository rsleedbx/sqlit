"""Shared helpers for test fixtures."""

from __future__ import annotations

import os
import socket
import subprocess
import tempfile
import time
from pathlib import Path

_TEST_CONFIG_DIR = Path(tempfile.mkdtemp(prefix="sqlit-test-config-"))
os.environ.setdefault("SQLIT_CONFIG_DIR", str(_TEST_CONFIG_DIR))

# Enable plaintext credential storage for tests (no keyring in CI)
_settings_file = _TEST_CONFIG_DIR / "settings.json"
_settings_file.write_text('{"allow_plaintext_credentials": true}')


def find_safe_port(host: str, start: int, count: int = 50) -> int:
    """Return the first free port in [start, start + count] where no service is listening.

    Mirrors the signature of ``is_port_open(host, port)`` but scans a range.
    Uses ``socket.bind()`` so the OS confirms the port is free — this works even
    for root-owned processes (Qualys, etc.) that are invisible to ``lsof``.

    Usage before starting a compose service::

        port = find_safe_port("localhost", 10050)
        os.environ["SPARK_UC_PORT"] = str(port)
        subprocess.run(["podman-compose", "--profile", "spark-uc", "up", "-d"])
    """
    for port in range(start, start + count + 1):
        with socket.socket() as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(
        f"No free port found in {start}–{start + count}. "
        "Run: netstat -anv | grep LISTEN"
    )


def is_port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    """Return True if a TCP connection can be established on the given port."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (TimeoutError, OSError):
        return False


def wait_for_port(host: str, port: int, timeout: float = 60.0) -> bool:
    """Wait for a TCP port to become available."""
    start = time.time()
    while time.time() - start < timeout:
        if is_port_open(host, port):
            return True
        time.sleep(1)
    return False


def run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run sqlit CLI command and return result."""
    import sys
    cmd = [sys.executable, "-m", "sqlit.cli"] + list(args)
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        stderr_clean = "\n".join(
            line
            for line in result.stderr.split("\n")
            if "RuntimeWarning" not in line and "unpredictable behaviour" not in line
        ).strip()
        if stderr_clean:
            raise RuntimeError(f"CLI command failed: {stderr_clean}")
    return result


def cleanup_connection(name: str) -> None:
    """Delete a connection if it exists, ignoring errors."""
    try:
        run_cli("connection", "delete", name, check=False)
    except Exception:
        pass


__all__ = [
    "cleanup_connection",
    "find_safe_port",
    "is_port_open",
    "run_cli",
    "wait_for_port",
]
