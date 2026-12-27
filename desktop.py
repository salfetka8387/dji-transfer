"""Local hand-off with the user's Telegram Desktop app. No access to Telegram session databases."""

import time
import threading
import io
import os
import bisect
import zipfile
from contextlib import ExitStack
import subprocess
from pathlib import Path
from storage import check, sig, valid, need

DOWNLOADS = Path.home() / "Downloads"
INBOX = DOWNLOADS / "Telegram Desktop"
FALLBACK = Path.home() / "Movies" / "DJI Transfer" / "Входящие"
# Desktop displays sizes rounded or truncated to tenths of a MiB.
ROUNDING = 105000


class Waiting(Exception):
    def __init__(self, stage, **payload):
        self.data = {"stage": stage, **payload}


def transfer_path(n):
    need(valid(n) and Path(n).name == n, "Недопустимое имя вложения")
    return INBOX / n


def is_writing(path):
    status = subprocess.run(["/usr/sbin/lsof", "-Ffa", str(path)], capture_output=True, timeout=8)
    return any(line in (b"aw", b"au") for line in status.stdout.splitlines())


# A pending macOS Files & Folders prompt must never block the queue.
probes = {}


def readable(p, stamp):
    def probe(result):
        try:
            with p.open("rb") as stream:
                result.append(bool(stream.read(1)))
        except OSError:
            result.append(False)

    k = tuple(stamp)
    entry = probes.get(k)
    if not entry or (entry[1] == [False] and time.monotonic() - entry[2] > 60):
        result = []
        thread = threading.Thread(target=probe, args=(result,), daemon=True)
        probes[k] = entry = (thread, result, time.monotonic())
        thread.start()
    entry[0].join(timeout=0.25)
    return entry[1] == [True]


def candidates(name):
    transfer_path(name)
    stem, suffix = Path(name).stem, Path(name).suffix
    for parent in [FALLBACK, INBOX, DOWNLOADS]:
        for filename in [name] + [f"{stem} ({i}){suffix}" for i in range(1, 6)]:
            p = parent / filename
            try:
                stamp = sig(p)
            except (FileNotFoundError, PermissionError):
                continue
            yield p, stamp


def local_part(d):
    for p, stamp in candidates(d["name"]):
        margin = 0 if d.get("exact") or d.get("id") or d.get("partsha") else ROUNDING
        if stamp[2] < 1 or (d["size"] and abs(stamp[2] - d["size"]) > margin):
            continue
        if not readable(p, stamp) or is_writing(p):
            continue
        return dict(path=str(p), sig=stamp, size=stamp[2])
    return None


def from_downloads(f):
    need(f["complete"], "Не все тома архива есть в «Избранном».")
    docs = []
    missing = []
    for part in f["parts"]:
        local = local_part(part)
        if not local:
            missing.append(part["name"])
            continue
        docs.append(dict(part, **local))
    if missing:
        raise Waiting("inbox", names=missing)
    return dict(f, parts=docs, live=True, size=sum(p["size"] for p in docs))


class DesktopSource:
    async def fetch(self, client, docs):
        for d in docs:
            check(d)
        return docs

    async def iter_download(self, m, offset=0, request_size=524288):
        with check(m).open("rb") as stream:
            stream.seek(offset)
            for b in iter(lambda: stream.read(request_size), b""):
                yield b
        check(m)


def request_send(paths):
    # macOS hands local files to the official app; no key presses or session access.
    need(paths and all(p.is_file() for p in paths), "Пакет отправки недоступен")
    subprocess.run(
        ["/usr/bin/open", "-b", "com.tdesktop.Telegram", *map(str, paths)], check=True, timeout=30
    )


def receipt_file(name, since, length):
    # Only an independent, finished download can establish byte equality.

    for p, stamp in candidates(name):
        if stamp[2] != length:
            continue
        born = int(getattr(p.stat(), "st_birthtime", 0) * 1e9)
        if max(born, stamp[3]) >= since and readable(p, stamp) and not is_writing(p):
            return p
    return None


class Volumes(io.BufferedIOBase):
    """Read downloaded ZIP volumes as one seekable file without another copy on disk."""

    def __init__(self, streams):
        super().__init__()
        self.files = streams
        self.offset = 0
        self.ends = [0]
        for f in streams:
            self.ends.append(self.ends[-1] + os.fstat(f.fileno()).st_size)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.offset

    def seek(self, position, origin=os.SEEK_SET):
        pos = position + {os.SEEK_SET: 0, os.SEEK_CUR: self.offset, os.SEEK_END: self.ends[-1]}[origin]
        if pos < 0:
            raise OSError("Отрицательное смещение в архиве")
        self.offset = pos
        return pos

    def read(self, size=-1):
        stop = self.ends[-1] if size < 0 else min(self.ends[-1], self.offset + size)
        chunks = []
        while self.offset < stop:
            i = bisect.bisect_right(self.ends, self.offset) - 1
            f = self.files[i]
            f.seek(self.offset - self.ends[i])
            b = f.read(min(stop, self.ends[i + 1]) - self.offset)
            need(b, "Обрыв тома ZIP")
            chunks.append(b)
            self.offset += len(b)
        return b"".join(chunks)


def unpack_volumes(f, n, target, tmp, pulse):
    from transfers import digest, unpack, install

    out = tmp.with_suffix(".original")
    out.unlink(missing_ok=True)
    try:
        with ExitStack() as stack:
            streams = []
            for d in f["parts"]:
                if d.get("partsha"):
                    need(
                        digest(check(d), pulse, "Проверка тома ZIP") == d["partsha"],
                        "Том ZIP отличается от отправленного",
                    )
                streams.append(stack.enter_context(check(d).open("rb")))
            with Volumes(streams) as archive:
                sha = unpack(archive, n, out, f.get("sha"), pulse, length=archive.ends[-1])
            for d in f["parts"]:
                check(d)
        proof = install(out, target, sha, pulse)
        tmp.unlink(missing_ok=True)
        return proof
    except zipfile.BadZipFile:
        raise ValueError("Архив повреждён или неполон. Проверь все тома в «Избранном».")
    finally:
        out.unlink(missing_ok=True)
