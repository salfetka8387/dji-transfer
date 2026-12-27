"""Offline regression tests, using only generated media and an in-memory Saved Messages."""

import asyncio
import hashlib
import io
import os
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from telethon import types
from telethon.client.downloads import DownloadMethods

from storage import Library, sig
from transfers import Engine, Stop, download


class Saved(DownloadMethods):
    def __init__(self):
        self.messages = {}
        self.data = {}
        self.reads = []
        self.fail_verify = False
        self.change_on_final = False
        self.bad_send = False

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def is_user_authorized(self):
        return True

    async def get_me(self):
        return SimpleNamespace(id=77, bot=False, premium=True)

    async def iter_messages(self, peer, **kwargs):
        assert peer == "me"
        for msg in reversed(list(self.messages.values())):
            yield msg

    async def _iter_download(self, location, **kwargs):
        if self.fail_verify:
            raise ConnectionError("disconnected")
        self.reads.append(location.id)
        data = self.data[location.id]
        for k in range(0, len(data), 919):
            yield data[k : k + 919]

    async def upload_file(self, path, file_size, part_size_kb, progress_callback, file_name):
        assert part_size_kb == 512
        content = Path(path).read_bytes()
        assert len(content) == file_size
        progress_callback(len(content), len(content))
        return content

    def store(self, name, data, caption="", msg_id=None):
        msg_id = msg_id or (len(self.messages) + 1)
        doc_id = 1000 + len(self.data)
        now = datetime.now(timezone.utc)
        doc = types.Document(
            doc_id,
            0,
            b"",
            now,
            "application/octet-stream",
            len(data),
            1,
            [types.DocumentAttributeFilename(name)],
        )
        msg = types.Message(
            id=msg_id,
            peer_id=types.PeerUser(77),
            date=now,
            message=caption,
            media=types.MessageMediaDocument(document=doc),
        )
        self.data[doc_id] = data
        self.messages[msg.id] = msg
        return msg

    def replace(self, msg_id):
        msg = self.messages[msg_id]
        data = self.data[msg.document.id]
        return self.store(msg.file.name, bytes([data[0] ^ 1]) + data[1:], msg.raw_text, msg_id)

    async def send_file(self, peer, content, force_document, caption, parse_mode, attributes):
        assert peer == "me" and force_document and parse_mode is None
        msg = self.store(attributes[0].file_name, content, caption)
        return self.replace(msg.id) if self.bad_send else msg

    async def get_messages(self, peer, ids):
        assert peer == "me"
        if isinstance(ids, list):
            if self.change_on_final:
                self.replace(ids[0])
            return [self.messages.get(i) for i in ids]
        return self.messages.get(ids)

    async def iter_download(self, m, offset=0, **kw):
        assert m.peer_id.user_id == 77
        data = self.data[m.document.id]
        for i in range(offset, len(data), 4096):
            yield data[i : i + 4096]

    async def delete_messages(self, peer, ids, revoke):
        assert peer == "me"
        for i in ids:
            del self.messages[i]


def noop(*args):
    pass


