"""Generate notes for the precise revision that passed both macOS test runs."""
from pathlib import Path
import sys
tag, sha = sys.argv[1:]
notes = Path("CHANGELOG.md").read_text().split("## ")[1].split("\n",1)[1].strip()
print(f"""### DJI Transfer for macOS

{notes}

### Install this revision

From a clone of the project, run the following in Terminal.

```sh
python3 manage.py install --version {tag}
open "$HOME/Applications/DJI Transfer.app"
```

Already installed? Choose **DJI Transfer** in the sidebar to update. Finish the queue first. To switch back to the previous local build, run `python3 manage.py rollback`.

[Setup guide](https://github.com/salfetka8387/dji-transfer/blob/{sha}/docs/SETUP.md) · [Changes](https://github.com/salfetka8387/dji-transfer/blob/{sha}/CHANGELOG.md) · [Tested revision](https://github.com/salfetka8387/dji-transfer/commit/{sha})
""")
