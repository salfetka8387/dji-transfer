"""Single persistent worker. Destructive requests are never replayed."""

import asyncio
import contextlib
import copy
import re
import stat
import hashlib
import os
import secrets
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from pathlib import Path

from cloud import Cloud, fail
import desktop
import pipeline
from storage import (
    CHUNK,
    PART,
    SIDES,
    check,
    folder,
    key,
    load,
    need,
    receipt_checked,
    save,
    sig,
)


def fingerprint(f, loc):
    # Remounts change st_dev. The volume UUID is already bound into loc.
    if loc.startswith("sd") and f.get("path"):
        return key([loc, Path(f["path"]).name, f["size"], f["sig"][3]])
    return key(f)


def space(path, n):
    free = shutil.disk_usage(path).free
    need(
        free >= n + 512 * 1024**2,
        f"Для операции нужно {n / 1e9:.2f} ГБ и запас 0,54 ГБ. Свободно {free / 1e9:.2f} ГБ.",
    )


def digest(path, pulse, phase="Проверка"):
    s = sig(path)
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for b in iter(lambda: stream.read(CHUNK), b""):
            h.update(b)
            pulse(phase, stream.tell(), s[2])
    need(sig(path) == s, "Файл изменился во время проверки")
    return h.hexdigest()


def install(part, target, expected, pulse):
    stamp = sig(part)
    need(digest(part, pulse) == expected, "Копия не совпадает с оригиналом")
    if target.exists():
        stamp = sig(target)
        need(digest(target, pulse) == expected, "Файл с таким именем уже существует и отличается")
        need(sig(target) == stamp, "Файл изменился во время проверки")
    else:
        need(sig(part) == stamp, "Файл изменился во время проверки")
        os.link(part, target, follow_symlinks=False)
        fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    part.unlink()
    current = sig(target)
    need(stamp[:4] == current[:4], "Файл изменился во время проверки")
    return expected, current


