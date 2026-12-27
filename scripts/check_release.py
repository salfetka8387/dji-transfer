"""Validate the release payload, documentation and multilingual notes offline."""
import argparse
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from manage import RUNTIME
from scripts.release_notes import LANGUAGES, latest, previous_logs


def check(base=None):
    for name in RUNTIME:
        file = root / name
        assert file.is_file() and not file.is_symlink(), name
    for file in [*root.glob('*.md'), *root.glob('docs/*.md')]:
        for link in re.findall(r'\]\(([^)#\s]+)|(?:href|src)="([^"#\s]+)', file.read_text(encoding="utf-8")):
            target = link[0] or link[1]
            if '://' not in target:
                assert (file.parent / target).exists(), (file, target)
    for image in [root/'web/icon.svg', *root.glob('assets/*.svg')]:
        ElementTree.parse(image)
    for suffix, *_ in LANGUAGES:
        readme = root / f"README{suffix}.md"
        assert f"(CHANGELOG{suffix}.md)" in readme.read_text(encoding="utf-8"), readme
    latest(previous=previous_logs(base) if base else None)
    print(f"Validated {len(RUNTIME)} runtime paths, documentation links, SVGs and three changelogs.")
    if base:
        print(f"Verified a new release entry against {base}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Require a new entry relative to this published Git revision")
    check(parser.parse_args().base)