class Offline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.base = Path(tmp.name).resolve()
        self.card = root / "Card"
        self.src = self.card / "DCIM" / "CAM_20240424001000_0001_D.OSV"
        self.src.parent.mkdir(parents=True)
        self.raw = os.urandom(260989)
        self.src.write_bytes(self.raw)
        self.lrf = self.src.with_suffix(".LRF")
        self.lrf.write_bytes(b"proxy")
        self.lib = Library(root, root / "DJI", lambda: {"sd01": self.card})
        self.lib.scan()
        self.ident = next(iter(self.lib.rows))
        self.saved = Saved()
        self.e = Engine(self.lib)
        self.tg = self.e.tg
        self.tg.status = "ready"
        self.tg.uid = 77
        self.tg.client = lambda c: self.saved
        self.tg.limit = 36000
        self.f = self.lib.rows[self.ident]["files"][self.src.name]["sd01"]

    def job(self, a):
        self.e.add(a, [self.ident])
        j = self.e.jobs[-1]
        asyncio.run(self.e.run(j))
        j["state"] = "done"
        return j

    def test_api_archive_index_matches_full_scan(self):
        with patch.object(self.lib,"scan",wraps=self.lib.scan) as scans:
            j = self.job("archive")
            self.assertEqual(scans.call_count,1)  # initial API inventory only
            self.assertEqual(j["done"],[0,1])
        indexed = self.lib.rows
        self.lib.scan()
        self.assertEqual(indexed,self.lib.rows)
        self.assertTrue(all(d["receiptChecked"] for d in self.lib.view()["items"][0]["details"]))
        self.assertEqual(self.src.read_bytes(),self.raw)

    def test_copy_pair_recheck_no_automatic_removal(self):
        self.job("copy")
        self.assertEqual(self.src.read_bytes(), self.raw)
        self.assertTrue(self.lrf.exists())
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)
        self.assertEqual(next(self.lib.root.rglob("*.LRF")).read_bytes(), b"proxy")
        self.assertFalse(self.lib.view()["items"][0]["new"])
        self.assertEqual(len(self.saved.messages), 0)
        with self.assertRaises(ValueError):
            self.job("copy")

    def audit_desktop(self):
        day = self.lib.rows[self.ident]["day"]
        self.lib.data["remote"] = [
            dict(name=p.name, day=day, original=p.stat().st_size, size=p.stat().st_size,
                 index=1, last=True, sha=hashlib.sha256(p.read_bytes()).hexdigest(),
                 desktopConfirmed=True, desktopAuditedAt=1)
            for p in (self.src, self.lrf)
        ]
        for p in (self.src, self.lrf):
            self.lib.remember("sd01", p, (hashlib.sha256(p.read_bytes()).hexdigest(), sig(p)))
        self.lib.scan()

    def test_no_receipt_or_partial_receipt_blocks_removal_everywhere(self):
        self.job("copy")
        for place in ("sd01", "mac"):
            with self.assertRaisesRegex(ValueError, "сверку"):
                self.e.plan([self.ident], [place])
        self.audit_desktop()
        self.lib.data["remote"][1].pop("desktopAuditedAt")
        self.lib.scan()
        for place in ("sd01", "mac", "tg", "export", "staged"):
            with self.assertRaisesRegex(ValueError, "сверку"):
                self.e.plan([self.ident], [place])
        self.assertFalse(self.e.tokens)
        self.assertTrue(self.src.exists() and self.lrf.exists())

    def test_receipt_revocation_and_replacement_invalidate_open_confirmation(self):
        for replacement in (None, 2):
            self.audit_desktop()
            ticket = self.e.plan([self.ident], ["sd01"])
            self.lib.data["remote"][0]["desktopAuditedAt"] = replacement
            with self.assertRaises(ValueError):
                self.e.delete(ticket["token"], "УДАЛИТЬ")
            self.assertTrue(self.src.exists() and self.lrf.exists())

    def test_changed_local_content_rejected_even_with_same_name_and_size(self):
        self.audit_desktop()
        self.lrf.write_bytes(b"other")
        self.lib.scan()
        with self.assertRaisesRegex(ValueError, "заблокировано"):
            self.e.plan([self.ident], ["sd01"])
        self.assertFalse(all(f["receiptChecked"] for f in self.lib.view()["items"][0]["details"]))
        self.assertTrue(self.src.exists() and self.lrf.exists())

    def test_last_approval_expiry_change(self):
        self.audit_desktop()
        a = self.e.plan([self.ident], ["sd01"])
        self.assertEqual(len(a["last"]), 2)
        with self.assertRaises(ValueError):
            self.e.delete(a["token"], "ok")
        with self.assertRaises(ValueError):
            self.e.delete(a["token"], "УДАЛИТЬ")
        a = self.e.plan([self.ident], ["sd01"])
        self.lrf.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.e.delete(a["token"], "УДАЛИТЬ")
        self.assertTrue(self.src.exists())
        self.assertTrue(self.lrf.exists())

    def test_surviving_copy_must_match(self):
        self.job("copy")
        self.audit_desktop()
        a = self.e.plan([self.ident], ["sd01"])
        p = next(self.lib.root.rglob("*.OSV"))
        p.write_bytes(b"X" * len(self.raw))
        self.lib.scan()
        with self.assertRaises(ValueError):
            self.e.delete(a["token"], "ok")
        self.assertEqual(self.src.read_bytes(), self.raw)
        self.assertTrue(self.lrf.exists())

    def test_offline_never_protects(self):
        self.job("copy")
        self.audit_desktop()
        self.lib.find = lambda: {}
        self.lib.scan()
        self.assertEqual(self.lib.view()["items"][0]["states"]["sd01"], "offline")
        self.assertTrue(self.e.plan([self.ident], ["mac"])["last"])
        with self.assertRaises(ValueError):
            self.e.plan([self.ident], ["sd01"])

    def test_restart_pause(self):
        self.e.add("copy", [self.ident])
        j = self.e.jobs[0]
        j.update(state="running")
        self.e.persist()
        other = Engine(self.lib)
        self.assertEqual(other.jobs[0]["state"], "queued")
        tmp = other.temp / (j["id"] + "-0.part")
        tmp.write_bytes(self.src.read_bytes()[:158])
        asyncio.run(other.run(other.jobs[0]))
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)

    def test_reuse_receipts_only_after_live_confirmation(self):
        async def transfer():
            args = self.saved, self.src.name, self.f, "2024-04-24", hashlib.sha256(self.raw).hexdigest(), noop
            await self.tg.upload(*args)
            with patch("cloud.split_zip", side_effect=AssertionError("rebuilding a delivered ZIP")), patch.object(
                    self.saved,"iter_download",side_effect=AssertionError("duplicate download")):
                await self.tg.upload(*args)
                self.saved.replace(2)
                with self.assertRaises(ValueError):
                    await self.tg.upload(*args)
        asyncio.run(transfer())

    def test_partial_receipts_recheck_only_missing_part(self):
        async def transfer():
            args = self.saved, self.src.name, self.f, "2024-04-24", hashlib.sha256(self.raw).hexdigest(), noop
            await self.tg.upload(*args)
            del self.lib.data['receipts']['2']
            with patch.object(self.saved,"iter_download",wraps=self.saved.iter_download) as stream:
                await self.tg.upload(*args)
                stream.assert_called_once()
                self.assertEqual(stream.call_args.args[0].id,2)
        asyncio.run(transfer())

    def test_roundtrip_multipart(self):
        n = self.src.name
        sha = hashlib.sha256(self.raw).hexdigest()

        async def transfer():
            await self.tg.upload(self.saved, n, self.f, "2024-04-24", sha, noop)
            size = len(self.saved.messages)
            self.assertGreater(size, 4)
            await self.tg.upload(self.saved, n, self.f, "2024-04-24", sha, noop)
            self.assertEqual(size, len(self.saved.messages))
            await self.tg.sync(self.saved, noop)
            f = self.lib.rows[self.ident]["files"][n]["tg"]
            self.assertTrue(f["complete"])
            dst = self.base / n
            part = self.base / "tmp.part"
            await download(self.tg, self.saved, n, f, dst, part, noop)
            self.assertEqual(dst.read_bytes(), self.raw)
            self.assertEqual(self.src.read_bytes(), self.raw)
            self.saved.replace(2)
            with self.assertRaises(ValueError):
                await self.tg.remove(self.saved, f["parts"])
            self.assertEqual(len(self.saved.messages), size)

        asyncio.run(transfer())

    def test_legacy_zip_and_missing_parts(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(self.src.name, self.raw)
        payload = buf.getvalue()
        for i in range(0, len(payload), 80000):
            self.saved.store(self.src.name + ".zip.%03d" % (i // 80000 + 1), payload[i : i + 80000])
        asyncio.run(self.tg.sync(self.saved, noop))
        self.job("download")
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)
        del self.saved.messages[2]
        asyncio.run(self.tg.sync(self.saved, noop))
        self.assertFalse(self.lib.rows[self.ident]["files"][self.src.name]["tg"]["complete"])

    def test_short_delete_response_retains_local_receipt(self):
        async def remove():
            await self.tg.upload(self.saved,self.src.name,self.f,"2024-04-24",hashlib.sha256(self.raw).hexdigest(),noop)
            docs = self.lib.data["remote"][:]
            messages = await self.tg.fetch(self.saved,docs)
            with patch.object(self.saved,"get_messages",side_effect=[messages,[]]):
                with self.assertRaisesRegex(ValueError,"не подтвердил удаление"):
                    await self.tg.remove(self.saved,docs)
            self.assertEqual(self.lib.data["remote"],docs)
        asyncio.run(remove())

    def test_raw_telegram_and_delete(self):
        self.job("copy")
        self.job("upload")
        self.assertEqual(len(self.saved.messages), 2)
        self.assertTrue(self.src.exists())
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)
        self.lib.scan()
        a = self.e.plan([self.ident], ["tg"])
        self.e.delete(a["token"], "УДАЛИТЬ" if a["last"] else "ok")
        self.assertFalse(self.saved.messages)
        self.assertTrue(self.src.exists())

    def test_wrong_zip_never_written(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("../victim", self.raw)
        payload = buf.getvalue()
        for i in range(0, len(payload), 80000):
            self.saved.store(self.src.name + ".zip.%03d" % (i // 80000 + 1), payload[i : i + 80000])
        asyncio.run(self.tg.sync(self.saved, noop))
        with self.assertRaises(ValueError):
            self.job("download")
        self.assertFalse((self.base / "victim").exists())
        self.assertFalse(list(self.lib.root.rglob("*.OSV")))

    def test_date_groups(self):
        for day in [25, 26, 30]:
            (self.src.parent / ("DJI_202404%d080000_M.JPG" % day)).write_bytes(b"pic")
        self.lib.scan()
        self.assertEqual(len(set(self.lib.data["trips"].values())), 2)
        self.lib.change_trip(["2024-04-30"], "Осень")
        self.assertEqual(self.lib.data["trips"]["2024-04-30"], "Осень")
        with self.assertRaises(ValueError):
            self.lib.change_trip(["2024-04-30"], "../x")

    def test_corrupt_remote_detected(self):
        self.saved.bad_send = True
        self.job("copy")
        with self.assertRaises(ValueError):
            self.job("upload")
        self.assertEqual(self.src.read_bytes(), self.raw)
        self.assertTrue(self.lrf.exists())

    def test_lrf_only_is_new_and_copies_as_a_pair(self):
        work = self.base / "work.lrf"
        work.write_bytes(self.lrf.read_bytes())
        st = work.stat()
        self.lib.data["work"][str(work)] = [self.lrf.name, st.st_size, st.st_ino, st.st_mtime_ns]
        self.lib.scan()
        row = self.lib.view()["items"][0]
        self.assertTrue(row["new"])
        self.assertFalse(row["canUpload"])
        self.assertEqual(len(self.e.entries("upload", [self.ident])[0]), 0)
        self.job("copy")
        self.assertEqual(next(self.lib.root.rglob("*.LRF")).read_bytes(), b"proxy")
        self.assertEqual(work.read_bytes(), b"proxy")
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)

    def test_collect_work_without_deleting(self):
        for f in [self.src, self.lrf]:
            p = self.base / f.name
            p.write_bytes(f.read_bytes())
            st = p.stat()
            self.lib.data["work"][str(p)] = [f.name, st.st_size, st.st_ino, st.st_mtime_ns]
        self.lib.scan()
        self.assertFalse(self.lib.view()["items"][0]["new"])
        self.job("collect")
        self.assertEqual(next(self.lib.root.rglob("*.OSV")).read_bytes(), self.raw)
        self.assertEqual((self.base / self.src.name).read_bytes(), self.raw)

    def test_remote_witness_must_be_current(self):
        self.job("copy")
        self.job("upload")
        self.lib.find = lambda: {}
        self.lib.scan()
        ticket = self.e.plan([self.ident], ["mac"])
        self.assertEqual(ticket["last"], [])
        del self.saved.messages[1]
        with self.assertRaises(ValueError):
            self.e.delete(ticket["token"], "ok")
        self.assertTrue(next(self.lib.root.rglob("*.OSV")).exists())

    def test_cancelled_job_never_restarted(self):
        self.e.add("copy", [self.ident])
        j = self.e.jobs[0]
        j.update(state="running", stop="cancelled")
        self.e.persist()
        after = Engine(self.lib)
        self.assertEqual(after.jobs[0]["state"], "cancelled")

    def test_offline_resume_zip(self):
        sha = hashlib.sha256(self.raw).hexdigest()

        async def go():
            await self.tg.upload(self.saved, self.src.name, self.f, "2024-04-24", sha, noop)
            await self.tg.sync(self.saved, noop)
            f = self.lib.rows[self.ident]["files"][self.src.name]["tg"]
            tmp = self.base / "tmp.part"
            dst = self.base / "output.OSV"

            def stop(phase, at, amount):
                if at > 37000:
                    raise Stop()

            with self.assertRaises(Stop):
                await download(self.tg, self.saved, self.src.name, f, dst, tmp, stop)
            self.assertGreater(tmp.stat().st_size, 37000)
            await download(self.tg, self.saved, self.src.name, f, dst, tmp, noop)
            self.assertEqual(dst.read_bytes(), self.raw)

        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
