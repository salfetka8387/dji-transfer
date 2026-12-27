"""Single persistent worker. Destructive requests are never replayed."""

import asyncio
import contextlib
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
    need(digest(part, pulse) == expected, "Копия не совпадает с оригиналом")
    if target.exists():
        need(digest(target, pulse) == expected, "Файл с таким именем уже существует и отличается")
    else:
        os.link(part, target, follow_symlinks=False)
        fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    part.unlink()


def copy_file(f, target, tmp, pulse):
    path = check(f)
    need(f["size"] > 0, "Пустой исходный файл")
    if target.exists():
        need(digest(path, pulse) == digest(target, pulse), "В медиатеке есть другой файл с таким именем")
        return
    previous = sig(tmp)[2] if tmp.exists() else 0
    space(target.parent, f["size"] - previous)
    h = hashlib.sha256()
    with path.open("rb") as src, tmp.open("a+b") as dst:
        dst.seek(0)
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
        for b in iter(lambda: src.read(CHUNK), b""):
            dst.write(b)
            h.update(b)
            pulse("Копирование", src.tell(), f["size"])
        dst.flush()
        os.fsync(dst.fileno())
        need(dst.tell() == f["size"], "Файл скопирован не полностью")
    check(f)
    os.utime(tmp, ns=(f["sig"][3], f["sig"][3]))
    install(tmp, target, h.hexdigest(), pulse)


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


async def download(cloud, client, n, f, target, tmp, pulse):
    need(f["live"] and f["complete"], "Не все части доступны. Обнови Telegram.")
    docs = f["parts"]
    msgs = await cloud.fetch(client, docs)
    zipped = bool(PART.fullmatch(docs[0]["name"]))
    length = sum(d["size"] for d in docs)
    prev = sig(tmp)[2] if tmp.exists() else 0
    space(target.parent, length - prev + (f["size"] if zipped else 0))
    start = 0
    with tmp.open("a+b") as out:
        for d, m in zip(docs, msgs):
            h = hashlib.sha256()
            count = max(0, min(d["size"], prev - start))
            if count < d["size"]:
                count = count // 524288 * 524288
            out.seek(start)
            while out.tell() < start + count:
                b = out.read(min(CHUNK, start + count - out.tell()))
                need(b, "Обрыв временной копии")
                h.update(b)
                pulse("Проверка сохранённой части", out.tell(), length)
            if count < d["size"]:
                out.truncate(start + count)
                out.seek(0, 2)
                async for b in client.iter_download(m, offset=count, request_size=524288):
                    h.update(b)
                    out.write(b)
                    count += len(b)
                    pulse("Загрузка из Telegram", start + count, length)
            need(count == d["size"], "Не удалось скачать вложение полностью")
            if d.get("partsha") and d["partsha"] != h.hexdigest():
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
            install(out, target, sha, pulse)
            tmp.unlink()
        except zipfile.BadZipFile:
            tmp.unlink(missing_ok=True)
            raise ValueError("Архив повреждён или не хватает последней части. Оригиналы сохранены.")
        finally:
            out.unlink(missing_ok=True)
    else:
        install(tmp, target, f.get("sha") or h.hexdigest(), pulse)



