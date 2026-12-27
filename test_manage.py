"""Offline installer tests. No account, network, running app or real HOME required."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import manage


class Releases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name).resolve()
        self.root = root
        self.builds = root / "versions"
        self.builds.mkdir()
        patcher = patch.multiple(manage, BASE=root, BUILDS=self.builds, CURRENT=root/"current",
                                 PREVIOUS=root/"previous", APP=root/"Applications"/"DJI Transfer.app")
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, tag):
        dest = self.builds / tag
        dest.mkdir()
        (dest/"VERSION").write_text(tag)
        return dest

    def test_order_and_untrusted_inputs(self):
        refs = "\n".join("a"*40 + "\trefs/tags/" + t for t in
                         ["v0.1.9", "v0.1.10", "v0.1.11-rc", "head", "v0.3.1/unsafe"])
        tags = manage.parse_tags(refs)
        self.assertEqual(len(tags), 2)
        self.assertEqual(max(tags, key=manage.numeric), "v0.1.10")
        for bad in ["v1.0.0/..", "main", "../", "-q", "1", "v0.01.1"]:
            with self.assertRaises(ValueError):
                manage.prepare(bad)

    def test_rollback_keeps_catalog(self):
        library = self.root/"library.json"
        library.write_text("unchanged")
        a,b = self.build("v0.1.1"),self.build("v0.1.2")
        manage.activate(a)
        manage.activate(b)
        self.assertEqual(manage.previous(), a.name)
        with patch.object(manage, 'smoke'), patch.object(manage, 'releases', side_effect=AssertionError):
            manage.activate(manage.prepare(manage.previous(), offline=True))
        self.assertEqual(manage.CURRENT.resolve(), a)
        self.assertEqual(manage.previous(), b.name)
        self.assertEqual(library.read_text(), "unchanged")

    def test_failed_boot_goes_back(self):
        a,b = self.build("v0.1.3"),self.build("v0.1.4")
        manage.activate(a)
        with patch.object(manage,'running',return_value=True), patch.object(manage,'stop'), \
             patch.object(manage,'boot',side_effect=[RuntimeError("failed"),None]) as boot:
            with self.assertRaises(RuntimeError):
                manage.switch(b)
            self.assertEqual(manage.CURRENT.resolve(), a)
            self.assertEqual(boot.call_args.args,(a,))

    def test_failed_activation_or_boot_keeps_previous_build(self):
        a, b, c = [self.build("v0.2." + str(i)) for i in (1,2,3)]
        manage.activate(a)
        manage.activate(b)
        for fail_early in (True, False):
            with self.subTest(early=fail_early), patch.object(manage, 'running', return_value=True), patch.object(
                    manage, 'stop'), patch.object(manage, 'boot') as boot, patch.object(
                    manage, 'activate', wraps=manage.activate) as activate:
                if fail_early:
                    activate.side_effect = OSError("disk full")
                else:
                    boot.side_effect = [OSError("launch"),None]
                with self.assertRaises(OSError):
                    manage.switch(c)
                boot.assert_called_with(b)
                self.assertEqual(manage.CURRENT.resolve(),b)
                self.assertEqual(manage.PREVIOUS.resolve(),a)

    def test_update_waits_for_durable_queue(self):
        engine = SimpleNamespace(deleting=False,active=None,dirty=True,tg=SimpleNamespace(
            pending=None,gate=Mock(locked=lambda:False)),jobs=[{"state":"done"}])
        with self.assertRaises(ValueError):
            manage.require_idle(engine)

    def test_interrupted_update_keeps_damaged_build_for_inspection(self):
        tag = "v0.3.1"
        damaged = self.build(tag)
        (damaged/".installing").write_text(tag)
        (damaged/"note").write_text("keep")
        with patch.object(manage,"releases",return_value={tag:"a"*40}), patch.object(
                manage,"checkout"), patch("manage.subprocess.run"):
            with self.assertRaises(ValueError):
                manage.prepare(tag, offline=True)
            result = manage.prepare(tag)
            self.assertEqual(result,damaged)
            self.assertFalse((result/".installing").exists())
            self.assertEqual(next(self.builds.glob(".incomplete-*/note")).read_text(), "keep")
            manage.activate(result)
            (result/".installing").write_text(tag)
            with self.assertRaises(ValueError):
                manage.prepare(tag)
            self.assertTrue(result.is_dir())

    def test_failed_fetch_leaves_installed_version(self):
        a = self.build("v0.1.3")
        manage.activate(a)
        with patch.object(manage, "releases", return_value={"v0.1.4":"b"*40}), \
             patch.object(manage, "checkout", side_effect=OSError("offline")):
            with self.assertRaises(OSError):
                manage.prepare("v0.1.4")
        self.assertFalse((self.builds/"v0.1.4").exists())
        self.assertEqual(manage.CURRENT.resolve(),a)

    def test_never_interrupt_transfer(self):
        engine=SimpleNamespace(deleting=False,active=None,tg=SimpleNamespace(
            pending=None,gate=Mock(locked=lambda:False)),jobs=[{"state":"done"}])
        manage.require_idle(engine)
        for state in ["waiting","queued","paused","running","error"]:
            engine.jobs=[{"state":state}]
            with self.assertRaises(ValueError):
                manage.require_idle(engine)

    def test_launcher_is_idempotent(self):
        manage.launcher()
        manage.launcher()
        exe = manage.APP/"Contents"/"MacOS"/"DJITransfer"
        self.assertIn("current", exe.read_text())

    def test_local_git_checkout_preserves_exact_tree(self):
        import subprocess
        repo = self.root/'fixtures'
        repo.mkdir()
        def git(*args):
            return subprocess.check_output(['git','-c','user.name=Test','-c','user.email=sample@example.invalid',
                                            '-c','commit.gpgsign=false','-c','tag.gpgsign=false',*args],cwd=repo)
        git('init','-q')
        for name in manage.RUNTIME:
            path = repo / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(name)
        (repo/'fixture-only.md').write_text('excluded from install')
        git('add','.')
        git('commit','-qm','fixture')
        git('tag','v1.0.0')
        sha = git('rev-parse','HEAD').decode().strip()
        with patch.object(manage,'REPO',str(repo)):
            self.assertEqual(manage.releases(),{'v1.0.0':sha})
            dest = self.build('v1.0.0')
            manage.checkout(dest,dest.name,sha)
            self.assertFalse((dest/'fixture-only.md').exists())
            for name in manage.RUNTIME:
                self.assertEqual((dest/name).read_text(),name)
            with self.assertRaisesRegex(ValueError,'changed'):
                manage.checkout(dest,dest.name,'1'*40)

    def test_cli_round_trip_and_offline_recovery(self):
        import sys
        old, new = 'v1.0.0','v1.0.1'
        tags = {old:'a'*40, new:'b'*40}
        def cmd(*args):
            with patch.object(sys,'argv',['manage.py',*args]), patch('builtins.print'):
                manage.main()
        with patch('manage.sys.platform','darwin'), patch('manage.os.umask'), patch(
                'manage.releases',return_value=tags) as refs, patch('manage.checkout'), patch(
                'manage.subprocess.run') as run, patch('manage.running',return_value=False):
            cmd('list')
            with self.assertRaisesRegex(ValueError,'install'):
                cmd('update')
            cmd('install','--version',old)
            self.assertEqual(manage.version(manage.CURRENT),old)
            self.assertEqual(manage.status()['state'],'installed')
            self.assertEqual(manage.available()['latest'],new)
            cmd('update')
            self.assertEqual(manage.version(manage.CURRENT),new)
            self.assertEqual(manage.previous(),old)
            self.assertEqual((manage.CURRENT/'COMMIT').read_text().strip(),tags[new])
            self.assertGreaterEqual(run.call_count,6)
            with self.assertRaisesRegex(ValueError,'rollback'):
                cmd('update','--version',old)
            self.assertEqual(manage.status()['state'],'failed')
            refs.side_effect = OSError('offline')
            self.assertIsNone(manage.available()['latest'])
            refs.reset_mock()
            cmd('rollback')
            refs.assert_not_called()
            self.assertEqual(manage.version(manage.CURRENT),old)
            self.assertEqual(manage.previous(),new)

    def test_status_request_and_launch_lock(self):
        self.assertFalse(manage.status())
        with patch.object(manage,'managed',return_value=True), patch.object(
                manage,'version',return_value='v1.2.3'), patch('manage.subprocess.Popen') as spawn:
            self.assertTrue(manage.request('update','v1.2.4')['started'])
            self.assertEqual(spawn.call_args.args[0][-3:],['update','--version','v1.2.4'])
            with self.assertRaises(ValueError):
                manage.request('update','v1.0.0')
            spawn.assert_called_once()
        with patch('manage.running',return_value=True), self.assertRaisesRegex(ValueError,'unmanaged'):
            manage.switch(self.build('v1.2.4'))

    def test_loopback_stop_and_boot(self):
        from io import BytesIO
        with patch.object(manage.HTTP,'open',side_effect=[
                BytesIO(b'{"app":"DJI Library 2"}'),OSError('closed'),
                BytesIO(b'<meta name="token" content="example"/>'),BytesIO(b'{"stopping":true}')]) as http:
            self.assertTrue(manage.running())
            self.assertFalse(manage.running())
            manage.stop()
            request = http.call_args.args[0]
            self.assertEqual(request.get_header('X-dji'),'example')
            self.assertEqual(request.get_header('Origin'),manage.ORIGIN)
        target = self.build('v1.2.4')
        with patch('manage.subprocess.Popen') as child, patch('manage.running',return_value=True):
            child.return_value.poll.return_value = None
            manage.boot(target)
            self.assertEqual(child.call_args.args[0][0],manage.python(target))
            child.return_value.poll.return_value = 1
            with self.assertRaises(RuntimeError):
                manage.boot(target)

class NativeHelper(unittest.TestCase):
    def test_helper_in_release(self):
        import subprocess, sys
        self.assertIn("saved.swift",manage.RUNTIME)
        if sys.platform == "darwin":
            status=subprocess.check_output(["/usr/bin/swift",str(manage.HERE/"saved.swift"),"--test"],
                                           timeout=90,text=True)
            self.assertEqual(status.strip(),"ok")
