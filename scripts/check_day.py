"""Exercise the full day workflow on an isolated camera and a randomly bound server."""
from pathlib import Path
import subprocess
import sys
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import desktop
import manage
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
        for p in fixture.batches[0]:
            (packet / p.name).write_bytes(p.read_bytes())
        fixture.ack()
        fixture.run_worker()
        fixture.lib.scan()
        with make_server(fixture.e, 0) as http:
            assert http.server_port not in (PORT, 17847)
            fixture.e.start()
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                subprocess.run(["node", str(ROOT / "scripts/day_flow.cjs"), http.origin, str(fixture.root)],
                               timeout=120, check=True)
            finally:
                http.shutdown()


if __name__ == "__main__":
    fixture = PipelineTests()
    try:
        fixture.setUp()
        exercise(fixture)
    finally:
        fixture.doCleanups()
