"""Create a lightweight release tag once, then verify GitHub's published result."""
import json
import os
import subprocess

from scripts.release_notes import render


def api(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{{owner}}/{{repo}}/{endpoint}"]))


def publish(tag, sha):
    notes = render(tag, sha)
    ref = f"refs/tags/{tag}"
    existing = [r for r in api(f"git/matching-refs/tags/{tag}") if r["ref"] == ref]
    if not existing:
        subprocess.run(["gh", "release", "create", tag, "--target", sha,
                        "--title", f"DJI Transfer · {tag}", "--notes-file", "-"],
                       input=notes, encoding="utf-8", check=True)

    # The installer needs a lightweight tag. Never move a conflicting ref on retry.
    target = api(f"git/ref/tags/{tag}")["object"]
    if target["type"] != "commit" or target["sha"] != sha:
        raise ValueError(f"{tag} does not point directly to {sha}")
    release = api(f"releases/tags/{tag}")
    if release["tag_name"] != tag or release["draft"] or release["prerelease"]:
        raise ValueError(f"{tag} is not a public stable release")
    if (release["body"] or "").replace("\r\n", "\n").strip() != notes.strip():
        raise ValueError(f"{tag} release text differs from the reviewed notes")
    return release["html_url"]


if __name__ == "__main__":
    tag = f"v0.1.{os.environ['GITHUB_RUN_NUMBER']}"
    sha = os.environ["GITHUB_SHA"]
    url = publish(tag, sha)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"Verified [{tag}]({url}) at `{sha}` · English · Русский · 简体中文", file=summary)
