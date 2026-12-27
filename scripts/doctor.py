"""Read-only DJI Transfer setup checks for a local Mac checkout. No app imports beyond manage."""
import argparse
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import manage

PROJECT = "salfetka8387/dji-transfer"
API = f"https://api.github.com/repos/{PROJECT}/"
SHA = re.compile("[0-9a-f]{40}")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, timeout=30,
                                   env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
                                   stderr=subprocess.DEVNULL).strip()


def check_checkout():
    if sys.platform != "darwin" or sys.version_info < (3, 9):
        raise ValueError("Use a local Mac with Python 3.9 or newer.")
    if not all(importlib.util.find_spec(name) for name in ("venv", "ensurepip")):
        raise ValueError("Python must include venv and ensurepip.")
    origin = git("remote", "get-url", "origin").removesuffix(".git")
    if origin not in (f"https://github.com/{PROJECT}", f"git@github.com:{PROJECT}",
                      f"ssh://git@github.com/{PROJECT}"):
        raise ValueError("Check origin. For installation use a clean clone of " + manage.REPO)
    return git("rev-parse", "--verify", "HEAD")


def github(endpoint):
    with urllib.request.urlopen(API + endpoint, timeout=15) as response:
        return json.load(response)


def published():
    """Check the stable release, its lightweight tag and the corresponding successful main run."""
    release = github("releases/latest")
    tag, sha = release["tag_name"], release["target_commitish"]
    if release["draft"] or release["prerelease"] or not manage.TAG.fullmatch(tag) or not SHA.fullmatch(sha):
        raise ValueError("Expected a stable release pinned to a full commit.")
    ref = git("ls-remote", "--refs", manage.REPO, "refs/tags/" + tag)
    if ref != f"{sha}\trefs/tags/{tag}":
        raise ValueError("Release and tag disagree. Stop and check GitHub.")
    try:
        local = git("rev-parse", "--verify", "refs/tags/" + tag)
    except subprocess.CalledProcessError:
        raise ValueError("Missing local release tag. Run git fetch origin main --tags and retry.") from None
    if local != sha:
        raise ValueError("Local and published tags disagree. Preserve both and review the checkout.")
    runs = github(f"actions/workflows/release.yml/runs?branch=main&event=push&head_sha={sha}")
    if not any(run["head_sha"] == sha and run["conclusion"] == "success"
               and run["run_number"] == manage.numeric(tag)[2] for run in runs["workflow_runs"]):
        raise ValueError("No successful release run for this tag yet. Check GitHub Actions and retry.")
    return tag, sha


def installation():
    """Inspect only app markers and version pointers. Never open a catalog, log or queue."""
    app, current = manage.APP, manage.CURRENT
    if manage.BUILDS.resolve() != manage.BUILDS:
        raise ValueError("Unexpected versions path. Use the actual home directory and preserve existing links.")
    if not any(p.is_symlink() or p.exists() for p in (app, manage.BASE)):
        return None
    if (app.is_symlink() or not (app / "Contents/Resources/dji-managed").is_file()
            or not (app / "Contents/MacOS/DJITransfer").is_file() or not current.is_symlink()):
        raise ValueError("Existing state or unmanaged launcher. Preserve it and see docs/SETUP.md.")
    build = current.resolve(strict=True)
    if build.parent != manage.BUILDS or not manage.TAG.fullmatch(build.name):
        raise ValueError("Unexpected active build. Leave existing files in place.")
    if any((build / name).is_symlink() or not (build / name).is_file() for name in ("VERSION", "COMMIT")):
        raise ValueError("Missing or invalid build markers.")
    sha = (build / "COMMIT").read_text().strip()
    if manage.version(build) != build.name or not SHA.fullmatch(sha) or (build / ".installing").exists():
        raise ValueError("Inconsistent active build. Review recovery instructions before switching.")
    return build.name, sha


def health():
    """Never send a token, follow redirects or read the live dashboard."""
    connection = http.client.HTTPConnection("127.0.0.1", 17846, timeout=1)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        if response.status == 200 and json.loads(response.read(512)) == {"app": "DJI Library 2"}:
            return True
    except ConnectionRefusedError:
        return False
    except (OSError, http.client.HTTPException, ValueError):
        pass
    finally:
        connection.close()
    raise ValueError("Port 17846 is busy or unrecognized. Leave the process alone.")


def check(online=False, verify=None):
    revision = check_checkout()
    installed = installation()
    if verify is not None and (not manage.TAG.fullmatch(verify) or not installed or installed[0] != verify):
        raise ValueError("Requested version is not active.")
    running = health()
    if running and not installed:
        raise ValueError("An unmanaged service is running. Leave it untouched.")
    print(f"Checkout {revision} · Python {sys.version.split()[0]} · origin {PROJECT}")
    if installed:
        print("Installed", *installed)
        print("Previous", manage.previous() or "none")
    else:
        print("Fresh Mac setup. No launcher or app state found.")
    print("Service", "responding" if running else "stopped")
    if online:
        if not installed and git("status", "--porcelain"):
            raise ValueError("Preserve local changes. Use a clean checkout for the first install.")
        tag, sha = published()
        print("Published", tag, sha)
        if installed and installed[0] == tag and installed[1] != sha:
            raise ValueError("The installed build differs from the published commit.")
        if not installed:
            print("For a requested first install, run")
            print(f"python3 -B manage.py install --version {tag}")
            print('open "$HOME/Applications/DJI Transfer.app"')
            print(f"python3 -B scripts/doctor.py --verify {tag}")
    if verify is not None:
        if git("rev-parse", "--verify", "refs/tags/" + verify) != installed[1]:
            raise ValueError("Installed commit differs from the checkout's tag.")
        for _ in range(20):
            if running:
                break
            time.sleep(1)
            running = health()
        if not running:
            raise ValueError("No healthy service on port 17846. See docs/SETUP.md.")
        print("Verified active version, commit and local service.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Check the public GitHub release, tag and Actions")
    parser.add_argument("--verify", metavar="TAG", help="Verify installed markers against a local tag and wait for /health")
    args = parser.parse_args()
    try:
        check(args.online, args.verify)
    except ValueError as error:
        sys.exit(str(error))
    except (OSError, subprocess.SubprocessError, RuntimeError, KeyError, TypeError, http.client.HTTPException):
        sys.exit("Cannot verify setup. Check Git, local tags, app version pointers and GitHub access. See docs/SETUP.md.")
