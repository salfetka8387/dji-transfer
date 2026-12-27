"""Exercise the real HTTP handler with an isolated fake engine and a random port."""
import http.client
import json
import runpy
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import server
import start


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        e = self.engine = Mock()
        e.lock, e.lib.lock, e.tg.gate = threading.Lock(), threading.Lock(), threading.Lock()
        e.active = e.deleting = e.tg.pending = e.dirty = False
        e.jobs = []
        e.lib.base = e.lib.root = self.root
        e.lib.view.return_value = {'items': []}
        e.view.return_value = {'jobs': []}
        self.app = server.make_server(e, 0)
        self.addCleanup(self.app.server_close)
        threading.Thread(target=self.app.serve_forever, kwargs={'poll_interval':.01}, daemon=True).start()
        self.addCleanup(self.app.shutdown)
        self.client = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=4)
        self.addCleanup(self.client.close)
        self.headers = {'X-DJI':server.TOKEN,'Origin':self.app.origin,'Content-Type':'application/json'}
        config = patch.object(server.manage,'BASE',self.root)
        config.start()
        self.addCleanup(config.stop)

    def send(self, path, body=None, status=200, **headers):
        payload = body if isinstance(body,bytes) else json.dumps(body).encode()
        self.client.request('GET' if body is None else 'POST',path,None if body is None else payload,
                            headers={**self.headers,**headers})
        r = self.client.getresponse()
        data = r.read()
        self.assertEqual(r.status,status,(path,data[:100]))
        self.assertIn("frame-ancestors 'none'", r.getheader("Content-Security-Policy"))
        self.assertEqual(r.getheader('Cache-Control'),'no-store')
        return json.loads(data) if 'json' in r.getheader('Content-Type') else data

    def test_one_coherent_dashboard_snapshot(self):
        def snapshot():
            self.assertTrue(self.engine.lock.locked())
            self.assertTrue(self.engine.lib.lock.locked())
            return {"items":[]}
        self.engine.lib.view.side_effect = snapshot
        self.assertEqual(self.send('/state')['items'],[])
        self.assertFalse(self.engine.lock.locked())
        self.assertFalse(self.engine.lib.lock.locked())

    def test_interface_and_state(self):
        self.assertEqual(self.send('/health'),{'app':'DJI Library 2'})
        self.assertIn(server.TOKEN.encode(),self.send('/'))
        for path in ['/index.html','/app.js','/style.css','/icon.svg']:
            self.assertTrue(self.send(path))
        self.assertEqual(self.send('/state')['items'],[])
        self.send('/account.json',status=404)
        self.send('/state',status=403,Host='unexpected.invalid')
        self.send('/state',status=403,**{'X-DJI':'old'})

    def test_write_guards(self):
        for headers in [{'X-DJI':'stale'},{'Origin':'https://unrelated.invalid'},
                        {'Content-Type':'text/plain'},{'Host':'example.invalid'}]:
            self.send('/scan',{},403,**headers)
        self.send('/scan',b'',400)
        self.send('/scan',b'broken',400)
        self.send('/scan',b'[]',400)
        self.send('/unknown',{},400)
        self.app.stopping = True
        self.send('/scan',{},400)
        self.engine.lib.scan.assert_not_called()

    def test_library_and_queue_commands(self):
        e = self.engine
        self.send('/scan',{})
        e.lib.scan.assert_called_once()
        self.send('/trip',{'days':['day'],'title':'Coast'})
        e.lib.change_trip.assert_called_once_with(['day'],'Coast')
        e.add.return_value = 'transfer'
        self.assertEqual(self.send('/add',{'action':'onmac','ids':['a'],'source':'sd'})['id'],'transfer')
        e.add.assert_called_once_with('onmac',['a'],'sd')
        self.send('/control',{'id':'transfer','op':'pause'})
        e.control.assert_called_once_with('transfer','pause',None)
        with patch.object(server.pipeline,'confirm_cleanup',return_value={'review':True}) as review:
            self.assertTrue(self.send('/spaceplan',{'id':'t'})['review'])
            review.assert_called_once_with(e,'t')
        e.plan.return_value = {'token':'preview'}
        self.assertEqual(self.send('/plan',{'ids':['a'],'locations':['mac']})['token'],'preview')
        e.delete.assert_not_called()
        e.delete.return_value = {"started":True,"id":"sample"}
        self.send('/delete',{'token':'preview','answer':'ok'})
        e.delete.assert_called_once_with('preview','ok',background=True)
        self.send('/dismiss-removal',{'id':'sample'})
        e.dismiss_removal.assert_called_once_with('sample')

    def test_desktop_routes_only_open_intended_targets(self):
        e = self.engine
        with patch.object(server.subprocess,'run') as launch, patch.object(server.desktop,'FALLBACK',self.root/'in'):
            self.send('/desktop',{})
            launch.assert_called_with(['/usr/bin/open','-b','com.tdesktop.Telegram'],check=True)
            self.send('/inbox',{})
            self.assertTrue((self.root/'in').is_dir())
            self.send('/outbox',{'id':'absent'},400)
            e.jobs = [{'id':'t','outgoing':True}]
            with patch.object(server.pipeline,'desk_folder',return_value=self.root/'out'):
                self.send('/outbox',{'id':'t'})
                launch.assert_called_with(['/usr/bin/open',str(self.root/'out')],check=True)
            self.send('/open',{})
            e.lib.rows = {'a':{'files':{'clip':{'mac':{'path':'sample'}}}}}
            with patch.object(server,'check',return_value=self.root/'sample'):
                self.send('/open',{'ids':['a'],'loc':'mac'})
                launch.assert_called_with(['/usr/bin/open','-R',str(self.root/'sample')],check=True)

    def test_login_and_exclusive_sync(self):
        e = self.engine
        e.tg.login = AsyncMock()
        e.tg.status = 'ready'
        with e.tg.gate:
            self.send('/login',{},400)
        e.tg.login.assert_not_called()
        self.assertEqual(self.send('/login',{'step':'code'})['step'],'ready')
        self.assertFalse(e.tg.gate.locked())
        e.add.assert_called_once_with('sync',[])

    def test_update_blocked_until_idle(self):
        with patch.object(server.manage,'available',return_value={'latest':'v1.0.0'}):
            self.assertEqual(self.send('/versions',{})['latest'],'v1.0.0')
        with patch.object(server.manage,'request',return_value={'started':True}) as request:
            self.engine.active = True
            body = {'op':'update','version':'v1.0.0'}
            self.send('/switch',body,400)
            self.send('/maintenance',body,400)
            request.assert_not_called()
            self.engine.active = False
            self.assertTrue(self.send('/switch',body)['started'])
            self.send('/maintenance',body,400)
            with patch.object(server.manage,'managed',return_value=True), patch.object(
                    server.manage,'version',return_value='v1.0.0'):
                self.assertTrue(self.send('/maintenance',body)['stopping'])


