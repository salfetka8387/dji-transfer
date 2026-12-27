import fcntl
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import urllib.request

from server import BASE, ORIGIN


def alive():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            ORIGIN + "/health", timeout=0.7
        ) as r:
            return json.load(r) == {"app": "DJI Library 2"}
    except Exception:
        return False


def start():
    os.umask(0o077)
    BASE.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (BASE / "launch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not alive():
            with (BASE / "service.log").open("ab") as log:
                subprocess.Popen(
                    [sys.executable, "-B", str(Path(__file__).resolve().with_name("dji_transfer.py")), "--serve"],
                    cwd=BASE,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    close_fds=True,
                    start_new_session=True,
                )
            for _ in range(90):
                time.sleep(0.15)
                if alive():
                    break
            else:
                subprocess.run(["/usr/bin/open", str(BASE / "service.log")])
                return
        subprocess.run(["/usr/bin/open", ORIGIN + "/"])
