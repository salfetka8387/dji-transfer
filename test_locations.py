"""Only throwaway staged links are used in the deletion tests."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from storage import Library, save, sig
from transfers import Engine


class LocationTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        self.lib = Library(self.base,self.base/'movies',lambda:{})
        self.engine = Engine(self.lib)
        self.root = self.engine.temp/'example'
        self.root.mkdir()
        self.paths = []
        self.name = 'CAM_20240425125000_0001_D.MP4'
        for group in ['pair1','send1']:
            folder = self.root/group
            folder.mkdir()
            self.paths.append(folder/self.name)
        self.paths[0].write_bytes(b'example')
        os.link(*self.paths)
        sha = hashlib.sha256(b'example').hexdigest()
        self.doc = dict(name=self.name,day='2024-04-25',size=7,original=7,index=1,last=True,
                        sha=sha,partsha=sha,staged=['example','pair1'],desktopConfirmed=True,
                        desktopAuditedAt=1)
        self.lib.data['remote'] = [self.doc]
        self.lib.scan()
        self.ident = next(iter(self.lib.rows))
        save(self.base/'ordered-progress.json',dict(job='a',folder='example',journal='done.json'))
        save(self.root/'done.json',dict(job='a',status='done',confirmed=[self.name],
             batches=[dict(group='local',state='confirmed',names=[]),dict(group='send1',state='confirmed',names=[self.name])]))
        save(self.root/'send1.json',[dict(name=self.name,group='pair1',stamp=sig(self.paths[0]))])
        self.other = self.root/'send1'/'unrelated'
        self.other.write_bytes(b'keep')
        self.engine.jobs=[dict(id='a',state='done',entries=[])]
    def plan(self):
        return self.engine.plan([self.ident],['staged'])

    def test_preview_and_confirmation(self):
        ticket = self.plan()
        self.assertEqual(ticket['last'],[self.name])
        self.assertEqual(len(ticket['detail']),1)
        self.assertTrue(all(p.exists() for p in self.paths))
        with self.assertRaises(ValueError):
            self.engine.delete(ticket['token'],'ok')
        self.assertTrue(all(p.exists() for p in self.paths))
        ticket = self.plan()
        self.engine.delete(ticket['token'],'УДАЛИТЬ')
        self.assertFalse(any(p.exists() for p in self.paths))
        self.assertEqual(self.other.read_bytes(),b'keep')
        self.assertEqual(self.lib.data['remote'],[self.doc])
        with self.assertRaises(ValueError):
            self.engine.delete(ticket['token'],'УДАЛИТЬ')
    def test_changed_content_cancels_removal(self):
        ticket = self.plan()
        self.paths[0].write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.engine.delete(ticket['token'],'УДАЛИТЬ')
        self.assertTrue(all(p.exists() for p in self.paths))
    def test_no_mixed_locations_or_busy_queues(self):
        with self.assertRaises(ValueError):
            self.engine.plan([self.ident],['staged','tg'])
        self.engine.jobs[0]['state']='waiting'
        with self.assertRaises(ValueError):
            self.plan()
    def test_unchecked_delivery_is_not_an_audit(self):
        self.assertTrue(self.lib.view()['items'][0]['details'][0]['receiptChecked'])
        self.doc.pop('desktopAuditedAt')
        self.lib.scan()
        self.assertFalse(self.lib.view()['items'][0]['details'][0]['receiptChecked'])
        with self.assertRaises(ValueError):
            self.plan()

    def test_closing_completed_jobs_does_not_hide_staged_files(self):
        self.engine.jobs[0].update(action='archive',verifiedParts={'media':self.doc})
        self.engine.control(None,'clear')
        self.assertEqual(len(self.plan()['detail']),1)
        self.assertTrue(self.engine.view()['jobs'][0]['hidden'])

    def test_connected_survivor_is_rechecked_before_removing_either_link(self):
        self.lib.root.mkdir(exist_ok=True)
        saved=self.lib.root/self.name
        saved.write_bytes(b'another')
        self.lib.scan()
        plan=self.plan()
        self.assertEqual(plan['last'],[])
        with self.assertRaises(ValueError):
            self.engine.delete(plan['token'],'ok')
        self.assertTrue(all(p.exists() for p in self.paths))
        self.assertEqual(saved.read_bytes(),b'another')
