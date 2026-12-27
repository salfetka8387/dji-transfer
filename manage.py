#!/usr/bin/env python3
"""Install and switch tested macOS releases. Only the Python standard library is needed."""
import argparse
import contextlib
import fcntl
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO = "https://github.com/salfetka8387/dji-transfer.git"
HERE = Path(__file__).resolve().parent
HOME = Path.home()
BASE = HOME / "Library" / "Application Support" / "DJI Transfer"
BUILDS = BASE / "versions"
CURRENT, PREVIOUS = BASE / "current", BASE / "previous"
APP = HOME / "Applications" / "DJI Transfer.app"
ORIGIN = "http://127.0.0.1:17846"
TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
RUNTIME = ("cloud.py desktop.py dji_transfer.py live_progress.py manage.py pipeline.py "
           "server.py start.py storage.py transfers.py saved.swift requirements.txt web/index.html "
           "web/app.js web/style.css web/icon.svg").split()
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def require(ok, note):
    if not ok:
        raise ValueError(note)


def version(directory=HERE):
    file = directory / "VERSION"
    return file.read_text().strip() if file.is_file() else "dev"


def numeric(tag):
    match = TAG.fullmatch(tag)
    require(match, "Expected a release tag like v0.1.1")
    return tuple(map(int, match.groups()))


def managed():
    return HERE.parent == BUILDS and CURRENT.resolve() == HERE and bool(TAG.fullmatch(version()))


def parse_tags(text):
    tags = {}
    for line in text.splitlines():
        sha, _, ref = line.partition("\t")
        tag = ref.removeprefix("refs/tags/")
        if TAG.fullmatch(tag) and re.fullmatch("[0-9a-f]{40}", sha):
            tags[tag] = sha
    return tags


def git(*args, cwd=None, timeout=65):
    return subprocess.check_output(["git", *args], cwd=cwd, timeout=timeout,
                                   env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))


def releases():
    refs = git("ls-remote", "--tags", "--refs", REPO, "v*.*.*", timeout=30)
    tags = parse_tags(refs.decode())
    require(tags, "No published releases yet")
    return tags


def previous():
    if PREVIOUS.is_symlink():
        dest = PREVIOUS.resolve(strict=True)
        require(dest.parent == BUILDS and dest.name == version(dest), "Invalid previous version")
        numeric(dest.name)
        return dest.name


def available():
    old = previous()
    try:
        latest = max(releases(), key=numeric)
    except (OSError, ValueError, subprocess.SubprocessError):
        return dict(installed=managed(), latest=None, previous=old)
    can_update = managed() and numeric(latest) > numeric(version())
    return dict(installed=managed(), latest=latest, newer=can_update, previous=old)


def require_idle(engine):
    require(not getattr(engine, "dirty", False) and not engine.deleting and not engine.active and not engine.tg.pending and
            not engine.tg.gate.locked() and all(j["state"] in ("done", "cancelled")
                                               for j in engine.jobs),
            "Сначала заверши задачи и вход в Telegram. Обновление сохранит медиатеку.")


def status():
    try:
        return json.loads((BASE / "update-status.json").read_text())
    except (OSError, ValueError):
        return {}


def report(state, tag):
    target = BASE / "update-status.json"
    path = BASE / ("update-" + uuid.uuid4().hex + ".tmp")
    path.write_text(json.dumps(dict(state=state, version=tag, time=int(time.time()))))
    path.replace(target)


def request(op, tag):
    require(managed() and op in ("update", "rollback"), "Установи приложение через manage.py")
    numeric(tag)
    require((op == "rollback" and tag == previous()) or
            (op == "update" and numeric(tag) > numeric(version())), "Проверь версию")
    with (BASE / "update.log").open("ab") as log:
        subprocess.Popen([sys.executable, "-B", str(HERE / "manage.py"), op, "--version", tag],
                         cwd=BASE, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=log, stderr=log, close_fds=True)
    return {"started": True}


@contextlib.contextmanager
def lock(name, timeout=0):
    with (BASE / name).open("a") as f:
        until = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                require(time.monotonic() < until, "Another install or launch is in progress")
                time.sleep(.25)
        yield


