"""Row-wise import and publication. No deletion in the worker, even after a crash."""

import os
import shutil
import contextlib
import time
import tempfile
import uuid
import subprocess
from pathlib import Path
import desktop
from desktop import Waiting
from storage import need, check, folder, key, sig, receipt_checked, SIDES
from cloud import split_zip, volume_bytes

LIMIT = 3_800_000_000
RESERVE = 536870912
ALBUM_LIMIT = 10


def source_for(v, drives, action, source=None):
    local = next((l for l in ("mac", "work", "export") if l in v), None)
    card = next(
        (l for l in drives if (not source or l == source) and l in v and not v[l].get("offline")), None
    )
    tg = v.get("tg", {})
    if action == "dayrestore":
        return "tg" if tg.get("complete") else None
    if action == "archive":
        if tg.get("complete"):
            return
        return local or card
    if not local:
        return card or ("tg" if tg.get("complete") else None)


def selection(engine, action, ids, source=None):
    from transfers import fingerprint

    answer = []
    total = 0
    lib = engine.lib
    with lib.lock:
        for ident in dict.fromkeys(ids):
            row = lib.rows.get(ident)
            need(row and not row.get("conflict"), "Обнови список и проверь имена файлов.")
            parts = row["files"]
            mains = [v for n, v in parts.items() if Path(n).suffix[1:].upper() not in SIDES]
            if mains and not any(
                (
                    "mac" in v
                    or "work" in v
                    or "export" in v
                    or source_for(v, lib.drives, action, source)
                    or v.get("tg", {}).get("complete")
                )
                for v in mains
            ):
                continue
            importing = any(source_for(v, lib.drives, action, source) in lib.drives for v in mains)
            for n, v in sorted(parts.items(), key=lambda x: Path(x[0]).suffix[1:].upper() in SIDES):
                l = source_for(v, lib.drives, action, source)
                if action == "onmac" and importing and "work" in v and "mac" not in v:
                    l = next((s for s in lib.drives if s in v and (not source or s == source)), None)
                if not l:
                    continue
                answer.append([ident, n, l, fingerprint(v[l], l)])
                total += v[l]["size"]
    if action == "archive":
        # Preserve main/sidecar ordering within each recording.
        answer.sort(key=lambda e: (lib.rows[e[0]]["day"], lib.rows[e[0]]["stem"]))
    return answer, total


def batch_space(engine, entries, action, limit, j):
    extra = 0
    size = 0
    for ident, n, l, _ in entries:
        f = engine.lib.rows[ident]["files"][n][l]
        if action == "dayrestore" or (l not in ("work", "mac", "export") and "mac" not in engine.lib.rows[ident]["files"][n]):
            size += f["size"]
        if action == "archive" and not delivered(j, ident, n):
            extra = max(extra, min(f["size"], volume_bytes(f["size"], limit)))
        if l == "tg" and j["transport"] == "api" and len(f.get("parts", [])) > 1:
            extra = max(extra, sum(p["size"] for p in f["parts"]))
    return size + extra + RESERVE


def safe_claim(engine, j, ident):
    created = j.get("createdFiles", {}).get(ident, {})
    row = engine.lib.rows.get(ident)
    if not created or not row or row.get("conflict") or not all(
            receipt_checked(fs) and engine.lib.bound(fs) for fs in row["files"].values()):
        return False
    mac = {n: v["mac"] for n, v in row["files"].items() if "mac" in v}
    if not mac or any(n not in created or key(f) != created[n] for n, f in mac.items()):
        return False
    for n, f in mac.items():
        tg = row["files"][n].get("tg", {})
        # Desktop-only receipts need a connected card with the saved identity.
        if not tg.get("verified") and not any(l in row["files"][n] for l in engine.lib.drives):
            return False
    return True


