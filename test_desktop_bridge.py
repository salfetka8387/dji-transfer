"""Exercise the native boundary with a fake subprocess. Never touch a chat or camera."""
from pathlib import Path
from unittest.mock import patch, Mock
import json
import os
import tempfile
import threading
import unittest
import desktop


class NativeBoundary(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.inbox = self.root / "Movie" / "Inbox"
        self.names = ["CAM_20240425125000_0001_D.OSV.zip.001", "CAM_20240425125000_0001_D.LRF"]
        self.job = {}
        self.helper = self.root / "fake"
        self.helper.write_text('#!/bin/sh\ncat > "' + str(self.root / "args") +
                               '"\nprintf "ok 0\\nok 77\\nstop focus\\n"\n')
        self.helper.chmod(0o700)
        self.launch = Mock()
        for p in [patch.object(desktop, "helper_path", return_value=str(self.helper)),
                  patch.object(desktop,"FALLBACK",self.inbox),patch("desktop.subprocess.run",self.launch)]:
            p.start()
            self.addCleanup(p.stop)

    def test_helper_temp_removed_after_unexpected_exit(self):
        report = self.root/"directory"
        self.helper.write_text('#!/bin/sh\ncat >/dev/null\nprintf "%s" "$TMPDIR" > "' + str(report) +
                               '"\ntouch "$TMPDIR/test-image"\nexit 1\n')
        self.assertFalse(desktop.native("check",self.names,self.names,self.job,lambda *_:None))
        self.assertFalse(Path(report.read_text()).exists())

    def test_inconclusive_writer_probe_is_not_a_finished_download(self):
        self.launch.return_value = Mock(returncode=1,stderr=b'failed',stdout=b'')
        self.assertTrue(desktop.is_writing(self.root/'media'))

    def test_partial_download_stops_on_focus_change(self):
        seen=desktop.native("download",self.names,self.names,self.job,lambda *_:None)
        self.assertEqual(seen,{self.names[0]})
        self.assertEqual(self.job["desktopCount"],1)
        self.assertTrue(self.inbox.is_dir())
        self.assertEqual(list(self.inbox.iterdir()),[])
        self.launch.assert_called_once()
        data=json.loads((self.root/"args").read_text())
        self.assertEqual(data["names"],self.names)
        self.assertEqual(data["inbox"],str(self.inbox))

    def test_checks_do_not_activate_telegram(self):
        sizes=dict.fromkeys(self.names,44)
        self.assertEqual(desktop.native("check",self.names,self.names,self.job,lambda *_:None,sizes),
                         {self.names[0]})
        self.launch.assert_not_called()
        self.assertEqual(json.loads((self.root/"args").read_text())["sizes"],sizes)

    def test_unknown_names_commands_and_duplicates_never_launch(self):
        for mode,names in [("delete",self.names),("tag",["other.dat"]),("tag",self.names*2),
                           ("download",["CAM_../clip.MP4"]),("tag",[])]:
            with self.assertRaises(ValueError):
                desktop.native(mode,names,names,self.job,lambda *_:None)
        self.launch.assert_not_called()

    def test_tag_helper_only_on_explicit_request_and_no_replay(self):
        j = dict(id="fixture",outgoing=dict(docs=[dict(name=n) for n in self.names]))
        e = Mock(lock=threading.RLock(),assist={"fixture":"tag"})
        e.lib.base = self.root
        with patch("storage.BASE",self.root):
            desktop.assist(e,j,lambda *_:None)
            self.assertEqual(j["taggedGroups"],1)
            desktop.assist(e,j,lambda *_:None)
            self.launch.assert_called_once()
            e.assist["fixture"]="tag"
            with patch.object(desktop,"native",side_effect=PermissionError("no access")):
                desktop.assist(e,j,lambda *_:None)
            self.assertIn("📺",j["desktopNote"])
            self.assertEqual(j["taggedGroups"],1)


class CompilerTests(unittest.TestCase):
    def test_helper_is_private_and_built_once(self):
        with patch.object(desktop,"_bridge",None),patch("desktop.subprocess.run") as build:
            path=desktop.helper_path()
            try:
                self.assertEqual(desktop.helper_path(),path)
                self.assertEqual(os.stat(Path(path).parent).st_mode & 0o077,0)
                build.assert_called_once()
            finally:
                desktop._bridge.cleanup()
        with patch.object(desktop,"_bridge",None),patch("desktop.subprocess.run",side_effect=OSError("missing")):
            with self.assertRaises(OSError):
                desktop.helper_path()
            self.assertIsNone(desktop._bridge)
