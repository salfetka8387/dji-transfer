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
from storage import check, sig, valid, need, key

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
    if status.returncode and (status.returncode != 1 or status.stderr or status.stdout):
        return True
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


def camera_document(n):
    import re
    return isinstance(n, str) and valid(n) and bool(re.fullmatch(
        r"(?:CAM|DJI)_[A-Za-z0-9_-]+\.[a-zA-Z0-9]{2,8}(?:\.zip\.\d{3,})?", n, re.I))


_compiler = threading.Lock()
_bridge = None


def helper_path():
    """Build once per local service, outside the installed read-only release."""
    import tempfile
    global _bridge
    with _compiler:
        if _bridge is None:
            directory = tempfile.TemporaryDirectory(prefix="dji-desktop-")
            try:
                subprocess.run(["/usr/bin/swiftc",str(Path(__file__).with_name("saved.swift")),
                                "-o",str(Path(directory.name)/"bridge")], check=True,timeout=120,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except Exception:
                directory.cleanup()
                raise
            _bridge = directory
        return str(Path(_bridge.name)/"bridge")


def native(action, names, anchors, j, pulse, sizes=None):
    """Use Saved Messages controls only. No application session files or clipboard."""
    import json
    import select
    import tempfile
    from storage import folder

    need(action in ("download","tag","check") and names and len(names) == len(set(names))
         and all(camera_document(n) for n in [*names, *anchors]), "Проверь имена вложений.")
    if action == "download":
        folder(FALLBACK.parent.parent, FALLBACK.parent.name, FALLBACK.name)
    params = dict(action=action, names=names, anchors=anchors, inbox=str(FALLBACK), sizes=sizes)
    cmd = [helper_path()]
    if action != "check":
        subprocess.run(["/usr/bin/open", "-b", "com.tdesktop.Telegram"], check=True, timeout=10)
    # The helper may be interrupted between capturing the window and removing
    # its temporary image. Bound each invocation to a private parent directory.
    with ExitStack() as stack:
        temp = stack.enter_context(tempfile.TemporaryDirectory(prefix="dji-check-"))
        proc = stack.enter_context(subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            bufsize=0, env=dict(os.environ, TMPDIR=temp)))
        complete = set()
        deadline = time.monotonic() + (100 if action=="check" else 180 + 10*len(names))
        try:
            payload = memoryview(json.dumps(params).encode())
            while payload:
                written = proc.stdin.write(payload)
                if not written:
                    raise BrokenPipeError()
                payload = payload[written:]
            proc.stdin.close()
            while time.monotonic() < deadline:
                pulse("Сохранение вложений" if action == "download" else "Метка 📺", len(complete),len(names))
                if not select.select([proc.stdout],[],[],.35)[0]:
                    continue
                line = proc.stdout.readline()
                if not line:
                    break
                if line.startswith(b"ok "):
                    idx = int(line[3:])
                    if 0 <= idx < len(names):
                        complete.add(names[idx])
                        j["desktopCount"] = len(complete)
                if line.startswith(b"stop "):
                    break
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
        return complete


def assist(engine, job, pulse):
    from storage import BASE
    from pipeline import RESERVE
    import shutil

    # The request is intentionally transient. A restart cannot replay UI actions.
    with engine.lock:
        mode = engine.assist.pop(job["id"], None)
    if not mode or engine.lib.base != BASE:
        return
    job.pop("desktopNote",None)
    job["desktopCount"] = 0
    try:
        if mode == "tag":
            docs = job["outgoing"]["docs"]
            names = [d["name"] for d in docs]
            tagged = native("tag",names,names,job,pulse)
            if not tagged:
                job["desktopNote"] = "Поставь 📺 в «Избранном» вручную. Доставка сохранена."
            else:
                job["taggedGroups"] = job.get("taggedGroups",0) + 1
            return
        groups = {}
        confirmed = set(job["done"])
        with engine.lib.lock:
            for i, (ident,n,loc,version) in enumerate(job["entries"]):
                if loc != "tg" or i in confirmed:
                    continue
                remote = engine.lib.rows[ident]["files"][n][loc]
                need(remote.get("complete") and key(remote) == version, "Источник изменился")
                groups.setdefault(ident,[]).append(remote)
        free = shutil.disk_usage(engine.temp).free - RESERVE
        names, anchors = [], []
        for files in groups.values():
            docs = [d for f in files for d in f["parts"]]
            missing = [d for d in docs if not local_part(d)]
            if not missing:
                continue
            need(all(d.get("size",0)>0 for d in docs), "Проверь размеры вложений.")
            need_bytes = sum(f["size"] for f in files) + sum(d["size"] for d in missing)
            if need_bytes > free:
                job["desktopNote"] = "Для всех вложений и распаковки нужно больше места. Выбери меньше записей."
                break
            free -= need_bytes
            anchors.extend(d["name"] for d in docs)
            names.extend(d["name"] for d in missing if not os.path.lexists(FALLBACK/d["name"]))
        if names:
            seen = native("download",names,anchors,job,pulse)
            if len(seen) < len(names):
                job["desktopNote"] = "Часть вложений не найдена. Открой нужный день в «Избранном» или сохрани файлы вручную."
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        job["desktopNote"] = ("Поставь 📺 в «Избранном» вручную. Доставка сохранена." if mode=="tag"
                              else "Открой «Избранное» и разреши управление Mac. Можно скачать файлы вручную.")


def inventory(lib):
    """Portable hints, without paths, account identifiers, chat contents or receipts."""
    with lib.lock:
        return dict(format="dji-index-v1", files=[
            dict(name=d["name"], size=d["size"], day=d["day"]) for d in lib.data["remote"]
            if camera_document(d["name"]) and d["size"] > 0])


def import_inventory(engine, items):
    import datetime as dt
    from storage import filedate
    lib = engine.lib
    with engine.lock, lib.lock:
        need(not engine.deleting and not engine.active and
             all(j["state"] in ("done","cancelled") for j in engine.jobs), "Дождись остановки передачи")
        need(isinstance(items,list) and 0 < len(items) <= 7000, "Проверь список DJI.")
        existing = {p["name"] for p in lib.data["remote"]}
        protected = {p["name"].split(".zip.")[0] for p in lib.data["remote"]
                     if p.get("id") or p.get("sha")}
        additions = {}
        for doc in items:
            need(isinstance(doc,dict) and set(doc) == {"name","size","day"}, "Проверь список DJI.")
            name, size = doc["name"],doc["size"]
            need(camera_document(name) and type(size) == int and 0<size<=4_500_000_000 and
                 isinstance(doc["day"],str), "Проверь список DJI.")
            if name in existing or name.split(".zip.")[0] in protected:
                continue
            day = filedate(name,doc["day"])
            try:
                need(dt.date.fromisoformat(day).isoformat() == day,"Проверь список DJI.")
            except ValueError:
                raise ValueError("Проверь список DJI.")
            record=dict(name=name,day=day,size=size)
            need(additions.get(name,record)==record, "В списке есть конфликт размеров.")
            additions[name]=record
        if additions:
            lib.data["remote"].extend(additions.values())
            lib.commit()
            lib.scan()
        return dict(added=len(additions))
