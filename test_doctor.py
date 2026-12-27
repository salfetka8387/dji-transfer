"""Onboarding always uses disposable paths and simulated health, Git and GitHub responses."""
import contextlib
import io
from pathlib import Path
import re
import subprocess
import tempfile
from unittest import TestCase
from unittest.mock import patch

import manage
from scripts import doctor

TAG = "v0.1.42"
COMMIT = "a" * 40


class SetupTests(TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve() / "Home Test"
        self.root.mkdir()
        base = self.root / "State"
        stack.enter_context(patch.multiple(manage, BASE=base, APP=self.root / "App", BUILDS=base / "versions",
                                           CURRENT=base / "current", PREVIOUS=base / "previous"))
        stack.enter_context(patch.object(doctor.sys, "platform", "darwin"))
        self.health = stack.enter_context(patch.object(doctor, "health", return_value=False))
        self.git = stack.enter_context(patch.object(doctor, "git", side_effect=self.git_reply))
        self.github = stack.enter_context(patch.object(doctor, "github"))
        self.output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.release = dict(tag_name=TAG, target_commitish=COMMIT, draft=False, prerelease=False)
        self.run = dict(head_sha=COMMIT, conclusion="success", run_number=42)
        self.github.side_effect = [self.release, {"workflow_runs": [self.run]}]

    def git_reply(self, *args):
        return {"remote": manage.REPO, "rev-parse": COMMIT, "status": "",
                "ls-remote": f"{COMMIT}\trefs/tags/{TAG}"}[args[0]]

    def installed(self):
        path = manage.BUILDS / TAG
        path.mkdir(parents=True)
        (path / "VERSION").write_text(TAG)
        (path / "COMMIT").write_text(COMMIT)
        manage.CURRENT.symlink_to(path)
        manage.launcher()
        return path

    def test_fresh_check_only_prints_pinned_steps_and_never_installs(self):
        with patch.object(manage, "main", side_effect=AssertionError):
            doctor.check(online=True)
        out = self.output.getvalue()
        self.assertIn("python3 -B manage.py install --version " + TAG, out)
        self.assertIn('open "$HOME/Applications/DJI Transfer.app"', out)
        self.assertIn("scripts/doctor.py --verify " + TAG, out)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertIn("head_sha=" + COMMIT, self.github.call_args.args[0])

    def test_local_check_reuses_installation_and_waits_for_health_only_when_requested(self):
        self.installed()
        (manage.BASE / "queue.json").write_text("private")
        doctor.check()
        self.health.side_effect = [False, False, True]
        with patch("time.sleep") as sleep:
            doctor.check(verify=TAG)
            self.assertEqual(sleep.call_count, 2)
        out = self.output.getvalue()
        self.assertIn("Verified", out)
        self.assertNotIn("private", out)
        self.assertNotIn("install --version", out)
        self.github.assert_not_called()

    def test_unknown_service_or_existing_state_never_suggests_install(self):
        self.health.return_value = True
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            doctor.check(online=True)
        self.health.return_value = False
        manage.BASE.mkdir()
        with self.assertRaisesRegex(ValueError, "Existing state"):
            doctor.check(online=True)
        manage.BUILDS.symlink_to(self.root)
        with self.assertRaisesRegex(ValueError, "versions path"):
            doctor.check(online=True)
        self.github.assert_not_called()
        self.assertNotIn("install --version", self.output.getvalue())

    def test_mismatch_damaged_build_or_timeout_cannot_pass(self):
        path = self.installed()
        with self.assertRaisesRegex(ValueError, "not active"):
            doctor.check(verify="v0.1.7")
        with patch("time.sleep"), self.assertRaisesRegex(ValueError, "No healthy"):
            doctor.check(verify=TAG)
        (path / "COMMIT").write_text("b" * 40)
        with self.assertRaisesRegex(ValueError, "commit differs"):
            doctor.check(verify=TAG)
        with self.assertRaisesRegex(ValueError, "differs"):
            doctor.check(online=True)
        (path / ".installing").touch()
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            doctor.check()

    def test_private_remote_and_dirty_checkout_do_not_leak(self):
        self.git.side_effect = ["https://example.invalid/private-value"]
        with self.assertRaises(ValueError) as err:
            doctor.check(online=True)
        self.git.side_effect = [manage.REPO, COMMIT, "?? private-value"]
        with self.assertRaisesRegex(ValueError, "clean checkout"):
            doctor.check(online=True)
        self.assertNotIn("private-value", str(err.exception) + self.output.getvalue())
        self.github.assert_not_called()

    def test_invalid_release_remote_tag_or_failed_ci_blocks_installation(self):
        for change in ({"draft": True}, {"prerelease": True}, {"tag_name": "main"}, {"target_commitish": "main"}):
            self.github.side_effect = [{**self.release, **change}]
            with self.assertRaises(ValueError):
                doctor.published()
        for change in ({"conclusion": "failure"}, {"head_sha": "b" * 40}, {"run_number": 43}):
            self.github.side_effect = [self.release, {"workflow_runs": [{**self.run, **change}]}]
            with self.assertRaisesRegex(ValueError, "successful release run"):
                doctor.published()
        remote = self.git_reply("ls-remote")
        for results in [[""], [remote, "b" * 40], [remote, subprocess.CalledProcessError(1, "git")]]:
            self.github.side_effect = [self.release]
            self.git.side_effect = results
            with self.assertRaisesRegex(ValueError, "tag"):
                doctor.published()


class HealthTests(TestCase):
    @patch("http.client.HTTPConnection")
    def test_health_only_no_redirects_or_private_state(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"app":"DJI Library 2"}'
        self.assertTrue(doctor.health())
        connection.assert_called_once_with("127.0.0.1", 17846, timeout=1)
        client.request.assert_called_once_with("GET", "/health")
        response.status = 302
        with self.assertRaisesRegex(ValueError, "17846"):
            doctor.health()
        client.request.side_effect = ConnectionRefusedError
        self.assertFalse(doctor.health())
        self.assertEqual(client.close.call_count, 3)


class SetupGuideTests(TestCase):
    def test_setup_commands_match_across_languages(self):
        guides = doctor.ROOT / "docs"
        reference = (guides / "SETUP.md").read_text(encoding="utf-8")
        for suffix in ("", ".ru", ".zh-CN"):
            with self.subTest(suffix=suffix):
                readme = (doctor.ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                guide = (guides / f"SETUP{suffix}.md").read_text(encoding="utf-8")
                self.assertIn(f"(docs/SETUP{suffix}.md)", readme)
                self.assertIn(f"(../CHANGELOG{suffix}.md)", guide)
                for text in (readme, guide):
                    self.assertIn("git clone " + manage.REPO, text)
                    self.assertIn("python3 -B scripts/doctor.py --online", text)
                self.assertIn("python3 -B scripts/check_all.py --setup", readme)
                self.assertEqual(re.findall(r"```sh\n(.*?)```", guide, re.S),
                                 re.findall(r"```sh\n(.*?)```", reference, re.S))
                self.assertCountEqual(re.findall(r"`([^`\n]+)`", guide), re.findall(r"`([^`\n]+)`", reference))