def remove_staging(targets):
    """Check the whole selection before removing a single link."""
    paths = []
    for location, group in targets:
        need(location == "staged", "Проверь папку временных файлов")
        survivor = group["survivor"]
        if survivor:
            need(digest(check(survivor), lambda *_: None) == group["sha"], "Другая копия отличается. Удаление остановлено.")
        for member in group["members"]:
            aliases = member["aliases"]
            first = check(aliases[0])
            need(digest(first, lambda *_: None) == member["sha"], "Временная часть изменилась")
            for f in aliases:
                need(check(f).samefile(first), "Временная часть изменилась")
                paths.append(f)
    need(len(paths) == len({f["path"] for f in paths}), "Проверь папку временных файлов")
    for _,group in targets:
        if group["survivor"]:
            check(group["survivor"])
    for f in paths:
        check(f)
    touched = set()
    for f in paths:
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
        self.tokens = {}
        self.deleting = False
        self.active = None
        self.temp = folder(lib.base, "scratch")
        for j in self.jobs:
            if j["state"] == "running":
                j.update(state=j.pop("stop", None) or "queued", stage="Возобновление")
                if j["state"] == "cancelled":
                    self.cleanup(j)
        for p in lib.base.glob(".upload-*"):
            if p.is_file() and not p.is_symlink():
                p.unlink()

    def persist(self):
        with self.lock:
            save(self.file, self.jobs)

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start()

    def view(self):
        with self.lock:
            return dict(
                jobs=[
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
                            "verifiedParts",
                            "prepared",
                        )
                    } | ({"restored": len(j["done"])} if j.get("downloadDay") else {}))
                    for j in reversed(self.jobs)
                ],
                telegram=self.tg.status,
                tgError=self.tg.error,
                deleting=self.deleting,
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

    def add(self, action, ids, source=None):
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
                if j["state"] in ("queued", "running", "paused", "waiting")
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
            if action == "dayrestore":
                with self.lib.lock:
                    days = {self.lib.rows[e[0]]["day"] for e in entries}
                    need(len(days) == 1, "Выбери один день")
                    j["downloadDay"] = next(iter(days))
                    if not all(self.lib.rows[i]["files"][n][loc].get("live") for i,n,loc,_ in entries):
                        j["transport"] = "desktop"
            self.jobs.append(j)
            self.persist()
            self.wake.set()
            return j["id"]

    def cleanup(self, j):
        for p in self.temp.glob(j["id"] + "-*"):
            if p.is_file():
                p.unlink()
            elif p.name == j["id"] + "-send" and not p.is_symlink():
                # The user can open this directory in Finder. Never discard unrelated files.
                for name, stamp in j.get("prepared", {}).items():
                    with contextlib.suppress(OSError, ValueError):
                        if Path(name).name == name and sig(p / name)[:4] == stamp:
                            (p / name).unlink()
                with contextlib.suppress(OSError):
                    p.rmdir()

    def control(self, ident, op, packet=None):
        with self.lock:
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
                if op in ("resume", "resend", "ack") and j.get("wait", {}).get("stage") == "ordered":
                    raise ValueError("Отправка уже идёт по порядку в Telegram Desktop.")
                if op in ("resume", "resend", "ack") and state in ("error", "paused", "waiting"):
                    if op == "ack":
                        need(
                            state == "waiting"
                            and j.get("wait", {}).get("stage") == "send"
                            and packet
                            and j.get("outgoing", {}).get("packet") == packet,
                            "Проверь отправляемые файлы заново.",
                        )
                        pipeline.ensure_idle(self,j)
                        j["outgoing"]["ack"] = True
                    if op == "resend":
                        need(j.get("outgoing"), "Нет подготовленных файлов")
                        need(not j["outgoing"].get("submitted"),"Файлы уже в очереди Telegram.")
                        j["outgoing"]["retry"] = True
                    j.pop("wait", None)
                    j.update(state="queued", stop=None, error="", stage="В очереди")
                elif op in ("pause", "cancel") and state not in ("done", "cancelled"):
                    stop = "paused" if op == "pause" else "cancelled"
                    if state == "running":
                        j["stop"] = stop
                    else:
                        j.update(state=stop)
                        if op == "cancel" and not j.get("outgoing",{}).get("submitted"):
                            self.cleanup(j)
                else:
                    raise ValueError("Статус задачи изменился")
            self.persist()
            self.wake.set()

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
            if time.monotonic() >= next_probe:
                self.inbox_ready()
                next_probe = time.monotonic() + 5
            with self.lock:
                if self.deleting or not self.lib.ready:
                    continue
                sending = any(
                    x.get("outgoing") and x["state"] in ("waiting", "paused", "error") for x in self.jobs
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
                            and not x.get("outgoing")
                        )
                    ),
                    None,
                )
                if not j:
                    continue
                j.update(state="running", speed=0)
                self.active = j["id"]
                self.persist()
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
                    inhibitor.terminate()
                    inhibitor.wait()
                try:
                    self.lib.scan()
                except Exception as e:
                    self.lib.warning = fail(e)
                with self.lock:
                    self.active = None
                    j.update(state=status, error=error, speed=0)
                    j.pop("stop", None)
                    if status in ("done", "cancelled"):
                        self.cleanup(j)
                    self.persist()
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
                    copy_file(f, target, tmp, pulse)
                elif action == "upload":
                    path = check(f)
                    sha = digest(path, pulse, "Подготовка к отправке")
                    if f["size"] > self.tg.limit:
                        space(self.temp, self.tg.limit)
                    await self.tg.upload(client, n, f, r["day"], sha, pulse)
                elif action == "download":
                    await download(self.tg, client, n, f, target, tmp, pulse)
                j["done"].append(i)
                with self.lock:
                    self.persist()
                self.lib.scan()

    def deletion(self, ids, locations):
        receipts = []
        expected = []
        for ident in dict.fromkeys(ids):
            row = self.lib.rows.get(ident)
            need(row and not row.get("conflict"), "Список изменился или есть конфликт имён")
            files = row["files"]
            need(files and all(receipt_checked(fs) for fs in files.values()),
                 "Удаление недоступно. Сначала заверши сверку всех выбранных файлов с «Избранным».")
            receipts.extend((ident, n, fs["tg"]) for n, fs in sorted(files.items()))
        need(receipts, "В выбранных местах нет этих файлов")
        if "staged" in locations:
            from live_progress import staged_removal
            need(list(locations) == ["staged"], "Выбери одно хранилище")
            return (*staged_removal(self,ids), key(receipts), expected)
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
            for n, fs in row["files"].items():
                selected = [(l, f) for l, f in sorted(fs.items()) if l in locations]
                if not selected:
                    continue
                for l, f in selected:
                    if l == "tg":
                        need(self.tg.status == "ready" and f["live"], "Сначала подключи и обнови Telegram")
                    else:
                        need(l in ["mac", "work", "export"] or l in self.lib.drives, "Носитель отключён")
                        check(f)
                        if fs["tg"].get("sha"):
                            need(f["size"] == fs["tg"]["size"], "Другая копия отличается. Удаление остановлено.")
                            expected.append((f, fs["tg"]["sha"]))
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
                        )
                    )
                # A cached attachment or disconnected card never protects the final copy.
                survivors = [
                    f
                    for l, f in fs.items()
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
                    (f.get("path") or f.get("verified")) and f["size"] == survivors[0]["size"]
                    for l, f in selected
                ):
                    if "path" in survivors[0]:
                        check(survivors[0])
                    witnesses.extend((f, survivors[0]) for l, f in selected)
                else:
                    last.append(n)
        need(targets, "В выбранных местах нет этих файлов")
        return targets, last, detail, witnesses, key(receipts), expected

    def plan(self, ids, locations):
        with self.lock, self.lib.lock:
            need(not self.deleting and not self.active, "Дождись остановки передачи")
            targets, last, detail, witnesses, receipt, _ = self.deletion(ids, locations)
            now = time.monotonic()
            self.tokens = {k: v for k, v in self.tokens.items() if v[0] > now}
            token = secrets.token_urlsafe()
            self.tokens[token] = (now + 300, list(ids), list(locations), key([targets, last, witnesses, receipt]))
            return dict(token=token, last=last, detail=detail)

    def delete(self, token, answer):
        with self.lock:
            need(not self.deleting and not self.active, "Идёт передача. Дождись завершения.")
            ticket = self.tokens.pop(token, None)
            need(ticket and time.monotonic() < ticket[0], "Подтверди удаление заново")
            self.deleting = True
        try:
            self.lib.scan()
            with self.lib.lock:
                targets, last, detail, witnesses, receipt, expected = self.deletion(ticket[1], ticket[2])
                need(key([targets, last, witnesses, receipt]) == ticket[3], "Копии изменились. Подтверди заново.")
            need(answer == ("УДАЛИТЬ" if last else "ok"), "Нужно дополнительное подтверждение")

            if ticket[2] == ["staged"]:
                remove_staging(targets)
                return

            hashes = {}

            def proof(f):
                if not f.get("path"):
                    return f["sha"]
                path = check(f)
                if path not in hashes:
                    hashes[path] = digest(path, lambda *x: None)
                return hashes[path]

            for f, sha in expected:
                need(proof(f) == sha, "Другая копия отличается. Удаление остановлено.")
            for a, b in witnesses:
                need(proof(a) == proof(b), "Другая копия отличается. Удаление остановлено.")
            docs = [p for l, f in targets if l == "tg" for p in f["parts"]]
            keep = [p for a, b in witnesses if not b.get("path") for p in b["parts"]]
            if docs or keep:

                async def remove():
                    async with self.tg.connected() as cl:
                        if keep:
                            await self.tg.fetch(cl, keep)
                        for a, b in witnesses:
                            if b.get("path"):
                                check(b)
                        if docs:
                            await self.tg.remove(cl, docs)

                with self.tg.gate:
                    asyncio.run(remove())
            for a, b in witnesses:
                if b.get("path"):
                    check(b)
            for l, f in targets:
                if l == "tg":
                    continue
                p = check(f)
                fd = os.open(p.parent, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
                try:
                    st = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
                    need(
                        [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns] == f["sig"],
                        "Носитель изменился",
                    )
                    os.unlink(p.name, dir_fd=fd)
                finally:
                    os.close(fd)
        finally:
            try:
                self.lib.scan()
            finally:
                self.deleting = False
