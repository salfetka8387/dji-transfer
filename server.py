"""Loopback-only UI and durable job service."""

import asyncio
from pathlib import Path
import manage
import pipeline
import live_progress
import desktop
import fcntl
import json
import os
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from storage import BASE, Library, check, mounts, need
from transfers import Engine, fail

PORT = 17846
ORIGIN = f"http://127.0.0.1:{PORT}"
TOKEN = secrets.token_urlsafe(32)
WEB = Path(__file__).resolve().parent / "web"


def monitor(lib, engine):
    last = None
    scanned = 0
    while True:
        try:
            current = mounts()
            if current != last or time.monotonic() - scanned > 45:
                lib.scan()
                scanned = time.monotonic()
                last = current
        except Exception as e:
            lib.warning = fail(e)
        time.sleep(4)


class Handler(BaseHTTPRequestHandler):
    # Do not retain a handler forever when a tab disconnects mid-request.
    timeout = 20

    def log_message(self, *args):
        pass

    def reply(self, data, typ="application/json", code=200):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", typ + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # A closed tab must not affect an accepted operation.
            pass

    def access(self):
        return self.headers.get("Host") == self.server.origin[7:] and self.headers.get("X-DJI") == TOKEN

    def do_GET(self):
        if self.headers.get("Host") != self.server.origin[7:]:
            return self.reply({}, code=403)
        if self.path == "/health":
            return self.reply({"app": "DJI Library 2"})
        if self.path in ["/", "/index.html", "/app.js", "/style.css", "/icon.svg"]:
            p = WEB / ("index.html" if self.path == "/" else self.path[1:])
            return self.reply(
                p.read_bytes().replace(b"__TOKEN__", TOKEN.encode()),
                {
                    ".html": "text/html",
                    ".js": "text/javascript",
                    ".css": "text/css",
                    ".svg": "image/svg+xml",
                }[p.suffix],
            )
        if not self.access():
            return self.reply({}, code=403)
        e = self.server.engine
        if self.path == "/state":
            # Keep the same lock order as planning and controls. Never hold
            # these locks across socket writes or update status I/O.
            with e.lock, e.lib.lock:
                state = dict(**e.lib.view(), **e.view())
            state.update(release=manage.version(), update=manage.status())
            if e.lib.base == BASE:
                live_progress.monitor.attach(state["jobs"])
            return self.reply(state)
        return self.reply({}, code=404)

    def do_POST(self):
        if (
            not self.access()
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get_content_type() != "application/json"
        ):
            return self.reply({}, code=403)
        try:
            size = int(self.headers["Content-Length"])
            need(0 < size < 2**20, "Слишком большой запрос")
            raw = self.rfile.read(size)
            need(len(raw) == size, "Не удалось выполнить действие")
            body = json.loads(raw)
            need(isinstance(body, dict), "Не удалось выполнить действие")
            if self.path == "/versions":
                result = self.dispatch(body)
            else:
                with self.server.mutations:
                    need(not self.server.stopping, "Приложение обновляется")
                    result = self.dispatch(body)
        except Exception as exc:
            return self.reply(dict(error=fail(exc)), code=400)
        return self.reply(result or {"ok": True})

    def dispatch(self, d):
        e = self.server.engine
        lib = e.lib
        path = self.path
        ids = d.get("ids", [])
        if path == "/inventory":
            return desktop.inventory(lib)
        if path == "/import-inventory":
            return desktop.import_inventory(e, d.get("files"))
        if path == "/versions":
            return manage.available()
        if path == "/switch":
            with e.lock:
                manage.require_idle(e)
                return manage.request(d.get("op"), d.get("version"))
        if path == "/maintenance":
            with e.lock:
                manage.require_idle(e)
                need(manage.managed() and d.get("version") == manage.version(),
                     "Перезапусти DJI Transfer из списка приложений")
                self.server.stopping = True
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            return {"stopping": True}
        if getattr(self.server, "stopping", False):
            raise ValueError("Приложение обновляется")
        if path == "/scan":
            lib.scan()
        elif path == "/trip":
            lib.change_trip(d["days"], d["title"])
        elif path == "/add":
            if d.get("assist") is True:
                return dict(id=e.add(d["action"], ids, d.get("source"), assist=True))
            return dict(id=e.add(d["action"], ids, d.get("source")))
        elif path == "/control":
            e.control(d.get("id"), d["op"], d.get("packet"))
        elif path == "/spaceplan":
            return pipeline.confirm_cleanup(e, d["id"])
        elif path == "/desktop":
            subprocess.run(["/usr/bin/open", "-b", "com.tdesktop.Telegram"], check=True)
        elif path == "/inbox":
            desktop.FALLBACK.mkdir(exist_ok=True, parents=True, mode=0o700)
            subprocess.run(["/usr/bin/open", str(desktop.FALLBACK)], check=True)
        elif path == "/outbox":
            job = next((j for j in e.jobs if j["id"] == d["id"] and j.get("outgoing")), None)
            need(job, "Нет подготовленных файлов")
            subprocess.run(["/usr/bin/open", str(pipeline.desk_folder(e, job))], check=True)
        elif path == "/desktop-removal":
            return e.plan(ids, ["tg"], desktop_receipt=True)
        elif path == "/plan":
            return e.plan(ids, d["locations"])
        elif path == "/delete":
            return e.delete(d["token"], d.get("answer"), background=True)
        elif path == "/dismiss-removal":
            e.dismiss_removal(d["id"])
        elif path == "/login":
            need(e.tg.gate.acquire(False), "Дождись завершения операции Telegram")
            try:
                asyncio.run(e.tg.login(d))
            finally:
                e.tg.gate.release()
            if e.tg.status == "ready":
                e.add("sync", [])
            return dict(step=e.tg.status)
        elif path == "/open":
            with lib.lock:
                if ids:
                    row = lib.rows[ids[0]]
                    loc = d["loc"]
                    f = next(f[loc] for f in row["files"].values() if loc in f and f[loc].get("path"))
                    subprocess.run(["/usr/bin/open", "-R", str(check(f))], check=True)
                else:
                    subprocess.run(["/usr/bin/open", str(lib.root)], check=True)
        else:
            raise ValueError("Неизвестная команда")


def make_server(engine, port=PORT):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.origin = f"http://127.0.0.1:{server.server_port}"
    server.engine = engine
    server.mutations = threading.Lock()
    server.stopping = False
    return server


def serve():
    os.umask(0o077)
    BASE.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (BASE / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lib = Library()
        engine = Engine(lib)
        server = make_server(engine)
        threading.Thread(target=monitor, args=(lib, engine), daemon=True).start()
        engine.start()
        live_progress.start()
        server.serve_forever()