def swap(link, dest):
    require(dest.parent == BUILDS and dest.is_dir() and not dest.is_symlink(), "Invalid build")
    require(not link.exists() or link.is_symlink(), "Refusing to replace an unmanaged path")
    tmp = BASE / ("link-" + uuid.uuid4().hex)
    tmp.symlink_to(dest)
    try:
        tmp.replace(link)
    finally:
        tmp.unlink(missing_ok=True)


def activate(target):
    old = CURRENT.resolve(strict=True) if CURRENT.is_symlink() else None
    if old and old != target:
        swap(PREVIOUS, old)
    swap(CURRENT, target)
    return old


def checkout(dest, tag, sha):
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        git("init", "-q", cwd=tmp)
        git("fetch", "--quiet", "--depth=1", "--no-tags", REPO, "refs/tags/" + tag, cwd=tmp)
        actual = git("rev-parse", "FETCH_HEAD^{commit}", cwd=tmp).decode().strip()
        require(actual == sha, "Release changed during download")
        for name in RUNTIME:
            out = dest / name
            out.parent.mkdir(exist_ok=True)
            out.write_bytes(git("show", actual + ":" + name, cwd=tmp))


def python(build):
    return str(build / "venv" / "bin" / "python")


def smoke(build):
    subprocess.run([python(build), "-B", "-c",
                    "import server, start, manage, desktop, pipeline, cloud, live_progress; "
                    "assert (server.WEB / 'index.html').is_file()"],
                   cwd=build, check=True, timeout=60)


def prepare(tag=None, offline=False):
    if not tag:
        tag = max(releases(), key=numeric)
    numeric(tag)
    dest = BUILDS / tag
    marker = dest / ".installing"
    if (not offline and dest.is_dir() and not dest.is_symlink() and marker.is_file()
            and not marker.is_symlink() and marker.read_text() == tag):
        require(dest.resolve() == dest and dest not in (CURRENT.resolve(), PREVIOUS.resolve()),
                "Refusing to move an installed build")
        # A killed installer can leave an incomplete venv with absolute paths.
        # Keep the interrupted tree and rebuild at the original version path.
        dest.rename(BUILDS / (".incomplete-" + tag + "-" + uuid.uuid4().hex))
    if dest.exists():
        require(not marker.exists(), "Incomplete release folder")
        require(dest.resolve() == dest and version(dest) == tag, "Damaged release folder")
        smoke(dest)
        return dest
    require(not offline, "Previous build missing")
    sha = releases().get(tag)
    require(sha, "Unknown release tag")
    dest.mkdir(mode=0o700)
    try:
        marker.write_text(tag)
        checkout(dest, tag, sha)
        (dest / "VERSION").write_text(tag + "\n")
        (dest / "COMMIT").write_text(sha + "\n")
        subprocess.run([sys._base_executable, "-m", "venv", str(dest / "venv")], check=True)
        subprocess.run([python(dest), "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", "requirements.txt"], cwd=dest, check=True, timeout=900)
        smoke(dest)
        marker.unlink()
    except BaseException:
        shutil.rmtree(dest)
        raise
    return dest


def launcher():
    if APP.exists():
        require((APP / "Contents" / "Resources" / "dji-managed").is_file(),
                "An unrelated app already uses the target name")
        return
    APP.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=APP.parent) as tmp:
        product = Path(tmp) / APP.name
        exe = product / "Contents" / "MacOS" / "DJITransfer"
        res = product / "Contents" / "Resources"
        res.mkdir(parents=True)
        (res / "dji-managed").touch()
        exe.parent.mkdir()
        exe.write_text('#!/bin/sh\nset -eu\nDIR="$HOME/Library/Application Support/DJI Transfer/current"\n'
                       'exec "$DIR/venv/bin/python" -B "$DIR/dji_transfer.py"\n')
        exe.chmod(0o755)
        data = dict(CFBundleIdentifier="io.github.salfetka8387.dji-transfer",
                    CFBundleName="DJI Transfer", CFBundleExecutable=exe.name, LSUIElement=True,
                    CFBundlePackageType="APPL", CFBundleVersion="1")
        with (product / "Contents" / "Info.plist").open("wb") as f:
            plistlib.dump(data, f)
        product.rename(APP)


