"""Validate the release payload and relative documentation links offline."""
import re
import sys
from pathlib import Path
from xml.etree import ElementTree
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from manage import RUNTIME

for name in RUNTIME:
    file = root / name
    assert file.is_file() and not file.is_symlink(), name
for file in [*root.glob('*.md'), *root.glob('docs/*.md')]:
    for link in re.findall(r'\]\(([^)#\s]+)', file.read_text()):
        if '://' not in link:
            assert (file.parent / link).exists(), (file, link)
for image in [root/'web/icon.svg', *root.glob('assets/*.svg')]:
    ElementTree.parse(image)
print(f"Validated {len(RUNTIME)} runtime paths, documentation links and SVGs.")
