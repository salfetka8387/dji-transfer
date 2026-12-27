"""Exercise the development setup and check sequence without installing anything."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase
from unittest.mock import DEFAULT, call, patch

from scripts import check_all as runner


class CheckAllTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        mocks = patch.multiple(runner, ROOT=self.root, run=DEFAULT, playwright_ready=DEFAULT)
        mocks.start()
        self.addCleanup(mocks.stop)

    def make_venv(self):
        python = self.root / runner.PYTHON
        python.parent.mkdir(parents=True)
        python.touch(mode=0o700)
        (self.root / ".venv/pyvenv.cfg").touch()

    def test_missing_development_tools_stop_before_setup(self):
        with patch.object(sys, "platform", "darwin"), patch("shutil.which", return_value="tool"):
            with patch("subprocess.check_output", return_value="20"), self.assertRaisesRegex(SystemExit, "Node"):
                runner.check(setup=True)
            with patch("subprocess.check_output", return_value="22"), patch("os.access", return_value=False):
                with self.assertRaisesRegex(SystemExit, "Chrome"):
                    runner.check(setup=True)
        runner.run.assert_not_called()

    def test_setup_installs_ci_pin_only_in_project_environment(self):
        def simulate(*args):
            if args[1] == "-m" and args[2] == "venv":
                self.make_venv()

        runner.run.side_effect = simulate
        runner.playwright_ready.side_effect = [False, False, True]
        with patch("shutil.which", return_value="npm"):
            env = runner.prepare(True)
        self.assertEqual(runner.run.call_args_list[0], call(sys.executable, "-m", "venv", ".venv"))
        self.assertIn("--require-virtualenv", runner.run.call_args_list[1].args)
        install = runner.run.call_args_list[2].args
        self.assertEqual(install[:4], ("npm", "install", "--prefix", ".venv/browsercheck"))
        self.assertIn("--ignore-scripts", install)
        workflow = Path(__file__).parent / ".github/workflows/release.yml"
        self.assertIn(f"playwright@{runner.PLAYWRIGHT}\n", workflow.read_text())
        self.assertEqual(install[-1], f"playwright@{runner.PLAYWRIGHT}")
        self.assertEqual(env["NODE_PATH"].split(os.pathsep)[0], str(self.root / ".venv/browsercheck/node_modules"))

    def test_setup_reuses_environment_and_external_playwright_without_npm(self):
        self.make_venv()
        runner.playwright_ready.return_value = True
        with patch.dict(os.environ, NODE_PATH="existing"), patch("shutil.which", return_value=None):
            self.assertEqual(runner.prepare(True)["NODE_PATH"], "existing")
        runner.run.assert_called_once()
        self.assertEqual(runner.run.call_args.args[:4], (runner.PYTHON, "-m", "pip", "install"))

    def test_offline_run_never_installs_even_when_missing_requirements(self):
        with self.assertRaisesRegex(SystemExit, "--setup"):
            runner.prepare(False)
        self.make_venv()
        runner.playwright_ready.return_value = False
        with self.assertRaisesRegex(SystemExit, "Playwright"):
            runner.prepare(False)
        runner.run.assert_not_called()
        with patch("shutil.which", return_value=None), self.assertRaisesRegex(SystemExit, "npm"):
            runner.prepare(True)
        runner.run.assert_called_once()
        self.assertEqual(runner.run.call_args.args[2], "pip")

    def test_existing_broken_environment_is_preserved(self):
        (self.root / ".venv").mkdir()
        with self.assertRaisesRegex(SystemExit, "incomplete"):
            runner.prepare(True)
        runner.run.assert_not_called()

    def test_full_checks_use_fixture_only_and_pass_release_base(self):
        self.make_venv()
        runner.playwright_ready.side_effect = [False, True]
        for path in ("scripts/test_dashboard.cjs", "web/app.js", "web/extra.js"):
            (self.root / path).parent.mkdir(exist_ok=True)
            (self.root / path).touch()
        with patch.object(runner, "prerequisites"), patch("builtins.print"):
            runner.check(base="v0.1.5")
        self.assertEqual([item.args for item in runner.run.call_args_list], [
            (runner.PYTHON, "-B", "scripts/check_release.py", "--base", "v0.1.5"),
            (runner.PYTHON, "-B", "-m", "unittest", "discover", "-v"),
            ("node", "--check", "web/app.js"), ("node", "--check", "web/extra.js"),
            ("node", "--test", "scripts/test_dashboard.cjs"),
            ("swift", "saved.swift", "--test"), (runner.PYTHON, "-B", "scripts/check_day.py")
        ])
        self.assertIn("browsercheck/node_modules", runner.run.call_args.kwargs["env"]["NODE_PATH"])

    def test_failed_check_stops_later_commands_and_empty_base_cannot_skip_validation(self):
        with self.assertRaisesRegex(SystemExit, "--base"):
            runner.check(base="")
        self.make_venv()
        runner.run.side_effect = subprocess.CalledProcessError(1, "test")
        with patch.object(runner, "prerequisites"), self.assertRaises(subprocess.CalledProcessError):
            runner.check()
        runner.run.assert_called_once_with(runner.PYTHON, "-B", "scripts/check_release.py")