def offer_cleanup(engine, j, remaining, limit):
    if not remaining:
        return
    with engine.lib.lock:
        groups = list(dict.fromkeys(e[0] for e in remaining))
        needed = batch_space(engine, [e for e in remaining if e[0] == groups[0]], j["action"], limit, j)
        free = shutil.disk_usage(engine.temp).free
        if needed <= free:
            return
        candidates = []
        reclaimed = 0
        if j["action"] == "archive":
            for ident in j.get("createdFiles", {}):
                if ident in groups or not safe_claim(engine, j, ident):
                    continue
                candidates.append(ident)
                reclaimed += sum(
                    v["mac"]["size"] for v in engine.lib.rows[ident]["files"].values() if "mac" in v
                )
                if free + reclaimed >= needed:
                    break
            if free + reclaimed < needed:
                candidates = []
        raise Waiting("space", required=needed, free=free, cleanup=candidates, upcoming=remaining[0][1])


def confirm_cleanup(engine, jid):
    with engine.lock:
        j = next((j for j in engine.jobs if j["id"] == jid), None)
        need(j and j["state"] == "waiting" and j.get("wait", {}).get("stage") == "space", "Обнови очередь")
        with engine.lib.lock:
            candidates = j["wait"]["cleanup"]
            need(
                candidates and all(safe_claim(engine, j, i) for i in candidates),
                "Файлы изменились. Проверь хранилища.",
            )
            result = engine.plan(candidates, ["mac"], resume=jid)
            need(not result["last"], "Копия недоступна. Ничего не удалено.")
            return result


def desk_folder(engine, j):
    return folder(engine.temp, j["id"] + "-send")


def staged_file(engine,j,d):
    if not d.get("staged"):return desk_folder(engine,j)/d["name"]
    parent,group=d["staged"]
    need(parent.startswith("day-") and parent[4:].isdigit() and group.isalnum() and Path(d["name"]).name==d["name"],"Проверь путь отправки")
    return folder(engine.temp,parent,group)/d["name"]


def ensure_idle(engine,j):
    out=j.get("outgoing",{})
    if not out.get("docs"):return
    names={str(staged_file(engine,j,d)) for d in out["docs"]}
    check_open=subprocess.run(["/usr/sbin/lsof","-nP","-c","Telegram","-Fn"],capture_output=True,timeout=10)
    need(check_open.returncode == 0 or (check_open.returncode == 1 and not check_open.stdout
         and not check_open.stderr), "Не удалось проверить открытые файлы Telegram. Повтори попытку.")
    need(not any(s[1:] in names for s in check_open.stdout.decode(errors="replace").splitlines() if s.startswith("n")),"Telegram ещё читает файлы. Дождись окончания загрузки всех вложений.")


def check_album(docs):
    need(0 < len(docs) <= ALBUM_LIMIT, "Проверь количество вложений в группе.")
    need(len({d["record"] for d in docs}) == 1, "Разные записи нужно отправлять отдельными группами.")


def packets(job):
    return job.get("submittedGroups", []) + ([job["outgoing"]] if job.get("outgoing") else [])


def queued_docs(job):
    return {key([d["record"], d["name"]]): d for album in job.get("submittedGroups", [])
            for d in album["docs"]}


def submit_group(j, token):
    """Keep the whole packet on disk until its own delivery is confirmed."""
    out = j.get("outgoing") or {}
    need(j.get("state") == "waiting" and j.get("wait", {}).get("stage") == "send"
         and token and out.get("packet") == token and not out.get("submitted")
         and not out.get("ack") and not out.get("retry"), "Статус задачи изменился")
    check_album(out["docs"])
    out["submitted"] = True
    j.setdefault("submittedGroups", []).append(j.pop("outgoing"))


def review_oldest(engine, j):
    if j.get("submittedGroups"):
        with engine.lock:
            j["outgoing"] = j["submittedGroups"].pop(0)
            engine.persist()
        waiting_send(engine, j)


def waiting_send(engine, j):
    o = j["outgoing"]
    raise Waiting(
        "send",
        manual=o.get("manual", False),
        submitted=o.get("submitted",False),
        names=[d["name"] for d in o["docs"] if not d.get("verified")],
        sizes={d["name"]: d["size"] for d in o["docs"] if not d.get("verified")},
        groupItems=sum(not d.get("verified") for d in o["docs"]) > 1,
        packet=o["packet"],
        folder=str(desk_folder(engine, j)),
    )


