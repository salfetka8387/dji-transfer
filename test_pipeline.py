"""Integration tests with a synthetic camera, a disposable Mac folder and mocked Telegram Desktop."""

import asyncio
import io
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import desktop
import pipeline
from storage import Library
from transfers import Engine


class PipelineTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = root = Path(d.name).resolve()
        self.card = root / "camera"
        self.dcim = self.card / "DCIM"
        self.dcim.mkdir(parents=True)
        self.inbox = root / "downloads"
        self.inbox.mkdir()
        self.lib = Library(root, root / "DJI", lambda: {"sdtest": self.card} if self.card.exists() else {})
        self.e = Engine(self.lib)
        self.batches = []
        for t in (
            patch.object(desktop, "INBOX", self.inbox),
            patch.object(desktop, "FALLBACK", root / "other"),
            patch.object(
                desktop, "request_send", side_effect=lambda paths: self.batches.append(list(paths))
            ),
            patch.object(pipeline, "LIMIT", 60000),
        ):
            t.start()
            self.addCleanup(t.stop)
        self.first = self.make(1)

    def make(self, i):
        p = self.dcim / f"CAM_20240425125000_{i:04}_D.MP4"
        p.write_bytes(os.urandom(190013))
        p.with_suffix(".LRF").write_bytes(os.urandom(4500))
        self.lib.scan()
        return next(r["id"] for r in self.lib.view()["items"] if r["name"] == p.name)

    def add(self, act, *keys):
        self.e.add(act, keys)
        self.job = self.e.jobs[-1]
        return self.job

    def run_worker(self, expect="done"):
        j = self.job
        self.assertEqual(j["state"], "queued")
        try:
            asyncio.run(self.e.run(j))
            j.update(state="done")
            self.e.cleanup(j)
            self.assertEqual(expect, "done")
        except desktop.Waiting as wait:
            j.update(state="waiting", wait=wait.data)
            self.assertEqual(wait.data["stage"], expect)
        self.e.persist()

    def ack(self):
        j = self.job
        self.e.control(j["id"], "ack", j["wait"]["packet"])

    def test_album_per_recording(self):
        second = self.make(2)
        j = self.add("archive", self.first, second)
        for ref in (self.first, second):
            self.run_worker("send")
            self.assertTrue(j["wait"]["groupItems"])
            docs = j["outgoing"]["docs"]
            self.assertEqual({d["record"] for d in docs}, {ref})
            self.assertEqual(set(j["wait"]["names"]), {p.name for p in self.batches[-1]})
            self.assertEqual(sum(d["name"].endswith(".LRF") for d in docs), 1)
            self.assertEqual(sum(".zip." in d["name"] for d in docs), 4)
            self.ack()
        self.run_worker()
        self.assertEqual(len(self.batches), 2)

    def test_mixed_recordings_rejected_before_desktop(self):
        with self.assertRaises(ValueError):
            pipeline.handoff(self.e, {}, [{"record":"a"}, {"record":"b"}])
        self.assertFalse(self.batches)

    def independent_receipt(self):
        for path in self.batches[-1]:
            shutil.copyfile(path, self.inbox / path.name)
        self.e.control(self.job["id"], "resume")

    def test_confirmation_alone_cannot_enable_space_cleanup(self):
        j = self.add("archive", self.first, self.make(2))
        self.run_worker("send")
        self.ack()
        with patch.object(shutil, "disk_usage", return_value=shutil._ntuple_diskusage(0, 0, pipeline.RESERVE)):
            self.run_worker("space")
        self.assertFalse(j["wait"]["cleanup"])
        with self.assertRaises(ValueError):
            pipeline.confirm_cleanup(self.e, j["id"])
        with self.assertRaisesRegex(ValueError, "сверку"):
            self.e.plan([self.first], ["mac"])

    def test_confirm_then_free_space_without_touching_camera(self):
        second = self.make(2)
        j = self.add("archive", self.first, second)
        self.run_worker("send")
        self.assertNotIn("tg", self.lib.rows[self.first]["files"][j["entries"][0][1]])
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)
        self.assertEqual(len(self.batches[0]), 5)
        with self.assertRaises(ValueError):
            self.e.control(j["id"], "ack", "another-packet")
        self.e = Engine(self.lib)
        self.job = j = self.e.jobs[-1]
        self.assertEqual(j["state"], "waiting")
        self.independent_receipt()
        with patch.object(
            shutil, "disk_usage", return_value=shutil._ntuple_diskusage(0, 0, pipeline.RESERVE + 100000)
        ):
            self.run_worker("space")
        self.assertEqual(j["wait"]["cleanup"], [self.first])
        ticket = pipeline.confirm_cleanup(self.e, j["id"])
        self.assertEqual([d["loc"] for d in ticket["detail"]], ["mac", "mac"])
        self.assertFalse(ticket["last"])
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)
        self.assertEqual(len(self.batches), 1)
        self.assertEqual(
            next(r["states"]["tg"] for r in self.lib.view()["items"] if r["id"] == self.first), "verified"
        )
        self.e.delete(ticket["token"], "ok")
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 0)
        self.assertEqual(len(list(self.dcim.glob("*"))), 4)
        with self.assertRaises(ValueError):
            self.e.delete(ticket["token"], "ok")
        self.assertEqual(j["state"], "queued")
        self.run_worker("send")
        self.assertEqual(len(self.batches), 2)
        self.ack()
        self.run_worker()
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)
        self.assertEqual(len(list(self.dcim.glob("*"))), 4)
        self.assertEqual(len(j["done"]), 4)
        with self.assertRaises(ValueError):
            self.add("archive", self.first, second)

    def test_receipt_round_trip_missing_part_auto_resume(self):
        j = self.add("archive", self.first)
        self.run_worker("send")
        paths = self.batches[-1]
        source = next(self.dcim.glob("*.MP4"))
        media = source.read_bytes()
        parts = sorted([p for p in paths if ".zip." in p.name])
        with zipfile.ZipFile(io.BytesIO(b"".join(p.read_bytes() for p in parts))) as z:
            self.assertEqual(z.read(source.name), media)
        self.e.control(j["id"], "resume")
        self.run_worker("send")
        self.assertEqual(len(self.batches), 1)
        for p in paths:
            shutil.copyfile(p, self.inbox / p.name)
        self.e.control(j["id"], "resume")
        self.run_worker()
        self.assertEqual(self.lib.view()["items"][0]["states"]["tg"], "verified")
        self.card.rename(self.root / "unplugged")
        self.lib.root.rename(self.root / "simulated_offline")
        self.lib.scan()
        last = self.inbox / parts[-1].name
        last.rename(self.root / "partial")
        j = self.add("onmac", self.first)
        self.run_worker("inbox")
        self.assertEqual(j["wait"]["names"], [last.name])
        self.e.inbox_ready()
        self.assertEqual(j["state"], "waiting")
        (self.root / "partial").rename(last)
        self.e.inbox_ready()
        self.run_worker()
        self.assertEqual(next(self.lib.root.rglob("*.MP4")).read_bytes(), media)
        self.assertEqual(
            next(self.lib.root.rglob("*.LRF")).read_bytes(),
            (self.inbox / source.with_suffix(".LRF").name).read_bytes(),
        )
        self.assertTrue(last.exists())

    def test_no_space_for_first_wait_no_cleanup(self):
        j = self.add("archive", self.first)
        with patch.object(
            shutil, "disk_usage", return_value=shutil._ntuple_diskusage(0, 0, pipeline.RESERVE + 1)
        ):
            self.run_worker("space")
        self.assertEqual(j["wait"]["cleanup"], [])
        with self.assertRaises(ValueError):
            pipeline.confirm_cleanup(self.e, j["id"])
        self.assertFalse(self.batches)
        self.assertFalse([p for p in self.lib.root.rglob("*") if p.is_file()])

    def test_preexisting_copies_never_offered(self):
        self.add("onmac", self.first)
        self.run_worker()
        second = self.make(2)
        j = self.add("archive", self.first, second)
        self.run_worker("send")
        self.ack()
        with patch.object(
            shutil, "disk_usage", return_value=shutil._ntuple_diskusage(0, 0, pipeline.RESERVE + 100000)
        ):
            self.run_worker("space")
        self.assertEqual(j["wait"]["cleanup"], [])
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)

    def test_bad_receipt_cannot_advance(self):
        j = self.add("archive", self.first)
        self.run_worker("send")
        part = self.batches[0][0]
        (self.inbox / part.name).write_bytes(os.urandom(part.stat().st_size))
        self.e.control(j["id"], "resume")
        with self.assertRaisesRegex(ValueError, "отличается"):
            asyncio.run(self.e.run(j))
        self.assertFalse(j["done"])
        self.assertFalse(self.lib.data["remote"])
        self.assertTrue(part.exists())
        self.assertTrue(next(self.lib.root.rglob("*.MP4")).is_file())

    def test_split_in_several_batches(self):
        self.add("archive", self.first)
        with patch.object(pipeline, "LIMIT", 16000):
            self.run_worker("send")
            first = [p.read_bytes() for p in self.batches[-1]]
            self.ack()
            self.run_worker("send")
            self.assertEqual(len(self.batches), 2)
            self.assertEqual(len(first), 10)
            tail = [p.read_bytes() for p in self.batches[-1] if ".zip." in p.name]
            self.ack()
            self.run_worker()
        src = next(self.dcim.glob("*.MP4"))
        with zipfile.ZipFile(io.BytesIO(b"".join(first + tail))) as z:
            self.assertEqual(z.read(src.name), src.read_bytes())

    def test_camera_unplugged_after_confirmation(self):
        second = self.make(2)
        j = self.add("archive", self.first, second)
        self.run_worker("send")
        self.independent_receipt()
        with patch.object(
            shutil, "disk_usage", return_value=shutil._ntuple_diskusage(0, 0, pipeline.RESERVE + 100000)
        ):
            self.run_worker("space")
        ticket = pipeline.confirm_cleanup(self.e, j["id"])
        self.card.rename(self.root / "unplugged")
        with self.assertRaises(ValueError):
            self.e.delete(ticket["token"], "ok")
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)

    def test_download_still_open(self):
        p = next(self.dcim.glob("*.MP4"))
        with (self.inbox / p.name).open("wb") as f:
            f.write(p.read_bytes())
            f.flush()
            self.assertFalse(desktop.local_part(dict(name=p.name, size=f.tell())))
        self.assertTrue(desktop.local_part(dict(name=p.name, size=p.stat().st_size)))

    def test_cancel_outbox_leaves_unrelated_files(self):
        j = self.add("archive", self.first)
        self.run_worker("send")
        out = self.batches[-1][0].parent
        unrelated = out / "user-content"
        unrelated.write_bytes(b"keep")
        self.e.control(j["id"], "cancel")
        self.assertEqual(list(out.iterdir()), [unrelated])
        self.assertEqual(len(list(self.dcim.glob("*"))), 2)
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 2)

    def test_day_restore_uses_saved_messages_even_with_card_and_original(self):
        target = self.root/'DownloadRoot'
        target.mkdir()
        with patch.object(desktop, 'DOWNLOADS', target, create=True):
            self.add('archive',self.first)
            self.run_worker('send')
            clips = self.batches[0]
            data = {part.name:part.read_bytes() for part in clips}
            self.ack()
            self.run_worker()
            for part in clips[:-1]:
                (target/part.name).write_bytes(data[part.name])
            j = self.add('dayrestore',self.first)
            self.assertEqual({entry[2] for entry in j['entries']},{'tg'})
            self.run_worker('inbox')
            self.assertIn(clips[-1].name,j['wait']['names'])
            (target/clips[-1].name).write_bytes(data[clips[-1].name])
            self.e.inbox_ready()
            self.run_worker()
            out = target/'DJI'/'2024-04-25'
            self.assertEqual(set(p.name for p in out.iterdir()),set(p.name for p in self.dcim.iterdir()))
            for p in self.dcim.iterdir():
                self.assertEqual(p.read_bytes(),(out/p.name).read_bytes())
            self.assertTrue(all((target/p.name).exists() for p in clips))
            self.assertEqual(self.lib.view()['items'][0]['states']['export'],'yes')
            self.assertTrue(self.lib.view()['items'][0]['states']['mac'])
            updated = next(out.glob('*.MP4'))
            updated.write_bytes(b'local edit')
            self.lib.scan()
            self.add('dayrestore',self.first)
            with self.assertRaises(ValueError):
                self.run_worker()
            self.assertEqual(updated.read_bytes(),b'local edit')

    def test_no_telegram_day_restore_from_a_camera(self):
        with self.assertRaises(ValueError):
            self.add('dayrestore',self.first)

    def test_day_watches_all_recordings_and_restores_in_arrival_order(self):
        # Simulate two complete Telegram groups. Neither has arrived on this Mac yet.
        second = self.make(2)
        packets = []
        self.add("archive", self.first, second)
        for _ in range(2):
            self.run_worker("send")
            packets.append({p.name: p.read_bytes() for p in self.batches[-1]})
            self.ack()
        self.run_worker()
        with patch.object(desktop, "DOWNLOADS", self.inbox):
            j = self.add("dayrestore", self.first, second)
            self.run_worker("inbox")
            self.assertEqual(set(j["wait"]["names"]), set(packets[0]) | set(packets[1]))
            output = self.inbox / "DJI" / "2024-04-25"
            # A partly written volume and missing parts cannot unblock this recording.
            first_part = next(iter(packets[0]))
            (self.inbox / first_part).write_bytes(packets[0][first_part][:-1])
            for name, data in reversed(list(packets[1].items())[1:]):
                (self.inbox / name).write_bytes(data)
            self.e.inbox_ready()
            self.assertEqual(j["state"], "waiting")
            self.assertEqual(len(j["wait"]["names"]), len(packets[0]) + 1)
            self.assertFalse(output.exists())
            # Resume after a worker restart with the later clip ready first.
            self.e = Engine(self.lib)
            self.job = j = self.e.jobs[-1]
            for name, data in packets[1].items():
                (self.inbox / name).write_bytes(data)
            self.e.inbox_ready()
            self.run_worker("inbox")
            self.assertEqual(self.e.view()["jobs"][0]["restored"], 2)
            self.assertEqual(set(j["wait"]["names"]), set(packets[0]))
            self.assertEqual({p.name for p in output.iterdir()},
                             {p.name for p in self.dcim.glob("*_0002_*")})
            for name, data in packets[0].items():
                (self.inbox / name).write_bytes(data)
            self.e.inbox_ready()
            self.run_worker()
            self.assertEqual(self.e.view()["jobs"][0]["restored"], 4)
            self.assertEqual(len(set(j["done"])), 4)
            for p in self.dcim.iterdir():
                self.assertEqual(p.read_bytes(), (output / p.name).read_bytes())

    def audited_upload(self):
        j = self.add("archive", self.first)
        self.run_worker("send")
        packet = j["wait"]["packet"]
        checks = ["files", "groups", "delivery"]
        with self.assertRaises(ValueError):
            self.e.control(j["id"], "audit", dict(packet=packet, checks=checks[:2]))
        with self.assertRaises(ValueError):
            self.e.control(j["id"], "audit", dict(packet="expired", checks=checks))
        self.assertEqual(j["state"], "waiting")
        self.e.control(j["id"], "audit", dict(packet=packet, checks=checks))
        self.run_worker()
        self.assertTrue(all(f["receiptChecked"] for f in self.lib.view()["items"][0]["details"]))

    def test_audit_is_bound_at_upload_no_media_reads_on_delete(self):
        self.audited_upload()
        self.assertTrue(all(d["desktopAuditedAt"] for d in self.lib.data["remote"]))
        # A fresh app must reuse the proof, including that of the camera original.
        lib = Library(self.root, self.root / "DJI", lambda: {"sdtest": self.card})
        engine = Engine(lib)
        lib.scan()
        with patch("transfers.digest", side_effect=AssertionError("unexpected content scan")):
            ticket = engine.plan([self.first], ["mac"])
            self.assertFalse(ticket["last"])
            engine.delete(ticket["token"], "ok")
        self.assertEqual(len(list(self.dcim.iterdir())), 2)
        self.assertFalse(list(lib.root.rglob("*.MP4")))
        self.assertEqual(engine.view()["removal"]["removed"], 2)
        with self.assertRaises(ValueError):
            engine.dismiss_removal("stale")
        engine.dismiss_removal(engine.view()["removal"]["id"])
        self.assertIsNone(engine.view()["removal"])

    def test_partial_failure_reports_actual_progress_and_never_replays(self):
        self.audited_upload()
        ticket = self.e.plan([self.first], ["mac"])
        unlink = os.unlink
        calls = []

        def fail_second(path, *args, **kwargs):
            if kwargs.get("dir_fd") is not None:
                calls.append(path)
                if len(calls) == 2:
                    raise PermissionError("simulated failure")
            return unlink(path, *args, **kwargs)

        with patch("transfers.os.unlink", side_effect=fail_second), self.assertRaises(PermissionError):
            self.e.delete(ticket["token"], "ok")
        status = self.e.view()["removal"]
        self.assertEqual((status["state"], status["removed"], status["total"]), ("error", 1, 2))
        self.assertFalse(self.e.deleting)
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]), 1)
        other = Engine(self.lib)
        self.assertIsNone(other.view()["removal"])
        with self.assertRaises(ValueError):
            other.delete(ticket["token"], "ok")

    def test_stale_metadata_or_missing_proof_keeps_original(self):
        self.audited_upload()
        ticket = self.e.plan([self.first], ["sdtest"])
        self.lib.data["copyProofs"].clear()
        with self.assertRaises(ValueError):
            self.e.delete(ticket["token"], "ok")
        self.assertEqual(self.e.view()["removal"]["removed"], 0)
        self.assertEqual(len(list(self.dcim.iterdir())), 2)
