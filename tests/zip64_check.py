"""Integration test for legacy split ZIP64 and resumable restoration, without network."""

import asyncio, subprocess, tempfile, hashlib, sys, os, shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from storage import remote_groups
from transfers import download, Stop


class LocalAdapter:
    async def fetch(self, client, docs):
        return docs

    async def iter_download(self, m, offset=0, request_size=524288):
        print("read", m["name"], "offset", offset, flush=True)
        self.calls.append((m["id"], offset))
        with self.path.open("rb") as stream:
            stream.seek(m["start"] + offset)
            remaining = m["size"] - offset
            while remaining:
                b = stream.read(min(request_size, remaining))
                assert b
                yield b
                remaining -= len(b)


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as src:
        for b in iter(lambda: src.read(4194304), b""):
            h.update(b)
    return h.hexdigest()


async def check():
    size = 4 * 1024**3 + 220000999
    limit = 3900000000
    with tempfile.TemporaryDirectory(prefix="zip64-test-", dir=Path(__file__).resolve().parent) as d:
        root = Path(d)
        out = root / "output"
        out.mkdir()
        if shutil.disk_usage(root).free < size * 4:
            raise Exception("Недостаточно пространства для теста")
        n = "CAM_20240425000000_0000_D.MP4"
        src = root / n
        with src.open("wb") as stream:
            for mark in (0, limit - 512, limit, 2**32 - 2048, 2**32, size - 4096):
                stream.seek(mark)
                stream.write(os.urandom(4096))
        assert src.stat().st_size == size
        cl = LocalAdapter()
        cl.path = root / "saved.zip"
        print("building ZIP64", size, flush=True)
        with cl.path.open("wb") as f:
            subprocess.run(["/usr/bin/zip", "-0", "-X", "-q", "-j", "-", str(src)], stdout=f, check=True)
        docs = [
            dict(
                id=i + 1,
                start=i * limit,
                day="2024-04-25",
                name=n + ".zip.%03d" % (i + 1),
                size=min(limit, cl.path.stat().st_size - i * limit),
            )
            for i in (0, 1)
        ]
        day, filename, f = next(remote_groups(docs[::-1]))
        assert filename == n and f["complete"] and f["live"]
        tmp = root / "restore.part"
        target = out / n
        cl.calls = []

        def pause(stage, at, total):
            if stage.startswith("Загрузка") and at > limit + 1048576:
                raise Stop

        try:
            await download(cl, cl, n, f, target, tmp, pause)
        except Stop:
            pass
        assert not target.exists() and tmp.stat().st_size > limit
        cl.calls = []
        print("resuming at", tmp.stat().st_size, flush=True)
        await download(cl, cl, n, f, target, tmp, lambda *a: None)
        assert len(cl.calls) == 1 and cl.calls[0][0] == 2 and cl.calls[0][1] > 0
        assert not tmp.exists() and target.stat().st_size == size
        assert sha(target) == sha(src)
        print("PASS >4 GiB ZIP64 legacy, reverse order, resume, CRC, SHA-256, no partial file", flush=True)


if __name__ == "__main__":
    asyncio.run(check())