def present(engine, j):
    o = j["outgoing"]
    check_album(o["docs"])
    sending = [staged_file(engine,j,d) for d in o["docs"] if not d.get("verified")]
    try:
        desktop.request_send(sending)
        o.pop("manual", None)
    except (OSError, subprocess.SubprocessError):
        # The same prepared files stay available for drag and drop in Finder.
        o["manual"] = True
    waiting_send(engine, j)


def pending_send(engine, j, pulse):
    from transfers import digest

    outgoing = j.get("outgoing")
    if not outgoing:
        return
    for d in outgoing["docs"]:
        p = staged_file(engine,j,d)
        if not d.get("verified") and not d.get("confirmed"):
            need(sig(p)[:4] == d["stamp"][:4], "Временный файл заменён")
    if outgoing.pop("retry", False):
        engine.persist()
        present(engine, j)
    for doc in outgoing["docs"]:
        if doc.get("verified") or doc.get("confirmed"):
            continue
        if outgoing.get("ack"):
            doc["confirmed"] = True
            if outgoing.get("auditedAt"):
                doc["desktopAuditedAt"] = outgoing["auditedAt"]
            continue
        path = desktop.receipt_file(doc["name"], outgoing["since"], doc["size"])
        if path:
            stamp = sig(path)
            need(stamp[:2] != doc["stamp"][:2], "Нужна независимая копия из «Избранного».")
            need(
                digest(path, pulse, "Проверка из «Избранного»") == doc["partsha"],
                "Проверочная копия отличается.",
            )
            doc["verified"] = True
            engine.persist()
    if any(not (d.get("verified") or d.get("confirmed")) for d in outgoing["docs"]):
        waiting_send(engine, j)
    engine.persist()
    for d in outgoing["docs"]:
        p = staged_file(engine,j,d)
        if p.exists():
            need(sig(p)[:4] == d["stamp"][:4], "Файл изменился после отправки.")
            p.unlink()
        stored = {k: v for k, v in d.items() if k not in ("stamp", "verified", "confirmed")}
        stored["desktopVerified" if d.get("verified") else "desktopConfirmed"] = True
        j.setdefault("verifiedParts", {})[key([d["record"], d["name"]])] = stored
    j.pop("outgoing", None)
    engine.persist()


def handoff(engine, j, docs):
    check_album(docs)
    j["outgoing"] = {"docs": docs, "since": time.time_ns(), "packet": uuid.uuid4().hex}
    engine.persist()
    present(engine, j)


def delivered(j, ident, n):
    docs = sorted(
        [
            d
            for d in j.get("verifiedParts", {}).values()
            if d.get("record") == ident and d.get("file") == n
        ],
        key=lambda d: d["index"],
    )
    if docs and docs[-1]["last"] and [d["index"] for d in docs] == list(range(1, len(docs) + 1)):
        return docs
    return []


def delivered_sha(j, ident, n, sha):
    docs = delivered(j, ident, n)
    need(all(d["sha"] == sha for d in docs), "Содержимое файла после отправки изменилось")
    return docs


def group_limit(lib, group, j):
    count = 0
    for _, (ident, name, loc, _) in group:
        size = lib.rows[ident]["files"][name][loc]["size"]
        limit = volume_bytes(size, LIMIT)
        count += 1 if size<=limit else (size+4096+limit-1)//limit
    count -= sum(d["record"] == group[0][1][0] for d in
                 [*queued_docs(j).values(), *j.get("verifiedParts",{}).values()])
    # Avoid putting the sidecar alone in the last group.
    return ALBUM_LIMIT-1 if count > ALBUM_LIMIT and count%ALBUM_LIMIT == 1 else ALBUM_LIMIT