@contextlib.contextmanager
def partial_file(path):
    # A crash between link() and unlink() can leave two names for the finished
    # file. Never truncate through that alias or follow a dangling symlink.
    need(path.resolve() == path.absolute(), "Файл перемещён или заменён ссылкой")
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
             sig(path)[:2] == [info.st_dev, info.st_ino], "Файл перемещён или заменён ссылкой")
        with os.fdopen(fd, "r+b", closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


def copy_file(f, target, tmp, pulse):
    path = check(f)
    need(f["size"] > 0, "Пустой исходный файл")
    if target.exists():
        stamp = sig(target)
        sha = digest(path, pulse)
        need(sha == digest(target, pulse), "В медиатеке есть другой файл с таким именем")
        check(f)
        need(sig(target) == stamp, "Файл изменился во время проверки")
        if tmp.exists() and sig(tmp) == stamp:
            # Complete an interrupted link/unlink before recording the ctime.
            tmp.unlink()
            current = sig(target)
            need(current[:4] == stamp[:4], "Файл изменился во время проверки")
            stamp = current
        return sha, stamp
    h = hashlib.sha256()
    with path.open("rb") as src, partial_file(tmp) as dst:
        previous = os.fstat(dst.fileno()).st_size
        if previous > f["size"]:
            dst.truncate(0)
            previous = 0
        while src.tell() < previous:
            b = src.read(min(previous - src.tell(), CHUNK))
            if not b or dst.read(len(b)) != b:
                src.seek(0)
                dst.truncate(0)
                h = hashlib.sha256()
                break
            h.update(b)
            pulse("Проверка сохранённой части", src.tell(), f["size"])
        dst.seek(0, 2)
        space(target.parent, f["size"] - dst.tell())
        for b in iter(lambda: src.read(CHUNK), b""):
            dst.write(b)
            h.update(b)
            pulse("Копирование", src.tell(), f["size"])
        dst.flush()
        os.fsync(dst.fileno())
        need(dst.tell() == f["size"], "Файл скопирован не полностью")
    check(f)
    os.utime(tmp, ns=(f["sig"][3], f["sig"][3]))
    return install(tmp, target, h.hexdigest(), pulse)


def import_copy(lib, ident, loc, source, target, tmp, pulse):
    proof = copy_file(source, target, tmp, pulse)
    return lib.installed(ident, "mac", target, proof, (loc, source))


def upload_digest(lib, versions, source, pulse):
    """Complete the local check before handoff. Reuse hashes computed during import."""
    expected = None
    for loc, f in [(source, versions[source])] + [(l, f) for l, f in versions.items()
            if l != source and f.get("path") and not f.get("offline")]:
        path = check(f)
        sha = lib.known_sha(loc, f)
        if not sha:
            sha = digest(path, pulse, "Сверка при выгрузке")
            lib.remember(loc, path, (sha, f["sig"]))
        need(expected is None or expected == sha, "Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.")
        expected = sha
    return expected


def unpack(path, n, out, sha, pulse, length=None):
    with zipfile.ZipFile(path) as z:
        info = z.infolist()
        need(len(info) == 1 and info[0].filename == n and not info[0].is_dir(), "В ZIP другой файл")
        size = info[0].file_size
        need(
            0 < size <= (length if length is not None else path.stat().st_size) * 8,
            "Некорректный размер ZIP",
        )
        space(out.parent, size)
        h = hashlib.sha256()
        with z.open(info[0]) as src, out.open("xb") as dst:
            for b in iter(lambda: src.read(CHUNK), b""):
                h.update(b)
                dst.write(b)
                pulse("Распаковка", dst.tell(), size)
            dst.flush()
            os.fsync(dst.fileno())
            need(dst.tell() == size, "Неполный архив")
    need(not sha or sha == h.hexdigest(), "Не совпала контрольная сумма оригинала")
    return h.hexdigest()


@contextlib.contextmanager
def download_file(tmp, docs, zipped):
    # Legacy split archives lack per-volume digests. Bind interrupted work
    # to this exact manifest and inode. ZIP CRC is still checked on extraction.
    legacy = zipped and not any(d.get("partsha") for d in docs)
    checkpoint = tmp.with_suffix(".resume")
    with partial_file(tmp) as out:
        if not legacy:
            yield out, False
            return
        manifest = key(docs)
        saved = None
        with contextlib.suppress(OSError, ValueError):
            if checkpoint.exists():
                sig(checkpoint)
                saved = load(checkpoint)
        if saved != [manifest, sig(tmp)]:
            out.truncate(0)
        try:
            yield out, True
        except Exception:
            with contextlib.suppress(OSError, ValueError):
                out.flush()
                os.fsync(out.fileno())
                save(checkpoint, [manifest, sig(tmp)])
            raise
        checkpoint.unlink(missing_ok=True)


async def download(cloud, client, n, f, target, tmp, pulse):
    need(f["live"] and f["complete"], "Не все части доступны. Обнови Telegram.")
    docs = f["parts"]
    need(docs and all(d["size"] > 0 for d in docs), "Не все части доступны. Обнови Telegram.")
    msgs = await cloud.fetch(client, docs)
    need(len(msgs) == len(docs), "Не все части доступны. Обнови Telegram.")
    zipped = bool(PART.fullmatch(docs[0]["name"]))
    length = sum(d["size"] for d in docs)
    need(zipped or len(docs) == 1, "Не все части доступны. Обнови Telegram.")
    start = 0
    with download_file(tmp, docs, zipped) as (out, legacy_zip):
        prev = min(length, os.fstat(out.fileno()).st_size)
        out.truncate(prev)
        space(target.parent, length - prev + (f["size"] if zipped else 0))
        for d, m in zip(docs, msgs):
            h = hashlib.sha256()
            expected = d.get("partsha") or (not zipped and f.get("sha"))
            count = max(0, min(d["size"], prev - start)) if expected or legacy_zip else 0
            if count < d["size"]:
                count = count // 524288 * 524288
            out.seek(start)
            while expected and out.tell() < start + count:
                b = out.read(min(CHUNK, start + count - out.tell()))
                need(b, "Обрыв временной копии")
                h.update(b)
                pulse("Проверка сохранённой части", out.tell(), length)
            if count < d["size"]:
                out.truncate(start + count)
                prev = start + count
                out.seek(0, 2)
                async for b in client.iter_download(m, offset=count, request_size=524288):
                    need(b and count + len(b) <= d["size"], "Не удалось скачать вложение полностью")
                    h.update(b)
                    out.write(b)
                    count += len(b)
                    pulse("Загрузка из Telegram", start + count, length)
            need(count == d["size"], "Не удалось скачать вложение полностью")
            if expected and expected != h.hexdigest():
                out.truncate(start)
                raise ValueError("Повреждена часть архива. Повтори задачу.")
            start += count
        out.flush()
        os.fsync(out.fileno())
    if zipped:
        out = tmp.with_suffix(".original")
        out.unlink(missing_ok=True)
        try:
            sha = unpack(tmp, n, out, f.get("sha"), pulse)
            proof = install(out, target, sha, pulse)
            tmp.unlink()
            return proof
        except zipfile.BadZipFile:
            tmp.unlink(missing_ok=True)
            raise ValueError("Архив повреждён или не хватает последней части. Оригиналы сохранены.")
        finally:
            out.unlink(missing_ok=True)
    else:
        return install(tmp, target, f.get("sha") or h.hexdigest(), pulse)



def remove_staging(targets, advance):
    """Check the whole selection before removing a single link."""
    paths = []
    ends = set()
    for location, group in targets:
        need(location == "staged", "Проверь папку временных файлов")
        for member in group["members"]:
            aliases = member["aliases"]
            first = check(aliases[0])
            for f in aliases:
                need(check(f).samefile(first), "Временная часть изменилась")
                paths.append(f)
        ends.add(len(paths))
    need(len(paths) == len({f["path"] for f in paths}), "Проверь папку временных файлов")
    for _,group in targets:
        if group["survivor"]:
            check(group["survivor"])
    for f in paths:
        check(f)
    touched = set()
    for index, f in enumerate(paths, 1):
        path = Path(f["path"])
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            stamp = [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]
            inode = tuple(stamp[:2])
            # Unlinking the first hard link changes ctime on the remaining aliases.
            need(stamp == f["sig"] or (inode in touched and stamp[:4] == f["sig"][:4]),
                 "Временная часть изменилась")
            os.unlink(path.name, dir_fd=fd)
            touched.add(inode)
        finally:
            os.close(fd)
        if index in ends:
            advance()


class Stop(Exception):
    pass


class Engine:
    def __init__(self, lib):
        self.lib = lib
        self.tg = Cloud(lib)
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.file = lib.base / "jobs.json"
        self.jobs = load(self.file, [])
        self.dirty = False
        self.pending_cleanup = []
        from live_progress import ordered_proofs
        lib.ordered_proofs = ordered_proofs(lib.base, self.jobs)
        self.tokens = {}
        self.readings = {}
        self.assist = {}
        self.observed = set()
        self.rates = {}
        self.removal = None
        self.deleting = False
        self.active = None
        self.temp = folder(lib.base, "scratch")
        for j in self.jobs:
            if j["state"] == "running":
                j.update(state=j.pop("stop", None) or "queued", stage="Возобновление")
                if j["state"] == "cancelled":
                    self.cleanup(j)
        for p in lib.base.glob(".upload-dji-zip-*"):
            with contextlib.suppress(OSError):
                if re.fullmatch(r"\.upload-dji-zip-[a-z0-9_]{8}", p.name) and not p.is_symlink() and p.is_file():
                    p.unlink()

    def persist(self):
        with self.lock:
            try:
                save(self.file, self.jobs)
            except OSError:
                self.dirty = True
                raise
            self.dirty = False
            while self.pending_cleanup:
                self.cleanup(self.pending_cleanup.pop())

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start()
        threading.Thread(target=self.measure, daemon=True, name="Telegram progress").start()

        threading.Thread(target=self.observe, daemon=True, name="Visible album check").start()

    def observe(self):
        from storage import BASE
        if self.lib.base != BASE:
            return
        while True:
            time.sleep(5)
            try:
                self.observe_group()
            except (ValueError, OSError, subprocess.SubprocessError):
                continue

    def observe_group(self):
        # Read-only while looking for proof. Never activate a chat on a timer.
        with self.lock:
            pending = next((j for j in self.jobs if j["state"] == "waiting" and
                j.get("wait",{}).get("stage") == "send" and
                j.get("outgoing",{}).get("packet") in self.observed), None)
            if not pending or self.active or self.deleting:
                return
            out = pending["outgoing"]
            packet = out["packet"]
            docs = out["docs"]
            sizes = {d["name"]:d["size"] for d in docs}
            if len(sizes) != len(docs):
                return
            pipeline.ensure_idle(self,pending)
        matches = desktop.native("check",list(sizes),list(sizes),{},lambda *_: None,sizes)
        if matches == set(sizes):
            with self.lock:
                if packet in self.observed and pending.get("outgoing") is out and not self.active:
                    self.control(pending["id"], "audit", dict(packet=packet,tag=True,
                                 checks=["files","groups","delivery"]))

    def measure(self):
        from live_progress import offsets, Rate
        while True:
            with self.lock:
                paths = [(j["id"],d["name"],str(self.temp/(j["id"]+"-send")/d["name"]))
                         for j in self.jobs if j.get("weights") and j["state"] not in ("cancelled","done")
                         for packet in pipeline.packets(j) for d in packet["docs"]]
            if paths:
                try:
                    observed = offsets()
                    with self.lock:
                        for ident, name, path in paths:
                            if path in observed:
                                counts = self.readings.setdefault(ident, {})
                                counts[name] = max(counts.get(name, 0), observed[path])
                        for j in self.jobs:
                            if j["action"]!="archive" or not j.get("weights") or j["state"] in ("cancelled","done"):
                                continue
                            progress = pipeline.job_progress(j,self.readings.get(j["id"]))["meter"]
                            recent, avg = self.rates.setdefault(j["id"], Rate()).update(time.time(),progress["at"])
                            left = max(0,j["size"]-progress["at"])
                            j["rate"] = dict(speed=recent, eta=round(left/avg) if left and avg and recent else None,
                                             measured=time.time())
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
            time.sleep(3)


    def view(self):
        with self.lock:
            return dict(
                jobs=copy.deepcopy([
                    ({
                        k: v
                        for k, v in j.items()
                        if k
                        not in (
                            "entries",
                            "done",
                            "stop",
                            "createdFiles",
                            "outgoing",
                            "submittedGroups",
                            "weights",
                            "tagRequests",
                            "verifiedParts",
                            "prepared",
                        )
                    } | pipeline.job_progress(j, self.readings.get(j["id"])))
                    for j in reversed(self.jobs)
                ]),
                telegram=self.tg.status,
                tgError=self.tg.error,
                queueError="Не удалось сохранить очередь. Проверь место на Mac. Запись повторится автоматически." if self.dirty else "",
                deleting=self.deleting,
                removal=dict(self.removal) if self.removal else None,
            )

    def entries(self, action, ids, source=None):
        entries = []
        size = 0
        with self.lib.lock:
            for ident in dict.fromkeys(ids):
                r = self.lib.rows.get(ident)
                need(r and not r.get("conflict"), "Есть конфликт имён или список изменился")
                main = [fs for n, fs in r["files"].items() if Path(n).suffix[1:].upper() not in SIDES]
                if action == "upload" and main and not any("mac" in v or "work" in v for v in main):
                    continue
                if (
                    action == "download"
                    and main
                    and not any(v.get("tg", {}).get("complete") for v in main)
                ):
                    continue
                importing = action == "copy" and any(
                    "mac" not in v and "work" not in v and any(l in self.lib.drives for l in v)
                    for v in main
                )
                for n, fs in r["files"].items():
                    local = next((l for l in ["mac", "work"] if l in fs), None)
                    card = next(
                        (l for l in fs if l in self.lib.drives and (not source or l == source)), None
                    )
                    remote = fs.get("tg", {})
                    if action == "collect":
                        if "mac" in fs or "work" not in fs:
                            continue
                        loc = "work"
                    elif action == "copy":
                        if not card or "mac" in fs or ("work" in fs and not importing):
                            continue
                        loc = card
                    elif action == "upload":
                        if not local or remote.get("complete"):
                            continue
                        loc = local
                    elif action == "download":
                        if local or not remote.get("complete"):
                            continue
                        loc = "tg"
                    else:
                        raise ValueError("Неизвестное действие")
                    f = fs[loc]
                    entries.append([ident, n, loc, fingerprint(f, loc)])
                    size += f["size"]
        return entries, size

    def add(self, action, ids, source=None, assist=False):
        with self.lock:
            need(not self.deleting, "Дождись окончания удаления")
            if action not in ("copy", "collect", "archive", "onmac", "dayrestore"):
                need(self.tg.status == "ready", "Сначала подключи Telegram")
            if action in ("onmac", "archive", "dayrestore"):
                entries, size = pipeline.selection(self, action, ids, source)
                need(entries, "Нет новых файлов для передачи")
            elif action == "sync":
                entries, size = [], 0
            else:
                entries, size = self.entries(action, ids, source)
                need(entries, "Нет подходящих файлов для этого действия")
            if action in ("copy", "collect", "download"):
                extra = max(
                    (
                        sum(p["size"] for p in self.lib.rows[i]["files"][n]["tg"]["parts"])
                        for i, n, l, _ in entries
                        if l == "tg" and len(self.lib.rows[i]["files"][n]["tg"]["parts"]) > 1
                    ),
                    default=0,
                )
                space(self.temp, size + extra)
            busy = {
                tuple(x[:2])
                for j in self.jobs
                if j["state"] not in ("done", "cancelled")
                for x in j["entries"]
            }
            need(not any(tuple(x[:2]) in busy for x in entries), "Некоторые файлы уже в очереди")
            j = dict(
                id=uuid.uuid4().hex,
                action=action,
                transport="api" if self.tg.status == "ready" else "desktop",
                entries=entries,
                state="queued",
                done=[],
                size=size,
                stage="В очереди",
                total=len(entries),
                index=0,
                at=0,
                amount=0,
                speed=0,
                error="",
                name="",
                created=int(time.time()),
            )
            if action in ("archive","dayrestore","onmac","copy","collect"):
                with self.lib.lock:
                    j["weights"] = [[self.lib.rows[i]["day"], self.lib.rows[i]["files"][n][loc]["size"]]
                                    for i,n,loc,_ in entries]
            if action == "dayrestore":
                with self.lib.lock:
                    days = {self.lib.rows[e[0]]["day"] for e in entries}
                    need(len(days) == 1, "Выбери один день")
                    j["downloadDay"] = next(iter(days))
                    if not all(self.lib.rows[i]["files"][n][loc].get("live") for i,n,loc,_ in entries):
                        j["transport"] = "desktop"
            if assist:
                need(action in ("dayrestore","onmac") and j["transport"] == "desktop"
                     and any(e[2] == "tg" for e in entries), "Проверь источник загрузки.")
                self.assist[j["id"]] = "download"
            self.jobs.append(j)
            try:
                self.persist()
            except Exception:
                self.jobs.pop()
                self.assist.pop(j["id"], None)
                raise
            self.wake.set()
            return j["id"]

    def cleanup(self, j):
        if j.get("submittedGroups") or j.get("outgoing", {}).get("submitted"):
            return
        # Only touch generated paths. Finder may contain unrelated files even
        # inside the staging directory. Cleanup errors cannot stop the worker.
        if not re.fullmatch("[0-9a-f]{32}", j["id"]):
            return
        for index in range(len(j["entries"])):
            for ext in ("part", "original", "resume"):
                part = self.temp / f'{j["id"]}-{index}.{ext}'
                with contextlib.suppress(OSError, ValueError):
                    if part.exists():
                        sig(part)
                        part.unlink()
        send = self.temp / (j["id"] + "-send")
        try:
            if send.is_symlink() or not send.is_dir():
                return
        except OSError:
            return
        for name, stamp in j.get("prepared", {}).items():
            with contextlib.suppress(OSError, ValueError):
                if Path(name).name == name and sig(send / name)[:4] == stamp:
                    (send / name).unlink()
        with contextlib.suppress(OSError):
            send.rmdir()

    @contextlib.contextmanager
    def edit_queue(self, ident, op):
        """Rollback an uncommitted user action, keeping worker references alive."""
        jobs, assist, observed = self.jobs, self.assist.copy(), self.observed.copy()
        job = next((j for j in jobs if j["id"] == ident), None)
        hidden = [(j, j.get("hidden")) for j in jobs] if op == "clear" else []
        running = job and job["state"] == "running"
        previous = job.get("stop") if running else copy.deepcopy(job)
        try:
            yield
            self.persist()
        except Exception:
            self.jobs, self.assist, self.observed = jobs, assist, observed
            for j, flag in hidden:
                if flag is None:
                    j.pop("hidden", None)
                else:
                    j["hidden"] = flag
            if job and op != "clear":
                if not running:
                    job.clear()
                    job.update(previous)
                elif previous is None:
                    job.pop("stop", None)
                else:
                    job["stop"] = previous
            raise
        if op == "cancel" and not running:
            self.cleanup(job)
        self.wake.set()

    def control(self, ident, op, packet=None):
        with self.lock, self.edit_queue(ident, op):
            if op == "clear":
                # A cleared transfer can still own temporary copies. Keep its
                # manifest for location counts and explicit cleanup.
                kept = []
                for job in self.jobs:
                    if job["state"] not in ("done","cancelled"):
                        kept.append(job)
                    elif job["state"] == "done" and any(
                        part.get("staged") for part in job.get("verifiedParts",{}).values()):
                        job["hidden"] = True
                        kept.append(job)
                self.jobs = kept
            else:
                j = next((j for j in self.jobs if j["id"] == ident), None)
                need(j is not None, "Нет такой задачи")
                state = j["state"]
                if op in ("resume", "resend", "ack", "audit") and j.get("wait", {}).get("stage") == "ordered":
                    raise ValueError("Отправка уже идёт по порядку в Telegram Desktop.")
                if op == "desktopDownload":
                    need(j.get("transport")=="desktop" and j["state"]=="waiting" and
                         j["action"] in ("dayrestore","onmac") and j.get("wait",{}).get("stage")=="inbox",
                         "Статус задачи изменился")
                    self.assist[j["id"]] = "download"
                    j.pop("wait", None)
                    j.update(state="queued", stop=None, error="", stage="В очереди")
                elif op == "submitted":
                    pipeline.submit_group(j, packet)
                    self.observed.add(packet)
                    j.pop("wait", None)
                    j.update(state="queued", stop=None, error="", stage="В очереди")
                elif op in ("resume", "resend", "ack", "audit") and state in ("error", "paused", "waiting"):
                    if op in ("ack", "audit"):
                        tag = False
                        if op == "audit":
                            need(isinstance(packet, dict) and packet.get("checks") == ["files", "groups", "delivery"],
                                 "Сначала сверь имена, размеры, группы и доставку.")
                            tag = packet.get("tag") is True
                            packet = packet.get("packet")
                        need(
                            state == "waiting"
                            and j.get("wait", {}).get("stage") == "send"
                            and packet
                            and j.get("outgoing", {}).get("packet") == packet,
                            "Проверь отправляемые файлы заново.",
                        )
                        pipeline.ensure_idle(self,j)
                        if op == "audit":
                            j["outgoing"]["auditedAt"] = int(time.time())
                            if tag:
                                self.assist[j["id"]] = "tag"
                        self.observed.discard(packet)
                        j["outgoing"]["ack"] = True
                    if op == "resend":
                        need(j.get("outgoing"), "Нет подготовленных файлов")
                        need(not j["outgoing"].get("submitted"),"Файлы уже в очереди Telegram.")
                        j["outgoing"]["retry"] = True
                    j.pop("wait", None)
                    j.update(state="queued", stop=None, error="", stage="В очереди")
                elif op in ("pause", "cancel") and state not in ("done", "cancelled"):
                    need(op != "cancel" or not (j.get("submittedGroups") or
                         j.get("outgoing", {}).get("submitted")), "Сначала подтверди отправленные группы.")
                    self.assist.pop(ident, None)
                    self.observed.difference_update(a["packet"] for a in pipeline.packets(j))
                    stop = "paused" if op == "pause" else "cancelled"
                    if state == "running":
                        j["stop"] = stop
                    else:
                        j.update(state=stop)
                else:
                    raise ValueError("Статус задачи изменился")

    def inbox_ready(self):
        with self.lock:
            jobs = [
                (j, j["wait"])
                for j in self.jobs
                if j["state"] == "waiting" and j.get("wait", {}).get("stage") == "inbox"
            ]
        for j, w in jobs:
            try:
                if w.get("groups"):
                    # Recheck only outstanding parts. The worker reopens all inputs
                    # for a recording before it writes anything to Downloads.
                    pending = [[d for d in group if not desktop.local_part(d)] for group in w["groups"]]
                    with self.lock:
                        if j["state"] != "waiting" or j.get("wait") is not w:
                            continue
                        if not all(pending):
                            self.control(j["id"], "resume")
                        elif pending != w["groups"]:
                            j["wait"] = dict(w, groups=pending,
                                             names=[d["name"] for group in pending for d in group])
                            self.persist()
                    continue
                if not all(
                    desktop.local_part(d)
                    for d in w.get("expected", []) or [dict(name=n, size=0) for n in w["names"]]
                ):
                    continue
                with self.lock:
                    if j["state"] == "waiting" and j.get("wait") is w:
                        self.control(j["id"], "resume")
            except (ValueError, OSError, subprocess.TimeoutExpired):
                continue

    def loop(self):
        next_probe = 0
        while True:
            self.wake.wait(1)
            self.wake.clear()
            with self.lock:
                if self.dirty is True:
                    try:
                        self.persist()
                    except OSError:
                        continue
            if time.monotonic() >= next_probe:
                self.inbox_ready()
                next_probe = time.monotonic() + 5
            with self.lock:
                if self.deleting or self.dirty is True or not self.lib.ready:
                    continue
                sending = any(
                    (x.get("outgoing") or x.get("submittedGroups")) and x["state"] in ("waiting", "paused", "error") for x in self.jobs
                )
                j = next(
                    (
                        x
                        for x in self.jobs
                        if x["state"] == "queued"
                        and not (
                            sending
                            and x["action"] == "archive"
                            and x["transport"] == "desktop"
                            and not x.get("outgoing") and not x.get("submittedGroups")
                        )
                    ),
                    None,
                )
                if not j:
                    continue
                j.update(state="running", speed=0)
                self.active = j["id"]
                try:
                    self.persist()
                except OSError:
                    # No external side effect is allowed until "running" is durable.
                    j.update(state="queued")
                    self.active = None
                    continue
            inhibitor = None
            status = "done"
            error = ""
            try:
                if Path("/usr/bin/caffeinate").exists():
                    inhibitor = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
                asyncio.run(self.run(j))
            except desktop.Waiting as waiting:
                status = j.get("stop") or "waiting"
                j.update(wait=waiting.data)
            except Stop:
                status = j.get("stop") or "paused"
            except Exception as e:
                status = "error"
                error = fail(e)
                if j["action"] == "sync":
                    self.tg.error = error
            finally:
                if inhibitor:
                    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                        inhibitor.terminate()
                        inhibitor.wait(timeout=5)
                try:
                    self.lib.scan()
                except Exception as e:
                    self.lib.warning = fail(e)
                with self.lock:
                    self.active = None
                    if status in ("done", "cancelled"):
                        self.readings.pop(j["id"], None)
                        self.rates.pop(j["id"], None)
                        j.pop("rate",None)
                    j.update(state=status, error=error, speed=0)
                    j.pop("stop", None)
                    try:
                        self.persist()
                    except OSError:
                        if status in ("done", "cancelled"):
                            self.pending_cleanup.append(j)
                        continue
                    if status in ("done", "cancelled"):
                        self.cleanup(j)
                    self.wake.set()

    async def run(self, j):
        last = [0, 0, ""]

        def pulse(stage, at, amount):
            if j.get("stop"):
                raise Stop()
            now = time.monotonic()
            if stage != last[2] or at < last[1]:
                last[:] = now, at, stage
                j["speed"] = 0
            if now - last[0] > 0.45:
                j["speed"] = int((at - last[1]) / (now - last[0]))
                last[:] = now, at, stage
            j.update(stage=stage, at=at, amount=amount)

        action = j["action"]
        if action in ("archive", "onmac", "dayrestore"):
            desktop.assist(self, j, pulse)
            return await pipeline.run(self, j, pulse)
        async with contextlib.AsyncExitStack() as stack:
            client = None
            if action not in ("copy", "collect", "archive", "onmac", "dayrestore"):
                need(self.tg.gate.acquire(False), "Подожди завершения входа в Telegram")
                stack.callback(self.tg.gate.release)
                pulse("Соединение с Telegram", 0, 0)
                client = await stack.enter_async_context(self.tg.connected())
                if action in ("sync", "upload"):
                    await self.tg.sync(client, pulse)
            for i, entry in enumerate(j["entries"]):
                if i in j["done"]:
                    continue
                ident, n, loc, version = entry
                j.update(name=n, index=i + 1)
                pulse("Подготовка", 0, 0)
                with self.lib.lock:
                    r = self.lib.rows.get(ident, {})
                    fs = r.get("files", {}).get(n, {})
                    f = fs.get(loc)
                    need(
                        f and fingerprint(f, loc) == version and not r.get("conflict"),
                        "Источник отключён или изменился. Обнови медиатеку.",
                    )
                    tmp = self.temp / (j["id"] + "-" + str(i) + ".part")
                    if action != "upload":
                        target = self.lib.target(r) / n
                if action in ("copy", "collect"):
                    import_copy(self.lib, ident, loc, f, target, tmp, pulse)
                elif action == "upload":
                    sha = upload_digest(self.lib, fs, loc, pulse)
                    if f["size"] > self.tg.limit:
                        space(self.temp, self.tg.limit)
                    parts = await self.tg.upload(client, n, f, r["day"], sha, pulse)
                    self.lib.index_delivery(ident, parts)
                elif action == "download":
                    proof = await download(self.tg, client, n, f, target, tmp, pulse)
                    self.lib.installed(ident, "mac", target, proof)
                j["done"].append(i)
                with self.lock:
                    self.persist()

    def deletion(self, ids, locations, desktop_receipt=False):
        if desktop_receipt:
            need(locations == ["tg"], "Выбери одно хранилище")
        receipts = []
        for ident in dict.fromkeys(ids):
            row = self.lib.rows.get(ident)
            need(row and not row.get("conflict"), "Список изменился или есть конфликт имён")
            files = row["files"]
            need(files and all(receipt_checked(fs) for fs in files.values()),
                 "Удаление недоступно. Сначала заверши сверку всех выбранных файлов с «Избранным».")
            need(all(self.lib.bound(fs) for fs in files.values()),
                 "Файл изменился или нет сохранённой сверки. Удаление заблокировано.")
            receipts.extend((ident, n, fs["tg"]) for n, fs in sorted(files.items()))
        need(receipts, "В выбранных местах нет этих файлов")
        if "staged" in locations:
            from live_progress import staged_removal
            need(list(locations) == ["staged"], "Выбери одно хранилище")
            return (*staged_removal(self,ids), key(receipts))
        busy = {e[0] for j in self.jobs if j["state"] not in ("done","cancelled")
                for i,e in enumerate(j.get("entries",[])) if i not in j.get("done",[])}
        need(not busy.intersection(ids),"Некоторые файлы уже в очереди")
        rows = self.lib.rows
        targets = []
        last = []
        detail = []
        witnesses = []
        for ident in dict.fromkeys(ids):
            row = rows.get(ident)
            need(row and not row.get("conflict"), "Список изменился или есть конфликт имён")
            for n, fs in sorted(row["files"].items()):
                selected = [(l, f) for l, f in sorted(fs.items()) if l in locations]
                if not selected:
                    continue
                for l, f in selected:
                    if l == "tg":
                        if desktop_receipt:
                            need(not f.get("live") and all(p.get("desktopAuditedAt") or p.get("desktopVerified")
                                 for p in f["parts"]), "Сначала подключи и обнови Telegram")
                        else:
                            need(self.tg.status == "ready" and f["live"], "Сначала подключи и обнови Telegram")
                    else:
                        need(l in ["mac", "work", "export"] or l in self.lib.drives, "Носитель отключён")
                        check(f)
                    targets.append([l, f])
                    detail.append(
                        dict(
                            name=n,
                            loc=l,
                            kept=[other for other,copy in fs.items() if other not in locations and
                                  not copy.get("offline") and copy.get("complete",True) and
                                  (other != "tg" or copy.get("live") or all(
                                     p.get("desktopConfirmed") or p.get("desktopVerified")
                                     for p in copy.get("parts",[])))],
                            path=f.get("path"),
                            size=f["size"],
                            count=len(f.get("parts", [])) or 1,
                            attachments=[d["name"] for d in f.get("parts",[])],
                        )
                    )
                # A cached attachment or disconnected card never protects the final copy.
                survivors = [
                    f
                    for l, f in sorted(fs.items())
                    if l not in locations and f.get("path") and not f.get("offline")
                ]
                if (
                    not survivors
                    and "tg" not in locations
                    and fs.get("tg", {}).get("verified")
                    and self.tg.status == "ready"
                ):
                    survivors.append(fs["tg"])
                if survivors and all(
                    (f.get("path") or f.get("verified") or desktop_receipt) and f["size"] == survivors[0]["size"]
                    for l, f in selected
                ):
                    if "path" in survivors[0]:
                        check(survivors[0])
                    witnesses.extend((f, survivors[0]) for l, f in selected)
                else:
                    last.append(n)
        need(targets, "В выбранных местах нет этих файлов")
        return targets, last, detail, witnesses, key(receipts)

    def plan(self, ids, locations, resume=None, desktop_receipt=False):
        with self.lock, self.lib.lock:
            need(not self.dirty and not self.deleting and not self.active, "Дождись остановки передачи")
            targets, last, detail, witnesses, receipt = self.deletion(ids, locations, desktop_receipt)
            now = time.monotonic()
            self.tokens = {k: v for k, v in self.tokens.items() if v["expires"] > now}
            token = secrets.token_urlsafe()
            days = {self.lib.rows[i]["day"] for i in ids}
            self.tokens[token] = dict(
                expires=now + 300, ids=list(ids), locations=list(locations),
                identity=key([targets, last, witnesses, receipt]), last=bool(last),
                total=len(detail), size=sum(d["size"] for d in detail), desktop_receipt=desktop_receipt,
                day=next(iter(days)) if len(days) == 1 else None, resume=resume,
            )
            return dict(token=token, last=last, detail=detail, desktopReceipt=desktop_receipt)

    def delete(self, token, answer, background=False):
        """Accept confirmation once. No destructive operation is replayed on launch."""
        with self.lock:
            need(not self.dirty and not self.deleting and not self.active, "Идёт передача. Дождись завершения.")
            ticket = self.tokens.pop(token, None)
            need(ticket and time.monotonic() < ticket["expires"], "Подтверди удаление заново")
            challenge = "УДАЛИТЬ" if ticket["last"] else "ok"
            if ticket["desktop_receipt"]:
                challenge = "desktop-removed:" + challenge
            need(answer == challenge, "Нужно дополнительное подтверждение")
            self.deleting = True
            self.removal = dict(id=uuid.uuid4().hex, state="running", removed=0, error="",
                                desktopReceipt=ticket["desktop_receipt"],
                                **{k: ticket[k] for k in ("total", "size", "day", "locations")})
            if background:
                worker = threading.Thread(target=self._execute_removal, args=(ticket, True),
                                          name="DJI removal", daemon=False)
                try:
                    worker.start()
                except Exception:
                    self.deleting = False
                    self.removal = None
                    raise
                return dict(started=True, id=self.removal["id"], removal=dict(self.removal))
        self._execute_removal(ticket, False)

    def dismiss_removal(self, ident):
        with self.lock:
            need(self.removal and not self.deleting and self.removal["id"] == ident, "Статус задачи изменился")
            self.removal = None

    def _advance_removal(self, count=1):
        with self.lock:
            self.removal["removed"] += count

    def _execute_removal(self, ticket, background):
        error = ""
        try:
            try:
                # Refresh metadata only. Contents were checked during the transfer.
                self.lib.scan()
                with self.lib.lock:
                    targets, last, _, witnesses, receipt = self.deletion(ticket["ids"], ticket["locations"], ticket["desktop_receipt"])
                    need(key([targets, last, witnesses, receipt]) == ticket["identity"],
                         "Копии изменились. Подтверди заново.")
                if ticket["desktop_receipt"]:
                    # The owner has already removed these documents in Desktop.
                    # Only update the private inventory. Never drive destructive menu items.
                    with self.lib.lock:
                        gone = {key(p) for _, f in targets for p in f["parts"]}
                        old = self.lib.data["remote"]
                        kept = [doc for doc in old if key(doc) not in gone]
                        need(len(old)-len(kept)==len(gone), "Копии изменились. Подтверди заново.")
                        self.lib.data["remote"] = kept
                        try:
                            self.lib.commit()
                        except Exception:
                            self.lib.data["remote"] = old
                            raise
                    self._advance_removal(len(targets))
                elif ticket["locations"] == ["staged"]:
                    remove_staging(targets, self._advance_removal)
                else:
                    self._remove_files(targets, witnesses)
            finally:
                self.lib.scan()
            if ticket["resume"]:
                with self.lock:
                    job = next((j for j in self.jobs if j["id"] == ticket["resume"]), None)
                    if (job and job["state"] == "waiting" and job.get("wait", {}).get("stage") == "space"
                            and job["wait"].get("cleanup") == ticket["ids"]):
                        self.control(job["id"], "resume")
        except Exception as exc:
            error = fail(exc) or "Удаление остановлено"
            if not background:
                raise
        finally:
            with self.lock:
                self.removal.update(state="error" if error else "done", error=error)
                self.deleting = False
                self.wake.set()

    def _remove_files(self, targets, witnesses):
        docs = [p for l, f in targets if l == "tg" for p in f["parts"]]
        keep = [p for a, b in witnesses if not b.get("path") for p in b["parts"]]
        if docs or keep:
            pending = [{d["id"] for d in f["parts"]} for loc, f in targets if loc == "tg"]

            def removed_batch(ids):
                for group in pending:
                    if group:
                        group.difference_update(ids)
                        if not group:
                            self._advance_removal()

            async def remove():
                async with self.tg.connected() as cl:
                    if keep:
                        await self.tg.fetch(cl, keep)
                    for _, survivor in witnesses:
                        if survivor.get("path"):
                            check(survivor)
                    if docs:
                        await self.tg.remove(cl, docs, removed_batch)

            with self.tg.gate:
                asyncio.run(remove())
        for _, survivor in witnesses:
            if survivor.get("path"):
                check(survivor)
        for loc, f in targets:
            if loc == "tg":
                continue
            p = check(f)
            fd = os.open(p.parent, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
            try:
                st = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
                need([st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns] == f["sig"],
                     "Носитель изменился")
                os.unlink(p.name, dir_fd=fd)
                self._advance_removal()
            finally:
                os.close(fd)
