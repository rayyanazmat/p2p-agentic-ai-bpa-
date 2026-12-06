"""Start an isolated simulator for reproducible evaluations."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator

from src.agents.react_agent import ToolClient


def wait_for_api(base_url: str, process: subprocess.Popen[Any] | None = None) -> None:
    """Wait briefly for the local simulator to accept health requests."""
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            raise RuntimeError("Simulator process exited before becoming ready")
        try:
            with urllib.request.urlopen(base_url.rstrip("/") + "/health", timeout=1):
                return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.2)
    raise RuntimeError(f"Simulator did not become ready at {base_url}")


@contextmanager
def isolated_simulator(project_root: Path) -> Generator[ToolClient, None, None]:
    """Reserve a private local port and stop only the simulator started here."""
    with socket.socket() as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        server_socket.listen()
        port = server_socket.getsockname()[1]
        process = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "src.simulator.app:app",
                "--fd", str(server_socket.fileno()), "--log-level", "warning",
            ],
            cwd=project_root,
            pass_fds=(server_socket.fileno(),),
            stdout=subprocess.DEVNULL,
        )
        try:
            base_url = f"http://127.0.0.1:{port}"
            wait_for_api(base_url, process)
            yield ToolClient(base_url)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
