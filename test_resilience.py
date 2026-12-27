"""Injected disk and transport failures. Uses only synthetic, isolated data."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from storage import Library, save
from transfers import Engine, download


class EndLoop(Exception):
    pass


class Resilience(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        card = root / 'card'
        dcim = card / 'DCIM'
        dcim.mkdir(parents=True)
        self.name = 'CAM_20240501120110_0001_D.MP4'
        (dcim / self.name).write_bytes(b'original')
        (dcim / self.name).with_suffix('.LRF').write_bytes(b'proxy')
        self.lib = Library(root, root/'mac', lambda: {'sdtest':card})
        self.lib.scan()
        self.ids = list(self.lib.rows)
        self.e = Engine(self.lib)
        self.tmp = root / 'download.part'
        self.target = root / self.name
        self.raw = b'X' * 524288 + b'finish'
        self.offsets = []

    def test_import_indexes_each_copy_without_full_scan(self):
        for action in ('onmac','copy'):
            with self.subTest(action=action):
                self.e.add(action, self.ids)
                job = self.e.jobs[-1]
                with patch.object(self.lib, 'scan', wraps=self.lib.scan) as scan:
                    asyncio.run(self.e.run(job))
                    scan.assert_not_called()
                indexed = self.lib.rows
                self.lib.scan()
                self.assertEqual(indexed, self.lib.rows)
                for versions in indexed[self.ids[0]]['files'].values():
                    for loc in ('sdtest','mac'):
                        self.assertEqual(self.lib.known_sha(loc,versions[loc]), hashlib.sha256(
                            Path(versions[loc]['path']).read_bytes()).hexdigest())
                    Path(versions['mac']['path']).unlink()
                job.update(state='done')
                self.lib.scan()

    def test_bad_obsolete_seed_does_not_break_catalog(self):
        (self.root/'import.json').write_text('{')
        self.assertEqual(Library(self.root).data, self.lib.data)
        self.lib.db.write_text('{')
        with self.assertRaises(json.JSONDecodeError):
            Library(self.root)

    def test_idle_scan_skips_rewrite_but_missing_database_is_recreated(self):
        with patch("storage.os.replace", wraps=os.replace) as replace:
            self.lib.scan()
            replace.assert_not_called()
            self.lib.db.unlink()
            self.lib.scan()
            replace.assert_called_once()
            self.assertEqual(json.loads(self.lib.db.read_text()),self.lib.data)
            self.lib.data["extra"] = 1
            self.lib.scan()
            self.assertEqual(json.loads(self.lib.db.read_text())["extra"],1)

    def test_atomic_write_survives_replace_error(self):
        before = self.lib.db.read_bytes()
        listing = set(self.root.iterdir())
        with patch('storage.os.replace', side_effect=OSError('disk full')), self.assertRaises(OSError):
            save(self.lib.db, {'remote':[]})
        self.assertEqual(self.lib.db.read_bytes(), before)
        self.assertEqual(set(self.root.iterdir()), listing)

    def fetch(self, verified=False, response=None, messages=1):
        body = self.raw if response is None else response
        offsets = self.offsets

        class Source:
            async def fetch(self, client, docs):
                return list(range(messages))

            async def iter_download(self, msg, offset, request_size):
                offsets.append(offset)
                yield body[offset:]

        doc = dict(name=self.name, size=len(self.raw))
        f = dict(parts=[doc], size=len(self.raw), live=True, complete=True)
        if verified:
            f['sha'] = hashlib.sha256(self.raw).hexdigest()
        api = Source()
        return asyncio.run(download(api, api, self.name, f, self.target, self.tmp, lambda *_: None))

    def test_untrusted_prefix_never_becomes_original(self):
        for length in (524288, len(self.raw), len(self.raw)+12):
            with self.subTest(length=length):
                self.tmp.write_bytes(b'?'*length)
                self.fetch()
                self.assertEqual(self.target.read_bytes(), self.raw)
                self.assertEqual(self.offsets[-1],0)
                self.target.unlink()

    def test_verified_resume_and_corrupt_prefix_recovery(self):
        self.tmp.write_bytes(b'!'*524288)
        with self.assertRaises(ValueError):
            self.fetch(True)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.tmp.stat().st_size,0)
        self.fetch(True)
        self.assertEqual(self.offsets, [524288,0])
        self.target.unlink()
        self.tmp.write_bytes(self.raw[:524288])
        self.fetch(True)
        self.assertEqual(self.offsets[-1],524288)
        self.assertEqual(self.target.read_bytes(),self.raw)

    def test_missing_or_overlong_stream(self):
        for kw in [dict(messages=0),dict(messages=2),dict(response=b'!'),dict(response=self.raw+b'!')]:
            with self.subTest(kw=list(kw)), self.assertRaises(ValueError):
                self.fetch(**kw)
            self.assertFalse(self.target.exists())
            self.tmp.unlink(missing_ok=True)

    def test_legacy_zip_checkpoint_rejects_replacement_and_wrong_message(self):
        from transfers import download_file
        for edit in (False,True):
            docs = [dict(id=1,name=self.name+".zip.001",size=10)]
            with self.assertRaises(ConnectionError), download_file(self.tmp,docs,True) as (stream, _):
                stream.write(b"prefix")
                raise ConnectionError()
            if edit:
                self.tmp.write_bytes(b"xxxxxx")
            else:
                docs[0]["id"] = 2
            with download_file(self.tmp,docs,True) as (stream, _):
                self.assertEqual(stream.read(),b"")
            self.assertFalse(self.tmp.with_suffix(".resume").exists())

    def test_reject_linked_scratch(self):
        other = self.root/'other'
        self.tmp.symlink_to(other)
        with self.assertRaises((ValueError,OSError)):
            self.fetch()
        self.assertFalse(other.exists())
        self.tmp.unlink()
        other.write_bytes(b'private')
        os.link(other,self.tmp)
        with self.assertRaises((ValueError,OSError)):
            self.fetch()
        self.assertEqual(other.read_bytes(),b'private')

    def test_dashboard_snapshot_does_not_mutate_with_worker(self):
        self.e.add('onmac',self.ids)
        j = self.e.jobs[0]
        j.update(state="waiting",wait={"stage":"inbox","names":["old"]})
        result = self.e.view()
        j["wait"]["names"].append("new")
        self.assertEqual(result['jobs'][0]['wait']['names'],['old'])

    def test_link_install_interrupted_before_unlink(self):
        self.e.add('onmac',self.ids)
        j = self.e.jobs[0]
        ident, name, loc, _ = j["entries"][0]
        row = self.lib.rows[ident]
        target = self.lib.target(row) / name
        target.write_bytes(Path(row["files"][name][loc]["path"]).read_bytes())
        tmp = self.e.temp / (j["id"] + "-0.part")
        os.link(target,tmp)
        asyncio.run(self.e.run(j))
        self.assertFalse(tmp.exists())
        self.lib.scan()
        self.assertEqual(self.lib.known_sha("mac",self.lib.rows[ident]["files"][name]["mac"]),
                         hashlib.sha256(target.read_bytes()).hexdigest())

    def test_numeric_archive_sequence_and_invalid_zero_part(self):
        from storage import remote_groups
        def volume(i):
            return dict(name=f"{self.name}.zip.{i:03d}",day="2024-05-01",size=1 if i==1000 else 2)
        remote = next(remote_groups([volume(i) for i in range(1000,0,-1)]))[2]
        self.assertTrue(remote["complete"])
        self.assertEqual(remote["parts"][-1]["name"],volume(1000)["name"])
        self.assertFalse(next(remote_groups([volume(0)]))[2]["complete"])

    def test_one_failed_disk_does_not_hide_other_cards(self):
        import plistlib
        import storage
        import subprocess
        bad = self.root/"bad"
        (bad/"DCIM").mkdir(parents=True)
        good = self.root/"card"
        mounts = [(str(bad),1),(str(good),2)]
        with patch.object(storage,"mounts",return_value=mounts) as scan, patch.object(
                storage, "_disk_cache",{}), patch.object(storage.subprocess, "check_output",
                side_effect=[subprocess.TimeoutExpired("diskutil",18),
                    plistlib.dumps(dict(VolumeUUID="test",Internal=False)), b"invalid"]) as info:
            lib = Library(self.root,self.lib.root,storage.cards)
            lib.scan()
            self.assertEqual(len(lib.drives),1)
            self.assertIn("bad", lib.warning)
            lib.scan()
            self.assertEqual(len(lib.drives),1)
            self.assertEqual(info.call_count,3)
            scan.return_value = []
            lib.scan()
            self.assertFalse(storage._disk_cache)
            self.assertFalse(lib.drives)
            self.assertEqual(len(lib.rows),1)

    def test_mid_scan_unplug_preserves_offline_inventory(self):
        import storage
        initial = self.lib.data['offline']['sdtest']
        with patch.object(storage,'sig',side_effect=[storage.sig(next((self.root/'card'/'DCIM').iterdir())),
                                                     OSError('removed')]):
            self.lib.scan()
        self.assertEqual(self.lib.data['offline']['sdtest'],initial)
        self.assertFalse(self.lib.drives)
        for versions in self.lib.rows[self.ids[0]]['files'].values():
            self.assertTrue(versions['sdtest']['offline'])
            self.assertNotIn('path',versions['sdtest'])

    def test_startup_cleanup_only_recognizes_own_zip_names(self):
        unrelated = self.root/".upload-personal"
        unrelated.write_text("keep")
        scratch = self.root/".upload-dji-zip-xyz12345"
        scratch.write_bytes(b"partial")
        symbolic = self.root/".upload-dji-zip-xyz12346"
        symbolic.symlink_to(unrelated)
        Engine(self.lib)
        self.assertFalse(scratch.exists())
        self.assertTrue(symbolic.is_symlink())
        self.assertEqual(unrelated.read_text(),"keep")

    def test_copy_replaces_corrupt_or_oversized_temporary_data(self):
        self.e.add("copy",self.ids)
        j = self.e.jobs[0]
        for i, (_,name,loc,_) in enumerate(j["entries"]):
            (self.e.temp / (j["id"] + "-" + str(i) + ".part")).write_bytes(b"x"*(1+20*i))
        asyncio.run(self.e.run(j))
        for _, name, loc, _ in j["entries"]:
            versions = self.lib.rows[self.ids[0]]["files"][name]
            self.assertEqual(Path(versions["mac"]["path"]).read_bytes(),Path(versions[loc]["path"]).read_bytes())

    def test_receipt_transition_counts_bytes_once(self):
        from pipeline import job_progress
        doc = dict(name="clip.zip.001",file="clip",record="a",size=30)
        j = dict(entries=[["a","clip","mac",""]],weights=[["day",100]],done=[],
                 outgoing=dict(docs=[doc]))
        offsets = {doc["name"]:-1}
        self.assertEqual(job_progress(j,offsets)["meter"]["at"],0)
        offsets[doc["name"]] = 20
        self.assertEqual(job_progress(j,offsets)["meter"]["at"],20)
        j["verifiedParts"] = {"a":dict(doc,desktopVerified=True)}
        self.assertEqual(job_progress(j,offsets)["meter"]["at"],30)

    def test_failed_pause_or_clear_preserves_job_identity(self):
        ident = self.e.add("onmac",self.ids)
        job = self.e.jobs[0]
        job["state"] = "running"
        with patch("transfers.save",side_effect=OSError("full")):
            with self.assertRaises(OSError):
                self.e.control(ident,"pause")
            self.assertIs(self.e.jobs[0],job)
            self.assertNotIn("stop",job)
            self.assertTrue(self.e.view()["queueError"])
            job.update(state="done",verifiedParts={"a":{"staged":True}})
            with self.assertRaises(OSError):
                self.e.control(None,"clear")
            self.assertIs(self.e.jobs[0],job)
            self.assertNotIn("hidden",job)
        self.e.persist()
        self.assertFalse(self.e.view()["queueError"])

    def test_failed_enqueue_is_not_accepted(self):
        with patch('transfers.save',side_effect=OSError('full')), self.assertRaises(OSError):
            self.e.add('onmac',self.ids)
        self.assertFalse(self.e.jobs)

    def test_failed_cancel_preserves_work(self):
        ident = self.e.add('onmac',self.ids)
        work = self.e.temp/(ident+'-0.part')
        work.write_bytes(b'partial')
        other = self.e.temp/(ident+'-notes.txt')
        other.write_bytes(b'private')
        with patch('transfers.save',side_effect=OSError('full')), self.assertRaises(OSError):
            self.e.control(ident,'cancel')
        self.assertEqual(self.e.jobs[0]['state'],'queued')
        self.assertEqual(work.read_bytes(),b'partial')
        self.e.control(ident,'cancel')
        self.assertFalse(work.exists())
        self.assertEqual(other.read_bytes(),b'private')

    def test_worker_recovers_on_first_or_last_write_failure(self):
        for index in [0,1]:
            with self.subTest(index=index):
                e = self.e
                e.add('onmac',self.ids)
                writes = []

                def flaky(path, jobs):
                    writes.append(jobs[-1]['state'])
                    if index <= len(writes)-1 <= index+1:
                        raise OSError('no space')
                    save(path,jobs)

                with patch('transfers.save',side_effect=flaky), patch.object(e.wake,'wait',
                        side_effect=[True]*4+[EndLoop()]), patch('transfers.subprocess.Popen'), patch.object(
                        e,'run',new_callable=AsyncMock) as run, self.assertRaises(EndLoop):
                    e.loop()
                run.assert_awaited_once()
                self.assertIsNone(e.active)
                self.assertEqual(json.loads(e.file.read_text())[-1]['state'],'done')
                self.assertFalse(e.dirty)
