"""Exercise the full day workflow on an isolated camera and a randomly bound server."""
from pathlib import Path
import hashlib
from http.server import ThreadingHTTPServer
import subprocess
import sys
import threading
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import desktop
import demo
import manage
from storage import sig
from server import make_server, PORT
from test_pipeline import PipelineTests


def exercise(fixture):
    downloads = fixture.root / "Downloads"
    downloads.mkdir(exist_ok=True)
    packet = fixture.root / "fixture"
    packet.mkdir()
    with patch.object(desktop, "DOWNLOADS", downloads), patch.object(manage, "BASE", fixture.root):
        fixture.add("archive", fixture.first)
        fixture.run_worker("send")
        fixture.independent_receipt()
        fixture.run_worker()
        for p in fixture.inbox.iterdir():
            p.rename(packet / p.name)
        # A full list of acknowledged, unaudited files on the previous day.
        for i in range(48):
            name = f"CAM_20240424120000_{i:04}_D.MP4"
            (fixture.lib.root / name).write_bytes(b"sample")
            fixture.lib.data["remote"].append(dict(name=name, day="2024-04-24", size=6,
                                                    desktopConfirmed=True))
            previous = name.replace("20240424", "20240423")
            (fixture.lib.root / previous).write_bytes(b"sample")
            sha = hashlib.sha256(b"sample").hexdigest()
            fixture.lib.remember("mac", fixture.lib.root / previous, (sha, sig(fixture.lib.root / previous)))
            fixture.lib.data["remote"].append(dict(name=previous, day="2024-04-23", size=6,
                                                    sha=sha, index=1, original=6, last=True,
                                                    desktopConfirmed=True, desktopAuditedAt=1))
        first_day = "CAM_20240422120000_0001_D.MP4"
        (fixture.lib.root / first_day).write_bytes(b"audit during upload")
        fixture.lib.scan()
        row = next(r for r in fixture.lib.view()["items"] if r["name"] == first_day)
        fixture.add("archive", row["id"])
        fixture.run_worker("send")

        # Suspend only the synthetic worker at 1/2 so a fresh tab can observe it.
        advance = fixture.e._advance_removal
        def hold_halfway(count=1):
            advance(count)
            state = fixture.e.view()["removal"]
            if state["locations"] == ["export"] and state["removed"] == 1:
                limit = time.monotonic() + 75
                while not (fixture.root / "continue-test").exists() and time.monotonic() < limit:
                    time.sleep(.05)
        fixture.e._advance_removal = hold_halfway
        with make_server(fixture.e, 0) as http:
            assert http.server_port not in (PORT, 17847)
            fixture.e.start()
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                subprocess.run(["node", str(ROOT / "scripts/day_flow.cjs"), http.origin, str(fixture.root)],
                               timeout=240, check=True)
            finally:
                (fixture.root / "continue-test").touch()
                http.shutdown()


def translations():
    with ThreadingHTTPServer(("127.0.0.1", 0), demo.Demo) as http:
        assert http.server_port != PORT
        http.origin = f"http://127.0.0.1:{http.server_port}"
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            subprocess.run(["node", str(ROOT / "scripts/preview.cjs"), http.origin],
                           timeout=240, check=True)
        finally:
            http.shutdown()


if __name__ == "__main__":
    translations()
    fixture = PipelineTests()
    try:
        fixture.setUp()
        exercise(fixture)
    finally:
        fixture.doCleanups()
