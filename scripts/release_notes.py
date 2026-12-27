"""Read the three changelogs and render one GitHub release for a tested revision."""
from datetime import date
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/salfetka8387/dji-transfer"
# Suffix, language, script, links, installation and rollback guidance.
LANGUAGES = (
    ("", "English", r"[a-zA-Z]", "Guide", "Changelog",
     "Finish all jobs first. Use the sidebar to update or run the install commands below from a clone.",
     "Return to the previous local build"),
    (".ru", "Русский", r"[А-Яа-яЁё]", "Руководство", "История изменений",
     "Дождитесь завершения всех задач. Обновитесь через боковую панель или выполните команды установки ниже из папки репозитория.",
     "Вернуться к предыдущей локальной версии"),
    (".zh-CN", "简体中文", r"[\u4e00-\u9fff]", "使用指南", "版本记录",
     "请等待所有任务结束，然后在侧栏中更新，或在克隆的项目目录中运行下方安装命令。",
     "回退到本机的上一版本"),
)
HEADER = re.compile(r"(\d{4}-\d\d-\d\d) · (.+?) <!-- release: ([a-z0-9]+(?:-[a-z0-9]+)*) -->")


def sections(text):
    """Only second-level headings separate entries. The last section describes build history."""
    entries = []
    for part in re.split(r"(?m)^## ", text)[1:]:
        heading, _, body = part.strip().partition("\n")
        entries.append((heading, body.strip()))
    return entries


def previous_logs(base):
    """Read only tracked logs. The first multilingual release has an English-only base."""
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", base + "^{commit}"], cwd=ROOT, text=True
    ).strip()
    paths = subprocess.check_output(
        ["git", "ls-tree", "--name-only", commit], cwd=ROOT, text=True
    ).splitlines()
    if "CHANGELOG.md" not in paths:
        raise ValueError("Missing English changelog at the base revision")
    return {path: subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT, encoding="utf-8")
            for path in paths if path in {f"CHANGELOG{s}.md" for s, *_ in LANGUAGES}}


def latest(root=ROOT, previous=None):
    """Require one fresh, aligned entry per language while preserving published history."""
    entries = []
    reference = None
    translated = set()
    for suffix, _, script, *_ in LANGUAGES:
        name = f"CHANGELOG{suffix}.md"
        history = sections((root / name).read_text(encoding="utf-8"))
        if len(history) < 2:
            raise ValueError(f"{name}: expected a release entry and build history")
        heading, body = history[0]
        match = HEADER.fullmatch(heading)
        if not match:
            raise ValueError(f"{name}: expected a date, title and release key (see docs/VERSIONS.md)")
        day, title, key = match.groups()
        date.fromisoformat(day)
        bullets = [line for line in body.splitlines() if line.strip()]
        if not bullets or any(not line.startswith("- ") for line in bullets):
            raise ValueError(f"{name}: write each change as a single Markdown bullet")
        for line in [title, *bullets]:
            prose = re.sub(r"`[^`]*`|https?://\S+", "", line)
            if line in translated or not re.search(script, prose) or re.search(r"\b(TODO|TBD|FIXME)\b", prose):
                raise ValueError(f"{name}: missing translation or placeholder in {line!r}")
            translated.add(line)
        if any(f"<!-- release: {key} -->" in h or b == body for h, b in history[1:]):
            raise ValueError(f"{name}: duplicate release key or repeated notes")
        # Check order, bullet counts and inline commands even in the older, unkeyed entries.
        shape = [(re.findall(r"<!-- release: (.+?) -->", h),
                  [re.findall(r"`([^`]+)`", line) for line in b.splitlines() if line.startswith("- ")])
                 for h, b in history]
        signature = (day, key, shape)
        if reference is not None and signature != reference:
            raise ValueError(f"{name}: dates, keys, bullets or inline code differ across languages")
        reference = signature
        if previous is not None and name in previous:
            old = sections(previous[name])
            # The final build-history guide can evolve. Shipped release entries stay intact.
            if history[1:-1] != old[:-1]:
                raise ValueError(f"{name}: prepend one new entry to the last published changelog")
        entries.append((title, body))
    return entries


def render(tag, sha, root=ROOT):
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Expected a version tag and full commit SHA")
    source = f"{REPO}/blob/{sha}"
    blocks = []
    for locale, (title, body) in zip(LANGUAGES, latest(root)):
        suffix, language, _, guide, log, install, rollback = locale
        blocks.append(f"""## {language} · {title}

{body}

{install}

{rollback} → `python3 manage.py rollback`

[{guide}]({source}/README{suffix}.md) · [{log}]({source}/CHANGELOG{suffix}.md)""")
    blocks.append(f"""## Install · Установка · 安装

```sh
python3 manage.py install --version {tag}
open "$HOME/Applications/DJI Transfer.app"
```

[Git · {sha[:12]}]({REPO}/commit/{sha})""")
    return "\n\n".join(blocks)


if __name__ == "__main__":
    print(render(*sys.argv[1:]))
