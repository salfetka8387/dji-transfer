"""Run DJI Transfer's local macOS checks against generated data."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
PLAYWRIGHT = "1.62.1"
PYTHON = ".venv/bin/python"


def run(*args, env=None):
    print("+", shlex.join(args), flush=True)
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def prerequisites():
    if sys.platform != "darwin" or sys.version_info < (3, 9):
        raise SystemExit("Use a Mac with Python 3.9+ and venv. CI uses Python 3.11 and 3.12.")
    for tool in ("git", "swift", "node"):
        if not shutil.which(tool):
            raise SystemExit(f"Missing {tool}. See Build and test in CONTRIBUTING.md.")
    major = subprocess.check_output(["node", "-p", "process.versions.node.split('.')[0]"], text=True)
    if int(major) < 22:
        raise SystemExit("Use Node.js 22 or newer.")
    if not os.access(CHROME, os.X_OK):
        raise SystemExit("Install Google Chrome in /Applications for the three-language checks.")


def playwright_ready(env):
    # Resolve from the same directory as day_flow.cjs and preview.cjs.
    probe = subprocess.run(["node", "-p", "require('playwright/package.json').version"],
                           cwd=ROOT / "scripts", env=env, capture_output=True, text=True)
    return probe.returncode == 0 and probe.stdout.strip() == PLAYWRIGHT


def prepare(setup):
    venv = ROOT / ".venv"
    browser = venv / "browsercheck"
    if venv.is_symlink() or browser.is_symlink():
        raise SystemExit("Use a checkout with its own .venv and browsercheck directories.")
    if setup and not venv.exists():
        run(sys.executable, "-m", "venv", ".venv")
    if not (venv / "pyvenv.cfg").is_file() or not os.access(ROOT / PYTHON, os.X_OK):
        raise SystemExit("Missing or incomplete .venv. Run with --setup in a clean checkout.")
    if setup:
        run(PYTHON, "-m", "pip", "install", "--require-virtualenv", "-r", "requirements.txt")

    env = os.environ.copy()
    if playwright_ready(env):
        return env
    paths = [str(browser / "node_modules"), env.get("NODE_PATH")]
    env["NODE_PATH"] = os.pathsep.join(path for path in paths if path)
    if not playwright_ready(env):
        if not setup:
            raise SystemExit(f"Playwright {PLAYWRIGHT} is required. Run again with --setup.")
        if not shutil.which("npm"):
            raise SystemExit(f"Install npm or provide Playwright {PLAYWRIGHT} via NODE_PATH.")
        run("npm", "install", "--prefix", ".venv/browsercheck", "--no-save", "--no-audit",
            "--no-fund", "--ignore-scripts", f"playwright@{PLAYWRIGHT}")
        if not playwright_ready(env):
            raise SystemExit(f"Node cannot resolve Playwright {PLAYWRIGHT}. Check for a conflicting node_modules.")
    return env


def check(setup=False, base=None):
    if base is not None and not base.strip():
        raise SystemExit("--base needs the last published tag.")
    prerequisites()
    env = prepare(setup)
    run(PYTHON, "-B", "scripts/check_release.py", *(["--base", base] if base else []))
    run(PYTHON, "-B", "-m", "unittest", "discover", "-v")
    for file in sorted((ROOT / "web").glob("*.js")):
        run("node", "--check", str(file.relative_to(ROOT)))
    tests = sorted((ROOT / "scripts").glob("test_*.cjs"))
    if not tests:
        raise SystemExit("No dashboard tests found in scripts/.")
    run("node", "--test", *(str(file.relative_to(ROOT)) for file in tests))
    run("swift", "saved.swift", "--test")
    run(PYTHON, "-B", "scripts/check_day.py", env=env)
    print("All local checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Prepare .venv and Playwright before testing")
    parser.add_argument("--base", metavar="TAG", help="Require a new changelog entry since TAG")
    options = parser.parse_args()
    try:
        check(options.setup, options.base)
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Local checks stopped. {exc}")