def running():
    try:
        with HTTP.open(ORIGIN + "/health", timeout=5) as response:
            return json.load(response).get("app") == "DJI Library 2"
    except (OSError, ValueError):
        return False


def stop():
    with HTTP.open(ORIGIN + "/", timeout=8) as response:
        page = response.read().decode()
    token = re.search(r'name="token" content="([^"]+)"', page)[1]
    req = urllib.request.Request(ORIGIN + "/maintenance",
        data=json.dumps({"version": version(CURRENT)}).encode(),
        headers={"Content-Type": "application/json", "X-DJI": token, "Origin": ORIGIN})
    try:
        with HTTP.open(req, timeout=20) as response:
            require(json.load(response).get("stopping"), "Service refused update")
    except urllib.error.HTTPError as exc:
        raise ValueError("Finish transfers and sign-in before updating") from exc


def boot(build):
    with (BASE / "service.log").open("ab") as log:
        child = subprocess.Popen([python(build), "-B", str(build / "dji_transfer.py"), "--serve"],
                                 cwd=BASE, start_new_session=True, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, close_fds=True)
    for _ in range(100):
        if child.poll() is not None:
            break
        if running():
            return
        time.sleep(.2)
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=15)
    raise RuntimeError("Startup failed. See service.log")


def switch(target):
    with lock("launch.lock", 15):
        restart = running()
        if restart:
            require(CURRENT.is_symlink(), "Existing unmanaged app is running. Leave it untouched and quit it first.")
        old = CURRENT.resolve(strict=True) if CURRENT.is_symlink() else None
        prior = PREVIOUS.resolve(strict=True) if PREVIOUS.is_symlink() else None
        if restart:
            stop()
        try:
            with lock("run.lock", 25):
                activate(target)
            if restart:
                boot(target)
        except Exception:
            # Activation can fail between the two symlink replacements. Keep
            # both rollback slots intact, including the very first update.
            try:
                with lock("run.lock", 10):
                    if old and CURRENT.resolve() != old:
                        swap(CURRENT, old)
                    if prior and PREVIOUS.resolve() != prior:
                        swap(PREVIOUS, prior)
                    elif not prior and PREVIOUS.is_symlink() and PREVIOUS.resolve() == old:
                        PREVIOUS.unlink()
            finally:
                if restart and old and CURRENT.resolve() == old:
                    boot(old)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=["install", "update", "rollback", "list"])
    parser.add_argument("--version", help="Explicit release, e.g. v0.1.1")
    args = parser.parse_args()
    if args.op == "list":
        print("Active:", version(CURRENT), "Previous:", previous() or "none")
        print("Published:", *sorted(releases(), key=numeric, reverse=True))
        return
    require(sys.platform == "darwin", "Installation requires macOS")
    require(sys.version_info >= (3, 9), "Python 3.9+ required")
    os.umask(0o077)
    BASE.mkdir(mode=0o700, exist_ok=True, parents=True)
    BUILDS.mkdir(mode=0o700, exist_ok=True)
    require(BUILDS.resolve() == BUILDS, "Unexpected versions path")
    with lock("install.lock"):
        tag = args.version
        if args.op != "install":
            require(CURRENT.is_symlink(), "Run install first")
        if args.op == "rollback":
            tag = tag or previous()
            require(tag, "No previous installation yet")
        try:
            report("preparing", tag)
            if not tag:
                tag = max(releases(), key=numeric)
            if args.op == "update":
                require(numeric(tag) >= numeric(version(CURRENT)), "Use rollback for an older release")
            target = prepare(tag, offline=args.op == "rollback" and not args.version)
            launcher()
            if target != CURRENT.resolve():
                switch(target)
            report("installed", tag)
            print("Installed", tag, "at", APP)
        except BaseException:
            report("failed", tag)
            raise


if __name__ == "__main__":
    main()
