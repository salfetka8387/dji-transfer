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
