"""Synthetic offsets, spool and receipts. No running Telegram or camera required."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from live_progress import offsets, Rate, Tracker, Monitor
from storage import save

class LiveTest(TestCase):
    def test_lsof(self):
        with patch('live_progress.subprocess.run', return_value=SimpleNamespace(
                stdout='f4\no0x3000\nn/a\nf6\no0t250\nn/b\nf7\nn/c\n')):
            self.assertEqual(offsets(), {'/a':12288, '/b':250})

    def test_invalid_offset_does_not_poison_next_document(self):
        with patch('live_progress.subprocess.run', return_value=SimpleNamespace(
                stdout='f1\no0tinvalid\nn/a\nf2\no0t300\nn/b\n')):
            self.assertEqual(offsets(), {'/b':300})

    def test_clock_rollback_resets_speed(self):
        rate = Rate()
        rate.update(100, 0)
        rate.update(120, 100)
        self.assertEqual(rate.update(90, 110), (0,0))
        self.assertEqual(list(rate.history), [(90,110)])

    def test_intervals(self):
        rate = Rate()
        self.assertEqual(rate.update(0, 0), (0, 0))
        self.assertEqual(rate.update(15, 15), (1, 0))
        self.assertEqual(rate.update(60, 60), (1, 1))
        self.assertEqual(rate.update(121, 60), (0, 0))
        self.assertEqual(rate.update(130, 1), (0, 0))
        self.assertEqual(rate.update(400, 30), (0, 0))

    def test_progress(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'send19').mkdir()
            (p/'pair19').mkdir()
            n='CAM_19.OSV'
            lrf='CAM_19.LRF'
            names=[lrf, n+'.zip.001',n+'.zip.002']
            b=dict(group='send19', names=names)
            cfg=dict(job='test',names=[lrf,n],initial=[],order=[lrf,n],
                 stage={lrf:'pair19',n:'pair19'},parts={n:2,lrf:1})
            tracker=Tracker(p,cfg)
            s=dict(status='active',job='test',card='/camera',entries=[
                dict(n=f,record='r',size=k,day='2024-04-26') for f,k in [(lrf,10),(n,90)]],
                confirmed=[],batches=[])
            r=tracker.snapshot(s,{'/camera/'+n:60},{},0)
            self.assertEqual((r['mac']['at'], r['telegram']['at'],r['records']['r']['state']),(70,0,'copying'))
            (p/'pair19.json').touch()
            save(p/'send19.json',[dict(name=f,group='pair19',stamp=[1,i,k])
                     for i,(f,k) in enumerate(zip(names,[10,60,50]))])
            s['batches']=[b]
            link=p/'pair19'/names[-1]
            link.touch()
            os.link(link,p/'send19'/names[-1])
            r=tracker.snapshot(s,{}, {str(link):15},10)
            self.assertEqual((r['mac']['at'],r['telegram']['at'],r['confirmed'],r['pending']),(100,79,0,3))
            self.assertEqual(tracker.snapshot(s,{}, {},15)['telegram']['at'],79)
            s['confirmed']=names[:2]
            r=tracker.snapshot(s,{}, {str(link):50},20)
            self.assertEqual((r['telegram']['at'],r['confirmed'],r['delivered'],r['finished']),(100,70,0,False))
            self.assertEqual(r['records']['r']['state'],'checking')
            s['confirmed']=names
            r=tracker.snapshot(s,{}, {},30)
            self.assertEqual((r['confirmed'],r['delivered'],r['finished']),(100,1,True))
            self.assertEqual(r['records']['r']['state'],'received')
            mon=Monitor(p);mon.data=r
            other={'id':'other','state':'waiting','wait':{'stage':'ordered'}}
            target={'id':'test','state':'done'}
            mon.attach([target,other])
            self.assertNotIn('live',other)
            self.assertTrue(target['live']['stale'])

    def test_queue_reading_is_distinct_from_receipts(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=dict(job='j', names=[], initial=[], order=[], stage={}, parts={})
            s=dict(status='active', job='j', card='/camera', entries=[], confirmed=[], batches=[])
            for i in range(4):
                album='send'+str(31+i)
                names=[str(i)+ext for ext in ('.LRF','.MP4')]
                s['batches'].append(dict(group=album, names=names))
                for n,sz in zip(names,[5,95]):
                    s['entries'].append(dict(n=n, size=sz, day='26' if not i else '27', record=str(i)))
                    cfg['parts'][n]=1
                    cfg['names'].append(n)
                    cfg['initial'].append(n)
                save(root/(album+'.json'),[dict(name=n,stamp=[1,2,k]) for n,k in zip(names,[5,95])])
            s['confirmed']=cfg['names'][:2]
            t=Tracker(root,cfg)
            current={str(root/'send33'/'2.MP4'):51}
            a=t.snapshot(s,{},current,1000)
            self.assertEqual((a['sent'],a['delivered'],a['telegram']['at'],a['telegram']['left']),(2,1,256,144))
            self.assertEqual([d['left'] for d in a['daily']],[0,144])
            self.assertEqual([d['sent'] for d in a['daily']],[1,1])
            self.assertEqual(a['records']['1']['state'],'checking')
            self.assertEqual(a['records']['2']['state'],'sending')
            self.assertEqual(a['records']['3']['state'],'queued')
            b=t.snapshot(s,{}, {},1005)
            self.assertEqual(b['daily'],a['daily'])
            s['confirmed']=cfg['names'][:4]
            c=t.snapshot(s,{},current,1010)
            self.assertEqual(c['sent'],c['delivered'])
            self.assertEqual(c['telegram']['left'],144)
            self.assertEqual(c['received']+c['pendingSend']+c['waitingCheck'],c['documents'])
            s['confirmed']=cfg['names']
            d=t.snapshot(s,{}, {},1020)
            self.assertEqual((d['sent'],d['delivered'],d['telegram']['left']),(4,4,0))

    def test_staging_locations_and_partial_receipts(self):
        """Count member files, not hardlinks or individual volumes."""
        from storage import sig
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            movie, lrf = 'A.OSV', 'A.LRF'
            names = [lrf, movie+'.zip.001', movie+'.zip.002']
            cfg = dict(job='test', names=[movie,lrf], initial=[movie,lrf],
                       order=[], stage={}, parts={movie:2,lrf:1})
            session = dict(job='test', status='active', entries=[
                dict(n=movie,size=10,day='01',record='a'),
                dict(n=lrf,size=2,day='01',record='a')],
                batches=[dict(group='send1',names=names)], confirmed=names[:2])
            a,b = root/'send1',root/'pair1'
            a.mkdir()
            b.mkdir()
            for name,size in zip(names,[2,6,5]):
                (a/name).write_bytes(b'x'*size)
                os.link(a/name,b/name)
            save(root/'send1.json',[dict(name=n,group='pair1',stamp=sig(a/n)) for n in names])
            tracker = Tracker(root,cfg)
            def view():
                return tracker.snapshot(session,{}, {},1)['records']['a']
            self.assertEqual(view()['localFiles'],{movie:'zip',lrf:'raw'})
            self.assertEqual(view()['receivedFiles'],[lrf])
            (a/names[-1]).unlink()
            self.assertEqual(view()['localFiles'][movie],'zip')
            (b/names[-1]).write_bytes(b'truncated')
            self.assertEqual(view()['localFiles'],{lrf:'raw'})
            session.update(confirmed=names,status='done')
            self.assertEqual(set(view()['receivedFiles']),{movie,lrf})
            (a/lrf).unlink()
            (b/lrf).unlink()
            self.assertFalse(view()['localFiles'])

    def test_restart_snapshot_and_offline_camera(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            root=base/'scratch'/'demo'
            root.mkdir(parents=True)
            cfg=dict(job='j',folder='demo',journal='journal.json',names=['A.JPG'],parts={'A.JPG':1},
                     initial=['A.JPG'],reader=1)
            session=dict(job='j',entries=[dict(n='A.JPG',size=5,day='01',record='a')],
                         batches=[dict(group='send1',names=['A.JPG'])],status='active',confirmed=[])
            save(base/'ordered-progress.json',cfg)
            save(root/'journal.json',session)
            save(root/'send1.json',[dict(name='A.JPG',stamp=[1,1,5])])
            with patch('live_progress.offsets',return_value={str(root/'send1'/'A.JPG'):3}):
                Monitor(base).poll()
            self.assertTrue((root/'offsets-progress.json').is_file())
            m=Monitor(base)
            with patch('live_progress.offsets',side_effect=OSError('paused')):
                m.poll()
            self.assertEqual(m.data['telegram']['left'],2)
            self.assertFalse(m.data['records']['a']['localFiles'])
            save(root/'offsets-progress.json',dict(job=cfg['job'],names=cfg['names'],
                byDocument={'A.JPG':'bad'},history={'mac':[[]]},moved={}))
            repaired = Monitor(base)
            with patch('live_progress.offsets',return_value={}):
                repaired.poll()
            self.assertEqual(repaired.data['telegram']['left'],5)
            save(base/'ordered-progress.json', dict(cfg,journal='../unrelated.json'))
            with self.assertRaisesRegex(ValueError, 'Outside'):
                Monitor(base).poll()
            save(base/'ordered-progress.json', cfg)
            session.update(status='done',confirmed=['A.JPG'])
            save(root/'journal.json',session)
            with patch('live_progress.offsets',side_effect=AssertionError('must not read processes')):
                m.poll()
            self.assertTrue(m.data['finished'])
            self.assertEqual(m.data['telegram']['left'],0)
            save(base/'ordered-progress.json',dict(cfg,folder='..'))
            with self.assertRaisesRegex(ValueError,'Outside'):
                m.poll()