def prepare_desktop(engine, j, ident, day, n, f, sha, pulse, batch, cap=ALBUM_LIMIT):
    from transfers import digest, space

    path = check(f)
    dest = desk_folder(engine, j)
    size = f["size"]
    need(size > 0, "Пустой файл")
    if delivered_sha(j, ident, n, sha):
        return

    def room(length):
        if batch and (len(batch) >= cap or shutil.disk_usage(dest).free < length + RESERVE):
            handoff(engine, j, batch)
        if shutil.disk_usage(dest).free < length + RESERVE:
            review_oldest(engine, j)
        space(dest, length)

    def piece(name, i, last, src, partsha):
        doc = dict(
            record=ident,
            file=n,
            name=name,
            day=day,
            sha=sha,
            original=size,
            index=i,
            last=last,
            partsha=partsha,
            size=src.stat().st_size,
        )
        ref = key([ident, name])
        prev = j.get("verifiedParts", {}).get(ref) or queued_docs(j).get(ref)
        if prev:
            need(all(prev[k] == v for k, v in doc.items()), "Состав пакета изменился")
            return
        target = dest / name
        if not target.exists():
            if src == path:
                # Never expose a half-copied attachment under its final name.
                # link() is exclusive, including when target is a dangling link.
                with tempfile.TemporaryDirectory(dir=dest) as work:
                    pending = Path(work) / "copy"
                    shutil.copyfile(path, pending)
                    with pending.open("rb") as stream:
                        os.fsync(stream.fileno())
                    os.link(pending, target, follow_symlinks=False)
            else:
                os.link(src, target, follow_symlinks=False)
        if src == path or not os.path.samefile(src, target):
            need(digest(target, pulse) == partsha, "Временная часть изменилась")
        doc["stamp"] = sig(target)
        j.setdefault("prepared", {})[name] = doc["stamp"][:4]
        engine.persist()
        batch.append(doc)
        if len(batch) >= cap:
            handoff(engine, j, batch)

    limit = volume_bytes(size, LIMIT)
    if size <= limit:
        room(size)
        piece(n, 1, True, path, sha)
    else:
        room(limit)
        for i, last, temp, h in split_zip(path, n, limit, engine.lib.base, pulse):
            check(f)
            piece(f"{n}.zip.{i:03}", i, last, temp, h)
            if not last and batch and shutil.disk_usage(dest).free < limit + RESERVE:
                handoff(engine, j, batch)
    check(f)


def finish_desktop(engine, j, ident, group):
    with engine.lib.lock:
        completed = []
        for i, (_, n, loc, version) in group:
            docs = delivered(j, ident, n)
            need(docs, "Не все вложения отправлены")
            completed.extend(docs)

            def same_file(p):
                return p["day"] == docs[0]["day"] and (p["name"] == n or p["name"].startswith(n + ".zip."))

            engine.lib.data["remote"] = [p for p in engine.lib.data["remote"] if not same_file(p)] + docs
        engine.lib.commit()
        engine.lib.index_delivery(ident, completed)
        j["done"].extend(i for i, _ in group)
    engine.persist()


def desktop_inputs(lib, group):
    docs = {}
    missing = []
    for i, (ident, n, loc, _) in group:
        if loc != "tg":
            continue
        with lib.lock:
            f = lib.rows[ident]["files"][n][loc]
        try:
            docs[i] = desktop.from_downloads(f)
        except Waiting as w:
            missing.extend(
                dict(name=p["name"], size=p["size"], exact=bool(p.get("id") or p.get("partsha")))
                for p in f["parts"] if p["name"] in w.data["names"]
            )
    if missing:
        raise Waiting("inbox", names=[p["name"] for p in missing], expected=missing)
    return docs


