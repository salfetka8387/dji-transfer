"""Repeatable metadata-heavy card import. No real device, profile or network."""
import argparse
import asyncio
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from storage import Library
from transfers import Engine


def exercise(count):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        dcim = root / 'camera' / 'DCIM'
        dcim.mkdir(parents=True)
        lib = Library(root,root/'library',lambda: {'sdtest':dcim.parent})
        lib.data['remote'] = [dict(name=f"CAM_20240416121030_{i:04d}_D.MP4", size=100_000,
                                   day="2024-04-16",desktopConfirmed=True) for i in range(count*5)]
        for i in range(count):
            stem = f"CAM_20240419121030_{i:04d}_D"
            for ext,n in [('OSV',65536), ('LRF',4096)]:
                (dcim / (stem+'.'+ext)).write_bytes(bytes([i%256])*n)
        lib.scan()
        engine = Engine(lib)
        ids = [r["id"] for r in lib.view()["items"] if r["new"]]
        engine.add('onmac', ids)
        with patch.object(lib,"scan", wraps=lib.scan) as scans:
            start = time.perf_counter()
            asyncio.run(engine.run(engine.jobs[0]))
            lib.scan()
            elapsed = time.perf_counter()-start
            scanned = scans.call_count
        local = [p for p in lib.root.rglob('*') if p.is_file()]
        assert len(local) == count*2 and all(p.read_bytes()==(dcim/p.name).read_bytes() for p in local)
        assert len(engine.jobs[0]['done']) == count*2
        return elapsed,scanned


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--rounds',default=3,type=int)
    parser.add_argument('--clips',default=20,type=int)
    args = parser.parse_args()
    assert 0<args.clips<=1000 and 0<args.rounds<=20
    samples = [exercise(args.clips) for _ in range(args.rounds)]
    print(json.dumps(dict(files=2*args.clips,seconds=[round(x,3) for x,_ in samples],
                          median=round(statistics.median(t for t,_ in samples),3),
                          scans=[n for _,n in samples])))
