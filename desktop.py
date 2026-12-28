"""Desktop window: starts the local interface and shows it in its own window instead of a browser.

python desktop.py   (requires pywebview: pip install pywebview)
"""
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import webview

ROOT = Path(__file__).resolve().parent


def free_port():
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


def bring_to_front():
    """On macOS, a window started from a launcher script can open behind other windows; raise it."""
    if sys.platform == "darwin":
        try:
            from AppKit import NSApplication
            from PyObjCTools import AppHelper
            time.sleep(0.5)
            AppHelper.callAfter(lambda: NSApplication.sharedApplication().activateIgnoringOtherApps_(True))
        except Exception:
            pass


def main():
    port = free_port()
    url = f"http://localhost:{port}"
    server = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), "--server.headless", "true",
         "--server.port", str(port), "--server.address", "localhost", "--browser.gatherUsageStats", "false"],
        cwd=ROOT)
    try:
        for _ in range(120):  # wait up to 60 s for the server
            try:
                urllib.request.urlopen(f"{url}/_stcore/health", timeout=1)
                break
            except OSError:
                if server.poll() is not None:
                    raise SystemExit("The interface could not be started.")
                time.sleep(0.5)
        webview.create_window("Pancreas morphometry", url, width=1400, height=900, min_size=(900, 600))
        webview.start(bring_to_front)
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    main()
