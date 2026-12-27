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
            patch.object(desktop, "DOWNLOADS", root / "download-root"),
            patch.object(desktop, "INBOX", self.inbox),
            patch.object(desktop, "FALLBACK", root / "other"),
            # check_day.py also starts the background transfer meter.
            patch("live_progress.offsets", return_value={}),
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

    def test_fixture_isolates_download_search_and_telegram_progress(self):
        # Record every attempted path without touching it, even if isolation regresses.
        with patch.object(desktop, "sig", side_effect=FileNotFoundError) as probe:
            self.assertIsNone(desktop.local_part(dict(name="sample.MP4", size=1)))
        parents = {call.args[0].parent for call in probe.call_args_list}
        self.assertTrue(all(p.is_relative_to(self.root) for p in parents))
        self.assertEqual(parents, {self.inbox, self.root / "other", self.root / "download-root"})

        from live_progress import offsets
        with patch("live_progress.subprocess.run", side_effect=AssertionError("live process query")):
            self.assertEqual(offsets(), {})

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

    def submit(self):
        self.e.control(self.job["id"], "submitted", self.job["wait"]["packet"])

    def audit(self):
        self.e.control(self.job["id"], "audit",
                       dict(packet=self.job["wait"]["packet"], checks=["files","groups","delivery"]))

    def test_continue_sending_before_first_delivery_retains_all_files(self):
        second = self.make(2)
        j = self.add("archive", self.first, second)
        self.run_worker("send")
        first_ticket = j["wait"]["packet"]
        self.submit()
        self.run_worker("send")
        self.assertEqual(len(self.batches),2)
        self.assertNotEqual(j["wait"]["packet"],first_ticket)
        self.assertTrue(all(p.exists() for b in self.batches for p in b))
        self.assertEqual(j["done"],[])
        self.assertFalse(self.lib.data["remote"])
        with self.assertRaises(ValueError):
            self.e.control(j["id"],"submitted",first_ticket)
        with self.assertRaises(ValueError):
            self.e.control(j["id"],"cancel")
        with self.assertRaises(ValueError):
            self.e.plan([self.first], ["sdtest"])
        self.submit()
        self.run_worker("send")
        self.assertEqual(j["wait"]["packet"],first_ticket)
        self.assertTrue(j["wait"]["submitted"])
        self.assertEqual(self.e.view()["jobs"][0]["meter"]["submitted"],2)
        self.assertEqual(self.e.view()["jobs"][0]["meter"]["copied"],4)
        self.card.rename(self.root/"detached")
        self.lib.scan()
        self.e = Engine(self.lib)
        self.job = self.e.jobs[-1]
        self.assertEqual(self.e.observed,set())
        self.audit()
        self.run_worker("send")
        self.assertEqual(len(self.batches),2)
        self.assertEqual(self.e.view()["jobs"][0]["meter"]["complete"],2)
        self.audit()
        self.run_worker()
        self.assertEqual(len(self.batches),2)
        self.assertTrue(all(f["receiptChecked"] for r in self.lib.view()["items"] for f in r["details"]))
        self.assertEqual(len(list(self.lib.root.rglob("*.MP4"))),2)
        self.assertEqual(len(list((self.root/"detached"/"DCIM").iterdir())),4)

    def test_observer_needs_every_document_and_matching_packet(self):
        j = self.add("archive",self.first)
        self.run_worker("send")
        self.submit()
        self.run_worker("send")
        names = j["wait"]["names"]
        attempted = [set(names[:-1]), set(names)]
        with patch.object(desktop,"native",side_effect=attempted):
            self.e.observe_group()
            self.assertEqual(j["state"],"waiting")
            self.assertFalse(self.lib.data["remote"])
            self.e.observe_group()
        self.assertEqual(self.e.assist[j["id"]],"tag")
        self.run_worker()
        self.assertTrue(all(f["receiptChecked"] for f in self.lib.view()["items"][0]["details"]))

    def test_submitted_packets_not_reading_offsets_control_progress(self):
        j = self.add("archive",self.first)
        self.run_worker("send")
        self.submit()
        self.run_worker("send")
        self.e.readings[j["id"]] = {n: 10**9 for n in j["wait"]["names"]}
        meter = self.e.view()["jobs"][0]["meter"]
        self.assertEqual(meter["at"],j["size"])
        self.assertEqual(meter["complete"],0)
        self.assertEqual(meter["days"]["2024-04-25"]["at"],j["size"])
        self.assertFalse(self.lib.data["remote"])
        with self.assertRaises(ValueError):
            self.e.plan([self.first],["mac"])

    def test_native_restore_targets_from_catalog_once_and_never_deletes(self):
        self.audited_upload()
        j = self.add("dayrestore", self.first)
        self.e.assist[j["id"]] = "download"
        targets = {n.name for n in self.batches[0]}
        with patch("storage.BASE",self.root), patch.object(desktop,"native",return_value=targets) as helper:
            desktop.assist(self.e,j,lambda *_: None)
            desktop.assist(self.e,j,lambda *_: None)
            helper.assert_called_once()
            self.assertEqual(set(helper.call_args.args[1]),targets)
            self.assertEqual(helper.call_args.args[0],"download")
        self.assertEqual(len(list(self.dcim.iterdir())),2)
        self.assertEqual(j["done"],[])

    def test_not_enough_space_for_both_download_and_unzip(self):
        self.audited_upload()
        j = self.add("dayrestore",self.first)
        self.e.assist[j["id"]] = "download"
        with patch("storage.BASE",self.root), patch.object(desktop,"native") as helper, patch.object(
                shutil,"disk_usage",return_value=shutil._ntuple_diskusage(0,0,pipeline.RESERVE+j["size"])):
            desktop.assist(self.e,j,lambda *_: None)
            helper.assert_not_called()
            self.assertIn("места",j["desktopNote"])
        self.assertEqual(j["done"],[])

    def test_new_sidecar_and_exported_copy(self):
        from storage import sig
        p = next(self.dcim.glob("*.MP4"))
        export = self.root / p.name
        shutil.copyfile(p,export)
        self.lib.data["exports"] = {str(export):dict(name=p.name,day="2024-04-25",sig=sig(export))}
        self.lib.scan()
        self.assertTrue(self.lib.view()["items"][0]["new"])
        download = pipeline.selection(self.e,"onmac",[self.first])[0]
        self.assertEqual([row[1] for row in download],[p.with_suffix(".LRF").name])
        upload = pipeline.selection(self.e,"archive",[self.first])[0]
        self.assertEqual([row[2] for row in upload],["export","sdtest"])
        self.add("onmac",self.first)
        self.run_worker()
        self.assertFalse(self.lib.view()["items"][0]["new"])

    def test_detach_after_staging_and_resume_large_album(self):
        with patch.object(pipeline,"LIMIT",18000):
            self.add("archive",self.first)
            self.run_worker("send")
            self.submit()
            self.card.rename(self.root/"disconnected")
            self.lib.scan()
            self.e = Engine(self.lib)
            self.job = self.e.jobs[0]
            self.run_worker("send")
            self.assertEqual([len(g) for g in self.batches],[10,2])
            self.submit()
            for _ in range(2):
                self.run_worker("send")
                self.audit()
            self.run_worker()
            self.assertEqual(len(self.job["done"]),2)
            self.assertTrue(all(d["receiptChecked"] for d in self.lib.view()["items"][0]["details"]))

    def test_modified_staged_original_cannot_replace_card(self):
        with patch.object(pipeline,"LIMIT",18000):
            self.add("archive",self.first)
            self.run_worker("send")
            self.submit()
            self.card.rename(self.root/"disconnected")
            next(self.lib.root.rglob("*.MP4")).write_bytes(b"modified")
            self.lib.scan()
            with self.assertRaises(ValueError):
                asyncio.run(self.e.run(self.job))
            self.assertEqual(len(self.batches),1)

    def test_failed_staging_copy_can_be_retried(self):
        j = self.add("archive",self.first)
        def interrupted(source, dest):
            dest.write_bytes(b"short")
            raise OSError("no space")
        with patch.object(shutil, "copyfile", side_effect=interrupted), self.assertRaises(OSError):
            asyncio.run(self.e.run(j))
        self.assertFalse(self.batches)
        self.assertFalse(list(pipeline.desk_folder(self.e,j).glob("*.LRF")))
        self.run_worker("send")
        self.assertEqual(len(self.batches),1)

    def test_failed_audit_write_restores_waiting_packet(self):
        j = self.add("archive", self.first)
        self.run_worker("send")
        packet = j["wait"]["packet"]
        self.e.observed.add(packet)
        with patch("transfers.save", side_effect=OSError("full")), self.assertRaises(OSError):
            self.audit()
        self.assertEqual(j["state"], "waiting")
        self.assertIn(packet, self.e.observed)
        self.assertNotIn("ack", j["outgoing"])
        self.assertTrue(all(p.exists() for p in self.batches[0]))

    def test_idle_probe_must_succeed_before_audit(self):
        self.add("archive",self.first)
        self.run_worker("send")
        with patch.object(pipeline.subprocess, "run") as probe:
            probe.return_value.stdout = b""
            probe.return_value.stderr = b"probe failed"
            probe.return_value.returncode = 1
            with self.assertRaises(ValueError):
                self.audit()
        self.assertEqual(self.job["state"],"waiting")

    def test_many_volumes_can_be_queued_without_duplication(self):
        with patch.object(pipeline,"LIMIT",18000):
            j=self.add("archive",self.first)
            self.run_worker("send")
            self.submit()
            self.run_worker("send")
            self.assertEqual([len(g) for g in self.batches],[10,2])
            self.assertEqual(len(set(p.name for g in self.batches for p in g)),12)
            self.submit()
            self.run_worker("send")
            self.audit()
            self.run_worker("send")
            self.audit()
            self.run_worker()
            self.assertEqual(len(self.batches),2)
            self.assertEqual(len(j["done"]),2)

    def test_portable_index_contains_no_authority_or_paths(self):
        self.audited_upload()
        data = desktop.inventory(self.lib)
        self.assertTrue(data["files"])
        self.assertTrue(all(set(d) == {"name","day","size"} for d in data["files"]))
        unchanged = self.lib.data["remote"][:]
        self.assertEqual(desktop.import_inventory(self.e,data["files"]),{"added":0})
        self.assertEqual(unchanged,self.lib.data["remote"])
        extra = dict(name="CAM_20240424123000_0042_D.OSV",day="2024-04-24",size=200)
        for invalid in (dict(extra, desktopAuditedAt=1234), dict(extra,name="../secret.MP4"),
                        dict(extra,size=-1), dict(extra,name="clip.MOV"),dict(extra,size=201)):
            with self.assertRaises(ValueError):
                desktop.import_inventory(self.e,[extra,invalid])
            self.assertEqual(unchanged,self.lib.data["remote"])
        self.assertEqual(desktop.import_inventory(self.e,[extra]),{"added":1})
        remote = next(r for r in self.lib.view()["items"] if r["day"]=="2024-04-24")
        self.assertFalse(remote["details"][0]["receiptChecked"])
        with self.assertRaises(ValueError):
            self.e.plan([remote["id"]],["tg"],desktop_receipt=True)

    def test_plan_survives_only_reordering_of_indexed_copies(self):
        self.audited_upload()
        files = self.lib.rows[self.first]["files"]
        before = self.e.deletion([self.first], ["tg"], desktop_receipt=True)
        for n, variants in list(files.items()):
            files[n] = dict(reversed(list(variants.items())))
        self.lib.rows[self.first]["files"] = dict(reversed(list(files.items())))
        after = self.e.deletion([self.first], ["tg"], desktop_receipt=True)
        self.assertEqual(before[:2],after[:2])
        self.assertEqual(before[3:],after[3:])

    def test_desktop_report_requires_distinct_confirmation_and_only_retires_receipts(self):
        self.audited_upload()
        with self.assertRaises(ValueError):
            self.e.plan([self.first],["tg","mac"],desktop_receipt=True)
        with self.assertRaises(ValueError):
            self.e.plan([self.first],["tg"])
        report = self.e.plan([self.first],["tg"],desktop_receipt=True)
        self.assertTrue(report["desktopReceipt"])
        self.assertFalse(report["last"])
        with self.assertRaises(ValueError):
            self.e.delete(report["token"],"ok")
        self.assertTrue(self.lib.data["remote"])
        ticket = self.e.plan([self.first], ["tg"],desktop_receipt=True)
        with patch.object(self.e.tg,"remove",side_effect=AssertionError("no client access")):
            self.e.delete(ticket["token"],"desktop-removed:ok")
        self.assertTrue(self.e.removal["desktopReceipt"])
        self.assertEqual(self.e.removal["removed"],2)
        self.assertFalse(self.lib.data["remote"])
        self.assertEqual(len(list(self.dcim.iterdir())),2)
        self.assertEqual(len([p for p in self.lib.root.rglob("*") if p.is_file()]),2)

    def test_last_desktop_copy_requires_word(self):
        self.audited_upload()
        ticket = self.e.plan([self.first], ["mac","sdtest"])
        self.e.delete(ticket["token"],"УДАЛИТЬ")
        ticket = self.e.plan([self.first], ["tg"],desktop_receipt=True)
        self.assertEqual(len(ticket["last"]),2)
        with self.assertRaises(ValueError):
            self.e.delete(ticket["token"],"desktop-removed:ok")
        self.assertTrue(self.lib.data["remote"])

    def test_first_day_first_and_no_orphan_sidecar_when_eleven_documents(self):
        second = self.make(2)
        with patch.object(pipeline,"LIMIT",20000):
            j=self.add("archive",second,self.first)
            self.run_worker("send")
            self.assertEqual(j["outgoing"]["docs"][0]["record"],self.first)
            self.submit()
            self.run_worker("send")
            self.assertEqual([len(p) for p in self.batches],[9,2])
            self.assertTrue(self.batches[-1][-1].name.endswith(".LRF"))
