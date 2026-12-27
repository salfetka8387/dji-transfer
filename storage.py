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


def save(path, data, *, unchanged=None):
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    digest = hashlib.sha256(encoded).digest()
    if unchanged and digest == unchanged[0]:
        try:
            st = path.lstat()
            if (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) == unchanged[1]:
                return unchanged
        except FileNotFoundError:
            pass
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
            try:
                st = os.fstat(f.fileno())
                identity = st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
            except OSError:
                identity = None
        finally:
            Path(f.name).unlink(missing_ok=True)
    # Some filesystems do not support directory fsync. Once the replacement
    # succeeded, reporting a failed transaction would diverge from disk.
    try:
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except OSError:
        pass
    return digest, identity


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
    result = []
    for p in Path("/Volumes").iterdir():
        try:
            if not p.is_symlink() and not p.name.startswith(".") and p.name != "Recovery":
                result.append((str(p), p.stat().st_dev))
        except OSError:
            # A volume can disappear after enumeration.
            continue
    return sorted(result)


_disk_cache = {}


def cards(warnings=None):
    disks = {}
    seen = set()
    for name, dev in mounts():
        p = Path(name)
        try:
            if not (p / "DCIM").is_dir() or (p / "DCIM").is_symlink():
                continue
            stamp = p.stat()
            token = (name, dev, stamp.st_ino, stamp.st_ctime_ns)
            seen.add(token)
            info = _disk_cache.get(token)
            if info is None:
                raw = subprocess.check_output(["/usr/sbin/diskutil", "info", "-plist", name], timeout=18)
                info = plistlib.loads(raw)
                if not isinstance(info, dict):
                    raise ValueError("Invalid disk information")
                _disk_cache[token] = info
            if info.get("Internal") is not False:
                continue
            ident = info.get("VolumeUUID") or info.get("DiskUUID") or [name, dev]
            disks["sd" + key(ident)] = p
        except (OSError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError):
            if warnings is not None:
                warnings.append("Проверка карты · " + p.name)
    for token in set(_disk_cache) - seen:
        _disk_cache.pop(token, None)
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
        def number(doc):
            match = PART.fullmatch(doc["name"])
            return int(match[2]) if match else 0

        parts = sorted(items, key=number)
        numbers = [number(p) for p in parts]
        full = (numbers == [0] and not PART.fullmatch(parts[0]["name"])) or (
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
        self._saved = None
        self.data = load(self.db) if self.db.exists() else load(base / "import.json", {})
        for k, v in dict(remote=[], work={}, trips={}, estimates={}, offline={}).items():
            self.data.setdefault(k, v)
        seed = {}
        if self.db.exists() and any(not d.get("id") and not d.get("sha") for d in self.data["remote"]):
            # Only legacy estimates use this optional import. The live catalog is authoritative.
            try:
                candidate = load(base / "import.json", {})
                if isinstance(candidate, dict) and isinstance(candidate.get("remote"), list):
                    seed = candidate
            except (OSError, ValueError):
                pass
        names = {p["name"]: p["size"] for p in seed.get("remote", [])
                 if isinstance(p, dict) and isinstance(p.get("name"), str) and type(p.get("size")) is int}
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

    def installed(self, ident, loc, path, proof, source=None):
        """Publish just this installed file and both snapshot proofs in one journal write."""
        sha, stamp = proof
        with self.lock:
            r = self.rows[ident]
            versions = r["files"][path.name]
            need(not r.get("conflict") and sig(path) == stamp, "Файл изменился во время проверки")
            existing = versions.get(loc)
            need(not existing or existing.get("path") == str(path), "На Mac появилась другая копия. Обнови выбор.")
            need(all(other["size"] == stamp[2] for place, other in versions.items()
                     if other.get("path") and place != loc and not other.get("offline")),
                 "Обнаружены разные файлы с одним именем. Разреши конфликт в Finder.")
            proofs = {str(path): [loc, stamp, sha]}
            if source:
                origin, f = source
                proofs[str(check(f))] = [origin, f["sig"], sha]
            if loc == "export":
                self.data.setdefault("exports", {})[str(path)] = dict(sig=stamp, name=path.name, day=r["day"])
            self.data.setdefault("copyProofs", {}).update(proofs)
            self.commit()
            versions[loc] = dict(path=str(path), sig=stamp, size=stamp[2])
            return key(versions[loc])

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
        self._saved = save(self.db, self.data, unchanged=self._saved)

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

    def grouped_remote(self, docs):
        receipts = self.data.get("receipts", {})
        for day, n, f in remote_groups(docs):
            f["verified"] = bool(
                f["sha"] and f["complete"] and f["live"]
                and all(receipts.get(str(p["id"])) == key(p) for p in f["parts"])
            )
            yield day, n, f

    def index_delivery(self, ident, docs):
        """Use the same grouping and proof rules as a scan, without reading the card."""
        with self.lock:
            row = self.rows[ident]
            groups = list(self.grouped_remote(docs))
            need(groups and all(day == row["day"] and n in row["files"] and f["complete"]
                                for day, n, f in groups), "Не все вложения отправлены")
            for _, name, remote in groups:
                row["files"][name]["tg"] = remote

    def scan(self):
        # diskutil can be slow on a failing volume. Keep the last complete
        # snapshot available to the dashboard during the probe.
        errors = []
        try:
            connected = cards(errors) if self.find is cards else self.find()
        except Exception as e:
            connected = {}
            errors.append("Проверка карты · " + str(e))
        with self.lock:
            out = {}

            def row(day, name):
                stem = Path(name).stem
                ident = key([day, stem])
                return out.setdefault(ident, dict(id=ident, stem=stem, day=day, files={}))

            def add(path, loc, name=None, date=None, stamp=None):
                s = stamp or sig(path)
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
                    snapshots = [(path, sig(path)) for path in files]
                    drives[loc] = dict(name=p.name, **storage(p))
                    for path, stamp in snapshots:
                        add(path, loc, stamp=stamp)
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
                except (OSError, ValueError) as e:
                    errors.append(str(e))
            for loc, d in self.data["offline"].items():
                if loc in drives:
                    continue
                for day, n, size in d["items"]:
                    row(day, n)["files"].setdefault(n, {})[loc] = dict(
                        size=size, offline=True, volume=d["name"]
                    )
            for day, n, f in self.grouped_remote(self.data["remote"]):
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
                checked = {n: self.bound(v) for n, v in fs.items() if receipt_checked(v)}
                detail = [
                    dict(
                        name=n,
                        size=size(v),
                        places=list(v),
                        remoteComplete=bool(v.get("tg", {}).get("complete")),
                        deliveryAudit=any(p.get("desktopAuditedAt") for p in v.get("tg",{}).get("parts",[])),
                        receiptChecked=checked.get(n, False),
                        snapshotMismatch=checked.get(n) is False,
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