class LaunchTest(unittest.TestCase):
    def entry(self,*args):
        with patch.object(sys,'argv',['dji_transfer.py',*args]):
            runpy.run_module('dji_transfer',run_name='__main__')

    def test_commands(self):
        with patch.object(start,'start') as launch, patch.object(server,'serve') as serve:
            self.entry()
            launch.assert_called_once()
            self.entry('--serve')
            serve.assert_called_once()
            with patch('storage.cards',return_value={'sd':Path('/example')}), patch(
                    'storage.local_files',return_value=[]), patch('builtins.print') as show:
                self.entry('--check-camera')
                show.assert_called_once_with('example',0,0.0,'ГБ')

    def test_launch_or_reuse_existing_service(self):
        for sequence,expected in [([True],0),([False,True],1),([False]*91,1)]:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as directory, patch.object(
                    start,'BASE',Path(directory)), patch.object(start,'alive',side_effect=sequence), patch(
                    'start.os.umask'), patch('start.time.sleep'), patch('start.subprocess.Popen') as spawn, patch(
                    'start.subprocess.run') as open_window:
                start.start()
                self.assertEqual(spawn.call_count,expected)
                url = open_window.call_args.args[0][-1]
                self.assertEqual(url,start.ORIGIN+'/' if sequence[-1] else str(Path(directory)/'service.log'))

    def test_health_is_checked(self):
        with patch('start.urllib.request.build_opener') as opener:
            handle = opener.return_value.open.return_value.__enter__.return_value
            handle.read.return_value = b'{"app":"DJI Library 2"}'
            self.assertTrue(start.alive())
            opener.return_value.open.side_effect = TimeoutError
            self.assertFalse(start.alive())

    def test_service_startup_order(self):
        with tempfile.TemporaryDirectory() as d, patch('server.os.umask'), patch.object(server,'BASE',Path(d)), patch(
                'server.Library') as library, patch('server.Engine') as engine, patch('server.make_server') as http, patch(
                'server.threading.Thread') as thread, patch('server.live_progress.start') as progress:
            server.serve()
            engine.assert_called_once_with(library.return_value)
            thread.return_value.start.assert_called_once()
            engine.return_value.start.assert_called_once()
            progress.assert_called_once()
            http.return_value.serve_forever.assert_called_once()