async def run(engine, j, pulse):
    from transfers import fingerprint, import_copy, upload_digest, download

    action = j["action"]
    is_upload = action == "archive"
    lib = engine.lib
    use_api = j["transport"] == "api"
    async with contextlib.AsyncExitStack() as stack:
        client = None
        if use_api and (is_upload or any(e[2] == "tg" for e in j["entries"])):
            need(engine.tg.gate.acquire(False), "Подожди завершения входа в Telegram")
            stack.callback(engine.tg.gate.release)
            client = await stack.enter_async_context(engine.tg.connected())
            if is_upload:
                await engine.tg.sync(client, pulse)
        if not use_api and is_upload:
            pending_send(engine, j, pulse)
            # Already queued whole recordings are indexed only after explicit receipt.
            staged={d["record"] for d in j.get("verifiedParts",{}).values() if d.get("staged")}
            for ident in staged:
                receipt=[(i,e) for i,e in enumerate(j["entries"]) if e[0]==ident and i not in j["done"]]
                if receipt and all(delivered(j,ident,e[1]) for _,e in receipt):
                    finish_desktop(engine,j,ident,receipt)
        limit = engine.tg.limit if client else LIMIT

        def remaining():
            return [e for i, e in enumerate(j["entries"]) if i not in j["done"]]

        ids = list(dict.fromkeys(e[0] for e in remaining()))
        if is_upload and not use_api:
            # A submitted packet is a reservation, never a delivery receipt.
            # Its files may already be on the Mac when the camera is detached.
            reserved = queued_docs(j)
            combined = dict(verifiedParts={**reserved, **j.get("verifiedParts", {})})
            todo = []
            for ident in ids:
                group = [(i, e) for i, e in enumerate(j["entries"]) if e[0] == ident and i not in j["done"]]
                if all(delivered(j, ident, e[1]) for _, e in group):
                    finish_desktop(engine, j, ident, group)
                elif not all(delivered(combined, ident, e[1]) for _, e in group):
                    todo.append(ident)
            ids = todo
        watch_day = action == "dayrestore" and not use_api
        missing = []
        for ident in ids:
            group = [(i, e) for i, e in enumerate(j["entries"]) if e[0] == ident and i not in j["done"]]
            j.update(name=group[0][1][1], index=len(j["done"]) + 1 if watch_day else group[0][0] + 1,
                     record=group[0][1][1])
            pulse("Проверка свободного места", 0, 0)
            with lib.lock:
                for pos, (i, (_, n, loc, version)) in enumerate(group):
                    variants = lib.rows.get(ident, {}).get("files", {}).get(n, {})
                    f = variants.get(loc, {})
                    if is_upload and loc.startswith("sd") and (not f or f.get("offline")):
                        # A job can span several albums. After a remount/restart
                        # only its own exact, previously verified copy may take over.
                        mac = variants.get("mac")
                        need(mac and key(mac) == j.get("createdFiles", {}).get(ident, {}).get(n)
                             and lib.known_sha("mac", mac), "Локальная копия изменилась")
                        check(mac)
                        f, loc, version = mac, "mac", fingerprint(mac, "mac")
                        group[pos] = (i, [ident, n, loc, version])
                    need(
                        f and fingerprint(f, loc) == version,
                        "Источник отключён или изменился. Повтори выбор.",
                    )
            if watch_day:
                # A later recording can arrive first. Keep the entry indices stable
                # for restart, and validate every part again before extraction.
                try:
                    inputs = desktop_inputs(lib, group)
                except Waiting as wait:
                    if wait.data["stage"] != "inbox":
                        raise
                    missing.append(wait.data["expected"])
                    continue
                offer_cleanup(engine, j, [e for _, e in group], limit)
            else:
                try:
                    offer_cleanup(engine, j, [e for _, e in group], limit)
                except Waiting:
                    review_oldest(engine, j)
                    raise
                inputs = desktop_inputs(lib, group) if not client and not is_upload else {}
            # A full recording, including LRF, must be staged before it can leave the Mac.
            for i, (_, n, loc, version) in group:
                j.update(name=n, index=len(j["done"]) + 1 if watch_day else i + 1)
                with lib.lock:
                    r = lib.rows[ident]
                    v = r["files"][n]
                    f = v[loc]
                    need(not r.get("conflict") and fingerprint(f, loc) == version, "Источник изменился")
                    if loc in ("mac", "work", "export"):
                        check(f)
                        continue
                    if action == "dayrestore":
                        need(loc == "tg" and r["day"] == j["downloadDay"], "Источник изменился")
                        target = folder(desktop.DOWNLOADS, "DJI", r["day"]) / n
                    else:
                        target = lib.target(r) / n
                    tmp = engine.temp / (j["id"] + "-" + str(i) + ".part")
                    prior = None if action == "dayrestore" else v.get("mac")
                if prior:
                    need(
                        key(prior) == j.get("createdFiles", {}).get(ident, {}).get(n),
                        "На Mac появилась другая копия. Обнови выбор.",
                    )
                    check(prior)
                elif loc == "tg":
                    if client:
                        proof = await download(engine.tg, client, n, f, target, tmp, pulse)
                    else:
                        desktop_file = inputs[i]
                        if len(desktop_file["parts"]) > 1:
                            proof = desktop.unpack_volumes(desktop_file, n, target, tmp, pulse)
                        else:
                            adapter = desktop.DesktopSource()
                            proof = await download(adapter, adapter, n, desktop_file, target, tmp, pulse)
                    lib.installed(ident, "export" if action == "dayrestore" else "mac", target, proof)
                else:
                    existed = target.exists()
                    version = import_copy(lib, ident, loc, f, target, tmp, pulse)
                    if not existed and is_upload:
                        j.setdefault("createdFiles", {}).setdefault(ident, {})[n] = version
                        engine.persist()
                if not is_upload:
                    j["done"].append(i)
                    engine.persist()
            if is_upload:
                batch = []
                with lib.lock:
                    cap = group_limit(lib,group,j) if not client else ALBUM_LIMIT
                for i, (_, n, loc, version) in group:
                    j.update(name=n, index=i + 1)
                    with lib.lock:
                        r = lib.rows[ident]
                        v = r["files"][n]
                        local = loc if loc in ("mac", "work", "export") else "mac"
                        f = v[local]
                        if local != loc:
                            need(key(f) == j["createdFiles"][ident][n], "Локальная копия изменилась")
                    sha = upload_digest(lib, v, local, pulse)
                    if client:
                        parts = await engine.tg.upload(client, n, f, r["day"], sha, pulse)
                        lib.index_delivery(ident, parts)
                        j["done"].append(i)
                        engine.persist()
                    else:
                        prepare_desktop(engine, j, ident, r["day"], n, f, sha, pulse, batch, cap)
                if not client:
                    if batch:
                        handoff(engine, j, batch)
                    if all(delivered(j, ident, e[1]) for _, e in group):
                        finish_desktop(engine, j, ident, group)
        review_oldest(engine, j)
        if missing:
            raise Waiting("inbox", groups=missing, names=[d["name"] for group in missing for d in group])


