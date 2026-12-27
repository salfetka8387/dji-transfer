"""Local index. Only references to the media are stored here."""

import datetime as dt
import hashlib
import json
import os
import plistlib
import re
import shutil
import stat
import subprocess
import tempfile
import threading
from collections import defaultdict
from pathlib import Path

BASE = Path.home() / "Library" / "Application Support" / "DJI Transfer"
ROOT = Path.home() / "Movies" / "DJI"
CHUNK = 4 * 1024**2
PART = re.compile(r"(.+)\.zip\.(\d{3,})$", re.I)
SIDES = {"LRF", "THM", "SRT", "LRC", "XMP", "LRV", "TXT", "XML"}
PHOTOS = {"JPEG", "JPG", "DNG", "PNG", "HEIC", "TIF", "TIFF", "RAW"}
VIDEOS = {"OSV", "MP4", "MOV", "M4V", "AVI", "MXF", "MTS", "INSV"}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def load(path, fallback=None):
    return json.loads(path.read_text()) if path.exists() else fallback


def save(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        try:
            json.dump(data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def key(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:24]


def valid(n):
    return bool(
        n
        and len(n.encode()) <= 255
        and not n.startswith(".")
        and not re.search(r"[/\\:\x00-\x1f]", n)
        and Path(n).suffix
    )


def filedate(n, fallback):
    m = re.search(r"(?<!\d)(20\d{6})(\d{6})?", n)
    if m:
        try:
            return dt.datetime.strptime(m[1], "%Y%m%d").date().isoformat()
        except ValueError:
            pass
    return fallback


def sig(p):
    info = p.lstat()
    need(stat.S_ISREG(info.st_mode) and p.resolve() == p.absolute(), "Файл перемещён или заменён ссылкой")
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def check(f):
    p = Path(f["path"])
    need(sig(p) == f["sig"], "Файл изменился. Обнови список и повтори действие.")
    return p


def folder(root, *parts):
    target = Path(root)
    for p in ("", *parts):
        need("/" not in p and p not in (".", ".."), "Некорректная папка")
        target = target / p
        need(target.resolve() == target.absolute(), "В пути к медиатеке есть ссылка")
        target.mkdir(exist_ok=True, mode=0o700)
    return target


def local_files(directory):
    def error(e):
        raise e

    for base, dirs, names in os.walk(directory, onerror=error):
        dirs[:] = [n for n in dirs if not n.startswith(".") and not (Path(base) / n).is_symlink()]
        for n in names:
            p = Path(base) / n
            if valid(n) and not p.is_symlink() and p.is_file():
                yield p


def storage(path):
    s = shutil.disk_usage(path)
    return dict(total=s.total, free=s.free)


def mounts():
    return sorted(
        (str(p), p.stat().st_dev)
        for p in Path("/Volumes").iterdir()
        if not p.is_symlink() and not p.name.startswith(".") and p.name != "Recovery"
    )


_disk_cache = {}


def cards():
    disks = {}
    for name, dev in mounts():
        p = Path(name)
        if not (p / "DCIM").is_dir() or (p / "DCIM").is_symlink():
            continue
        token = (name, dev, p.stat().st_ino, p.stat().st_ctime_ns)
        if token not in _disk_cache:
            raw = subprocess.check_output(["/usr/sbin/diskutil", "info", "-plist", name], timeout=18)
            _disk_cache[token] = plistlib.loads(raw)
        info = _disk_cache[token]
        if info.get("Internal") is not False:
            continue
        ident = info.get("VolumeUUID") or info.get("DiskUUID") or [name, dev]
        disks["sd" + key(ident)] = p
    return disks


def receipt_checked(versions):
    """Use the same evidence for the dashboard and every removal path."""
    tg = versions.get("tg", {})
    parts = tg.get("parts", [])
    return bool(tg.get("complete") and parts and (
        tg.get("verified") or all(p.get("desktopAuditedAt") or p.get("desktopVerified") for p in parts)
    ))


def remote_groups(docs):
    result = defaultdict(list)
    for d in docs:
        n = d["name"]
        if not valid(n):
            continue
        m = PART.fullmatch(n)
        original = m[1] if m else n
        if valid(original):
            result[(filedate(original, d["day"]), original)].append(d)
    for (day, n), items in result.items():
        parts = sorted(items, key=lambda d: d["name"])
        numbers = [int(PART.fullmatch(p["name"])[2]) if PART.fullmatch(p["name"]) else 0 for p in parts]
        full = numbers == [0] or (
            len(numbers) > 1
            and numbers == list(range(1, len(parts) + 1))
            and all(p["size"] == parts[0]["size"] for p in parts[:-1])
            and parts[-1]["size"] <= parts[0]["size"]
        )
        marked = [p for p in parts if p.get("sha")]
        if marked:
            full = (
                full
                and len(marked) == len(parts)
                and len({(p["sha"], p["original"]) for p in marked}) == 1
                and all(
                    p["index"] == i + 1 and (p["last"] == (i == len(parts) - 1))
                    for i, p in enumerate(parts)
                )
            )
        elif numbers != [0] and parts[-1]["size"] == parts[0]["size"]:
            full = False
        yield (
            day,
            n,
            dict(
                parts=parts,
                size=parts[0].get("original") or sum(p["size"] for p in parts),
                complete=full,
                live=all(p.get("id") for p in parts),
                sha=parts[0].get("sha"),
            ),
        )


class Library:
    def __init__(self, base=BASE, root=ROOT, find=cards):
        self.base, self.root, self.find = base, root, find
        self.lock = threading.RLock()
        self.db = base / "library.json"
        self.data = load(self.db, load(base / "import.json", {}))
        for k, v in dict(remote=[], work={}, trips={}, estimates={}, offline={}).items():
            self.data.setdefault(k, v)
        seed = load(base / "import.json", {})
        names = {p["name"]: p["size"] for p in seed.get("remote", [])}
        for doc in self.data["remote"]:
            if not doc.get("id") and not doc.get("sha") and doc["name"] in names:
                doc["size"] = names[doc["name"]]
        self.drives = {}
        self.rows = {}
        self.warning = ""
        self.connection = 0
        self.ready = False
        self.ordered_proofs = {}

    def remember(self, loc, path, proof):
        """Bind a previously measured digest to an exact local file snapshot."""
        sha, stamp = proof
        need(sig(path) == stamp, "Файл изменился во время проверки")
        with self.lock:
            self.data.setdefault("copyProofs", {})[str(path)] = [loc, stamp, sha]
            self.commit()

    def known_sha(self, loc, f):
        with self.lock:
            stored = self.data.get("copyProofs", {}).get(f["path"]) or self.ordered_proofs.get(f["path"])
            if stored and stored[:2] == [loc, f["sig"]]:
                return stored[2]

    def bound(self, versions):
        tg = versions.get("tg", {})
        return bool(tg.get("sha")) and all(
            f["size"] == tg["size"] and self.known_sha(loc, f) == tg["sha"]
            for loc, f in versions.items() if f.get("path") and not f.get("offline")
        )

    def commit(self):
        save(self.db, self.data)

    def allocate(self, days):
        trips = self.data["trips"]
        for d in sorted(days):
            if d in trips:
                continue

            def distance(x):
                return abs((dt.date.fromisoformat(x) - dt.date.fromisoformat(d)).days)

            nearest = min(trips, key=distance, default=None)
            trips[d] = (
                trips[nearest]
                if nearest and distance(nearest) <= 3
                else "Поездка " + d[8:] + "." + d[5:7] + "." + d[:4]
            )

    def scan(self):
        with self.lock:
            out = {}
            errors = []

            def row(day, name):
                stem = Path(name).stem
                ident = key([day, stem])
                return out.setdefault(ident, dict(id=ident, stem=stem, day=day, files={}))

            def add(path, loc, name=None, date=None):
                s = sig(path)
                n = name or path.name
                day = filedate(n, date or dt.date.fromtimestamp(s[3] / 1e9).isoformat())
                r = row(day, n)
                versions = r["files"].setdefault(n, {})
                if loc in versions:
                    r["conflict"] = True
                    return
                versions[loc] = dict(path=str(path), sig=s, size=s[2])

            folder(self.root)
            for path in local_files(self.root):
                m = re.search(r"20\d\d-\d\d-\d\d", path.parent.name)
                try:
                    day = dt.date.fromisoformat(m[0]).isoformat() if m else None
                except ValueError:
                    day = None
                add(path, "mac", date=day)
            for s, (name, size, ino, mtime) in self.data["work"].items():
                p = Path(s)
                try:
                    if sig(p)[1:4] == [ino, size, mtime]:
                        add(p, "work", name)
                except (OSError, ValueError):
                    continue
            for path, saved in self.data.get("exports", {}).items():
                p = Path(path)
                try:
                    if sig(p) == saved["sig"] and p.name == saved["name"]:
                        add(p, "export", p.name, saved["day"])
                except (OSError, ValueError):
                    continue
            drives = {}
            try:
                connected = self.find()
            except Exception as e:
                connected = {}
                errors.append("Проверка карты · " + str(e))
            for loc, p in connected.items():
                try:
                    files = list(local_files(p / "DCIM"))
                    if not (
                        p.name.lower().startswith(("dji", "osmo"))
                        or any(
                            x.name.upper().startswith(("CAM_", "DJI_")) or x.suffix.upper() == ".OSV"
                            for x in files
                        )
                        or loc in self.data["offline"]
                    ):
                        continue
                    for path in files:
                        add(path, loc)
                    drives[loc] = dict(name=p.name, **storage(p))
                    self.data["offline"][loc] = {
                        "name": p.name,
                        "items": [
                            [r["day"], n, v[loc]["size"]]
                            for r in out.values()
                            for n, v in r["files"].items()
                            if loc in v
                        ],
                    }
                except PermissionError:
                    errors.append(
                        f"Нет доступа к {p.name}. В настройках macOS разреши Терминалу доступ к съёмным томам в разделе «Конфиденциальность и безопасность» → «Файлы и папки»."
                    )
                except OSError as e:
                    errors.append(str(e))
            for loc, d in self.data["offline"].items():
                if loc in drives:
                    continue
                for day, n, size in d["items"]:
                    row(day, n)["files"].setdefault(n, {})[loc] = dict(
                        size=size, offline=True, volume=d["name"]
                    )
            for day, n, f in remote_groups(self.data["remote"]):
                f["verified"] = bool(
                    f["sha"]
                    and f["complete"]
                    and f["live"]
                    and all(self.data.get("receipts", {}).get(str(p["id"])) == key(p) for p in f["parts"])
                )
                row(day, n)["files"].setdefault(n, {})["tg"] = f
            self.allocate([r["day"] for r in out.values()])
            for r in out.values():
                r["trip"] = self.data["trips"][r["day"]]
                for versions in r["files"].values():
                    if (
                        len({x["size"] for l, x in versions.items() if not x.get("offline") and l != "tg"})
                        > 1
                    ):
                        r["conflict"] = True
            if set(drives) - set(self.drives):
                self.connection += 1
            self.drives = drives
            self.rows = out
            self.ready = True
            self.warning = " · ".join(errors)
            self.commit()

    def target(self, r):
        d = r["day"]
        return folder(self.root, r["trip"], "День " + d)

    def change_trip(self, days, title):
        title = title.strip()
        need(
            title
            and not title.startswith(".")
            and not re.search(r"[/\\:\x00-\x1f]", title)
            and len(title.encode()) <= 180,
            "Проверь название поездки",
        )
        with self.lock:
            need(days and set(days) <= set(self.data["trips"]), "Выбери дни поездки")
            for day in days:
                self.data["trips"][day] = title
            self.commit()
            self.scan()

    def view(self):
        with self.lock:
            items = []
            for r in self.rows.values():
                fs = r["files"]

                def ext(n):
                    return Path(n).suffix[1:].upper()

                main = [n for n in fs if ext(n) not in SIDES] or list(fs)
                first = sorted(main, key=lambda n: (ext(n) not in VIDEOS, n))[0]
                places = sorted(set().union(*(set(v) for v in fs.values())))

                def status(l):
                    have = {n for n, v in fs.items() if l in v}
                    if all(fs[n][l].get("offline") for n in have):
                        return "offline"
                    if any(not fs[n][l].get("complete", True) for n in have):
                        return "partial"
                    if not have.intersection(main):
                        return "lrf" if all(ext(n) == "LRF" for n in have) else "partial"
                    if len(have) < len(fs):
                        return "partial"
                    if l == "tg" and all(
                        p.get("desktopVerified") for v in fs.values() for p in v[l]["parts"]
                    ):
                        return "verified"
                    if l == "tg" and any(
                        p.get("desktopConfirmed") for v in fs.values() for p in v[l]["parts"]
                    ):
                        return "confirmed"
                    if l == "tg" and not fs[first][l]["live"]:
                        return "cached"
                    if l == "tg" and all(v[l].get("verified") for v in fs.values()):
                        return "verified"
                    return "yes"

                def present(n, loc):
                    f = fs[n].get(loc)
                    return bool(f and not f.get("offline") and f.get("complete", True))

                def size(v):
                    return max(
                        (f["size"] for f in v.values() if "path" in f),
                        default=max(f["size"] for f in v.values()),
                    )

                states = {l: status(l) for l in places}
                if (
                    "mac" in states
                    and "work" in states
                    and all("mac" in v or "work" in v for v in fs.values())
                ):
                    states["mac"] = "yes"
                original = next((n for n in main if ext(n) not in SIDES), None)
                can_upload = not original or any(present(original, l) for l in ["mac", "work", "export"])
                can_restore = not original or present(original, "tg")
                new = any(
                    any(present(n, l) for l in self.drives)
                    and not any(present(n, l) for l in ["mac", "work", "export", "tg"])
                    for n in fs
                )
                detail = [
                    dict(
                        name=n,
                        size=size(v),
                        places=list(v),
                        remoteComplete=bool(v.get("tg", {}).get("complete")),
                        deliveryAudit=any(p.get("desktopAuditedAt") for p in v.get("tg",{}).get("parts",[])),
                        receiptChecked=receipt_checked(v) and self.bound(v),
                        snapshotMismatch=receipt_checked(v) and not self.bound(v),
                        remoteLive=bool(v.get("tg", {}).get("live")),
                        attachments=[part["name"] for part in v.get("tg",{}).get("parts",[])],
                        parts=len(v.get("tg", {}).get("parts", [])),
                        paths={l: f["path"] for l, f in v.items() if f.get("path")},
                    )
                    for n, v in fs.items()
                ]
                items.append(
                    dict(
                        id=r["id"],
                        name=first,
                        day=r["day"],
                        trip=r["trip"],
                        typ=ext(first),
                        photo=ext(first) in PHOTOS,
                        new=new,
                        states=states,
                        details=detail,
                        canUpload=can_upload,
                        canRestore=can_restore,
                        conflict=r.get("conflict", False),
                        size=sum(size(v) for v in fs.values()),
                        approx=any(
                            "tg" in v
                            and not v["tg"]["live"]
                            and not v["tg"].get("sha")
                            and not any(f.get("path") for f in v.values())
                            for v in fs.values()
                        ),
                        unknown=any(not size(v) for v in fs.values()),
                    )
                )
            return dict(
                items=items,
                drives=self.drives,
                mac=storage(self.root.parent),
                root=str(self.root),
                warning=self.warning,
                ready=self.ready,
                estimates=self.data["estimates"],
                connection=self.connection,
                synced=self.data.get("synced"),
                remoteBytes=sum(p["size"] for p in self.data["remote"]),
            )
