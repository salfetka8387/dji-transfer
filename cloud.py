"""Saved Messages only. A single connection is owned by one event loop at a time."""

import asyncio
import contextlib
import datetime as dt
import hashlib
import re
import tempfile
import threading
import time
from pathlib import Path

from telethon import TelegramClient, errors, types
from telethon.sessions import StringSession

from storage import CHUNK, check, filedate, key, load, need, save, valid

MARK = re.compile(
    r"DJI transfer v([12]) ([0-9a-f]{64}) (\d+) (\d+)/(\d+|more|end) ([0-9a-f]{64})(?: (\d{4}-\d{2}-\d{2}))?"
)


def volume_bytes(size, target=3_800_000_000):
    """Avoid a tiny extra part where all volumes fit within 100 MB of the target."""
    if target != 3_800_000_000:
        return target
    if size <= 3_900_000_000:
        return max(size, target)
    # If possible, spread the last volume over the set. A 7.4 GB clip
    # should not become one 3.8 GB piece and one 3.6 GB remainder.
    maximum = 3_900_000_000
    parts = (size + 4096 + maximum - 1) // maximum
    if parts * 3_700_000_000 <= size <= parts * maximum - 4096:
        return min(maximum, (size + 4096 + parts - 1) // parts)
    return target


def document(m, uid):
    if not m or not m.document or not m.file or not valid(m.file.name):
        return
    if getattr(m.peer_id, "user_id", None) != uid:
        return
    name = m.file.name
    mark = MARK.fullmatch(m.raw_text or "")
    if not mark and not name.upper().startswith(("CAM_", "DJI_")):
        return
    day = m.date.astimezone().date().isoformat()
    obj = dict(name=name, id=m.id, doc=str(m.document.id), size=m.file.size, day=filedate(name, day))
    if mark:
        if mark[7]:
            try:
                obj["day"] = dt.date.fromisoformat(mark[7]).isoformat()
            except ValueError:
                return None
        obj.update(
            sha=mark[2],
            original=int(mark[3]),
            index=int(mark[4]),
            last=mark[5] in ("end", mark[4]),
            partsha=mark[6],
        )
    return obj


def fail(e):
    if isinstance(e, errors.FloodWaitError):
        return f"Telegram просит подождать {e.seconds} с."
    if isinstance(e, (errors.PhoneCodeInvalidError, errors.PhoneCodeExpiredError)):
        return "Код неверен или истёк. Проверь код или запроси новый."
    if isinstance(e, errors.PasswordHashInvalidError):
        return "Неверный пароль двухэтапной проверки."
    if isinstance(e, errors.ApiIdInvalidError):
        return "Проверь API ID и API Hash."
    if isinstance(e, errors.PhoneNumberInvalidError):
        return "Проверь номер телефона с кодом страны."
    if isinstance(e, errors.RPCError):
        return "Ответ Telegram · " + type(e).__name__
    if isinstance(e, (TimeoutError, asyncio.TimeoutError, ConnectionError)):
        return "Нет соединения. Проверь интернет и повтори."
    if isinstance(e, (ValueError, RuntimeError, OSError)):
        return str(e)[:350]
    return type(e).__name__


class Cloud:
    def __init__(self, lib):
        self.lib = lib
        self.path = lib.base / "account.json"
        self.config = load(self.path, {})
        self.pending = None
        self.gate = threading.Lock()
        self.uid = self.config.get("user_id")
        self.status = "ready" if self.uid else "start"
        self.error = ""

    def client(self, c):
        sess = StringSession(c["session"]) if "session" in c else str(self.lib.base / "telegram")
        return TelegramClient(
            sess,
            c["api_id"],
            c["api_hash"],
            device_model="DJI Transfer for Mac",
            request_retries=3,
            connection_retries=3,
            receive_updates=False,
            flood_sleep_threshold=10,
        )

    async def login(self, form):
        step = form.get("step")
        if step == "reset":
            self.pending = None
            self.status = "start"
            return
        if step == "start":
            phone = re.sub(r"[() -]", "", form.get("phone", ""))
            api = form.get("api", "").strip()
            secret = form.get("hash", "").strip()
            need(re.fullmatch(r"\+\d{7,15}", phone), "Введи телефон с кодом страны.")
            need(
                re.fullmatch(r"[1-9]\d{0,9}", api)
                and int(api) < 2**31
                and re.fullmatch("[0-9a-fA-F]{32}", secret),
                "Проверь API ID и API Hash.",
            )
            self.pending = dict(api_id=int(api), api_hash=secret, session="", phone=phone)
        c = self.pending
        need(c and step in ["start", "code", "password"], "Начни вход заново")
        client = self.client(c)
        try:
            await client.connect()
            if step == "start":
                res = await client.send_code_request(c["phone"])
                c.update(codehash=res.phone_code_hash, session=client.session.save())
                self.status = "code"
                return
            if step == "code":
                try:
                    me = await client.sign_in(
                        c["phone"], code=form["code"].strip(), phone_code_hash=c["codehash"]
                    )
                except errors.SessionPasswordNeededError:
                    self.status = "password"
                    c["session"] = client.session.save()
                    return
            else:
                me = await client.sign_in(password=form["password"])
            need(
                me and not me.bot and (not self.uid or self.uid == me.id),
                "Требуется тот же личный аккаунт Telegram",
            )
            self.config = dict(
                api_id=c["api_id"], api_hash=c["api_hash"], user_id=me.id, session=client.session.save()
            )
            save(self.path, self.config)
            self.pending = None
            self.uid = me.id
            self.status = "ready"
            self.error = ""
        finally:
            await client.disconnect()

    @contextlib.asynccontextmanager
    async def connected(self):
        need(self.status == "ready", "Подключи Telegram в боковом меню")
        client = self.client(self.config)
        try:
            await client.connect()
            me = await client.get_me()
            if not me or me.id != self.uid:
                self.status = "start"
                raise ValueError("Нужен повторный вход в Telegram.")
            self.limit = 3800000000 if me.premium else 1900000000
            yield client
        finally:
            await client.disconnect()

    async def sync(self, client, pulse):
        docs = []
        cutoff = dt.date.fromisoformat(self.lib.data.get("since", dt.date.min.isoformat()))
        async for m in client.iter_messages("me", wait_time=0.35):
            if m.date.astimezone().date() < cutoff:
                break
            d = document(m, self.uid)
            if d:
                docs.append(d)
            pulse("Сверка «Избранного»", len(docs), 0)
        with self.lib.lock:
            self.lib.data.update(remote=docs, estimates={}, synced=int(time.time()))
            self.lib.commit()
            self.lib.scan()
        self.error = ""

    async def fetch(self, client, docs):
        need(all(d.get("id") for d in docs), "Обнови «Избранное» для доступа к файлам")
        msgs = []
        for i in range(0, len(docs), 80):
            batch = docs[i : i + 80]
            resp = await client.get_messages("me", ids=[d["id"] for d in batch])
            need(
                len(resp) == len(batch) and all(document(m, self.uid) == d for d, m in zip(batch, resp)),
                "Вложения изменились. Обнови «Избранное».",
            )
            msgs.extend(resp)
        return msgs

    async def remove(self, client, docs, progress=None):
        await self.fetch(client, docs)
        ids = [d["id"] for d in docs]
        for i in range(0, len(ids), 80):
            batch = ids[i : i + 80]
            await client.delete_messages("me", batch, revoke=True)
            remaining = await client.get_messages("me", ids=batch)
            need(len(remaining) == len(batch) and all(m is None for m in remaining),
                 "Telegram не подтвердил удаление")
            with self.lib.lock:
                self.lib.data["remote"] = [d for d in self.lib.data["remote"] if d.get("id") not in batch]
                self.lib.commit()
            if progress:
                progress(batch)

    async def send(self, client, file, n, day, sha, number, last, path, size, partsha, pulse):
        caption = f"DJI transfer v2 {sha} {size} {number}/{'end' if last else 'more'} {partsha} {day}"
        prior = [d for d in self.lib.data["remote"] if d["name"] == n and d["day"] == day]
        if prior:
            need(
                len(prior) == 1
                and prior[0].get("partsha") == partsha
                and prior[0].get("sha") == sha
                and prior[0].get("last") == last
                and prior[0].get("index") == number
                and prior[0].get("original") == size
                and prior[0]["size"] == path.stat().st_size,
                "В «Избранном» уже есть другой файл с этим именем",
            )
            msg = (await self.fetch(client, prior))[0]
            if self.lib.data.get("receipts", {}).get(str(msg.id)) == key(prior[0]):
                return
        else:
            uploaded = await client.upload_file(
                str(path),
                file_size=path.stat().st_size,
                part_size_kb=512,
                file_name=n,
                progress_callback=lambda a, b: pulse("Отправка · " + n, a, b),
            )
            check(file)
            msg = await client.send_file(
                "me",
                uploaded,
                force_document=True,
                caption=caption,
                parse_mode=None,
                attributes=[types.DocumentAttributeFilename(n)],
            )
            meta = document(msg, self.uid)
            need(
                meta
                and meta["name"] == n
                and meta.get("partsha") == partsha
                and meta["size"] == path.stat().st_size,
                "Не удалось подтвердить отправку",
            )
            with self.lib.lock:
                self.lib.data["remote"].append(meta)
                self.lib.commit()
            msg = (await self.fetch(client, [meta]))[0]
        digest = hashlib.sha256()
        count = 0
        async for b in client.iter_download(msg, request_size=524288):
            digest.update(b)
            count += len(b)
            pulse("Сверка Telegram · " + n, count, msg.file.size)
        need(
            count == msg.file.size and digest.hexdigest() == partsha,
            "Контрольная сумма вложения не совпала",
        )
        with self.lib.lock:
            self.lib.data.setdefault("receipts", {})[str(msg.id)] = key(document(msg, self.uid))
            self.lib.commit()

    async def upload(self, client, n, f, day, sha, pulse):
        path = check(f)
        size = f["size"]
        need(size > 0, "Нельзя загрузить пустой файл")
        existing = [
            d
            for d in self.lib.data["remote"]
            if d["day"] == day and (d["name"] == n or d["name"].startswith(n + ".zip."))
        ]
        if existing:
            need(
                all(d.get("sha") == sha for d in existing),
                "Файл уже есть в Telegram или имеет то же имя. Обнови каталог.",
            )
            # A full set of digest receipts can skip repacking and rereading
            # the media, but still has to match every live Saved Message.
            groups = list(self.lib.grouped_remote(existing))
            if len(groups) == 1 and groups[0][:2] == (day, n) and groups[0][2]["verified"] and (
                    groups[0][2]["size"] == size):
                await self.fetch(client, existing)
                check(f)
                return existing
        limit = volume_bytes(size, self.limit)
        if size <= limit:
            need(not any(d["name"] != n for d in existing), "Изменился размер тома Telegram")
            await self.send(client, f, n, day, sha, 1, True, path, size, sha, pulse)
        else:
            need(not any(d["name"] == n for d in existing), "Файл уже загружен без архива")
            for i, last, temporary, digest in split_zip(path, n, limit, self.lib.base, pulse):
                check(f)
                await self.send(
                    client, f, f"{n}.zip.{i:03}", day, sha, i, last, temporary, size, digest, pulse
                )
        check(f)
        parts = [
            d
            for d in self.lib.data["remote"]
            if d["day"] == day and (d["name"] == n or d["name"].startswith(n + ".zip."))
        ]
        await self.fetch(client, parts)
        return parts


def split_zip(path, name, limit, base, pulse):
    """Store ZIP64 as a continuous stream. Only one temporary volume on disk."""
    import queue
    import zipfile

    pipe = queue.Queue(3)
    stop = threading.Event()

    class Sink:
        def write(self, b):
            while not stop.is_set():
                try:
                    pipe.put(b, timeout=0.25)
                    return len(b) if isinstance(b, bytes) else 0
                except queue.Full:
                    pass
            raise InterruptedError()

        def flush(self):
            pass

    def produce():
        try:
            sink = Sink()
            with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
                with z.open(zipfile.ZipInfo(name), "w", force_zip64=True) as out, path.open("rb") as src:
                    while True:
                        b = src.read(CHUNK)
                        if not b:
                            break
                        out.write(b)
            sink.write(None)
        except BaseException as e:
            if not stop.is_set():
                Sink().write(e)

    thread = threading.Thread(target=produce, daemon=True)
    thread.start()
    try:
        buf = b""
        i = 0
        while True:
            i += 1
            digest = hashlib.sha256()
            with tempfile.NamedTemporaryFile(dir=base, prefix=".upload-dji-zip-") as f:
                total = 0
                while total < limit:
                    if not buf:
                        buf = pipe.get()
                        if isinstance(buf, BaseException):
                            raise buf
                        if buf is None:
                            break
                        if not buf:
                            continue
                    b, buf = buf[: limit - total], buf[limit - total :]
                    f.write(b)
                    total += len(b)
                    digest.update(b)
                    pulse(f"Архивация · часть {i}", total, limit)
                while buf == b"":
                    buf = pipe.get()
                if isinstance(buf, BaseException):
                    raise buf
                f.flush()
                yield i, buf is None, Path(f.name), digest.hexdigest()
                if buf is None:
                    return
    finally:
        stop.set()
        thread.join(timeout=3)