def job_progress(j, readings=None):
    """Measured work in original bytes. Telegram offsets never establish a receipt."""
    result = {"restored": len(j["done"])} if j.get("downloadDay") else {}
    weights = j.get("weights")
    if not weights or len(weights) != len(j["entries"]):
        return result
    done = set(j["done"])
    albums = packets(j)
    docs = [d for a in albums for d in a["docs"]]
    measured = readings or {}
    by_source = {}
    seen = set()
    # During handoff an attachment may still appear in both collections.
    # Prefer a receipt and count its byte range exactly once. Incomplete old
    # staging metadata is never a reason to increase the displayed progress.
    for part in list(j.get("verifiedParts", {}).values()) + docs:
        if not all(part.get(field) for field in ("name", "record", "file", "size")):
            continue
        k = part["record"], part["file"]
        identity = (k, part["name"])
        if identity in seen:
            continue
        seen.add(identity)
        value = part["size"] if part.get("desktopConfirmed") or part.get("desktopVerified") else min(
            part["size"], max(0, measured.get(part["name"], 0)))
        by_source[k] = by_source.get(k, 0) + value
    days = {}
    card = 0
    ready = 0
    for i, (ident, name, loc, _) in enumerate(j["entries"]):
        day, size = weights[i]
        stats = days.setdefault(day, dict(total=0, at=0, complete=0, count=0))
        stats["total"] += size
        stats["count"] += 1
        stats["complete"] += int(i in done)
        stats["at"] += size if i in done else min(size, by_source.get((ident, name), 0))
        if loc.startswith("sd"):
            card += 1
            ready += int(i in done or name in j.get("createdFiles", {}).get(ident, {}))
    result.update(meter=dict(days=days, at=sum(d["at"] for d in days.values()), complete=len(done),
                        submitted=sum(bool(a.get("submitted")) for a in albums),
                        pending=[dict(names=[d["name"] for d in a["docs"]]) for a in albums if a.get("submitted")],
                        card=card, copied=ready))
    return result
