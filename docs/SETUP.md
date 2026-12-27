# Set up DJI Transfer

## On a fresh Mac

1. Check `git --version`, `python3 --version` and `python3 -m venv --help`. If macOS prompts for developer tools, install them through the system prompt. Python 3.11 or 3.12 is the recommended development environment.
2. Choose a normal source directory. Avoid putting your checkout in the camera, Downloads, Movies/DJI or Application Support.
3. Run the installer from the checkout.

```sh
mkdir -p "$HOME/Developer"
cd "$HOME/Developer"
git clone https://github.com/salfetka8387/dji-transfer.git
cd dji-transfer
python3 manage.py list
python3 manage.py install
open "$HOME/Applications/DJI Transfer.app"
```

4. Verify the local service with `curl --fail http://127.0.0.1:17846/health`. Open the dashboard and confirm that the version button matches the installed release. An empty library is expected on a new machine. Select English, 简体中文 or Русский in the top bar. This choice is local to your browser.
5. Grant access only to folders or removable volumes you intend to use when macOS asks. The app detects connected external volumes with a DCIM folder and relevant camera files.
6. Try one expendable file with a matching LRF before scheduling a full shoot. [Walk through the transfer](WORKFLOW.md).

The local launcher is built from source. It is a per-user app without a notarized binary distribution. Keep Gatekeeper enabled. Review source changes before installing.

## Two Macs

| Travels via Git | Stays private on each Mac |
| --- | --- |
| Source, guides, tests, sample UI, release tags | Camera originals, previews, library index, downloads, transfer queue, API credentials and account sessions |

Use the same repository on both computers. Open the checkout in Codex and begin each change from a fresh branch. Keep the private state directory out of Git, file-sync conflicts and shared folders. Never run two machines against the same physical card at once.

**Telegram Desktop** is the default handoff, designed for Telegram Premium with an app cap of 3.9 GB per file and a target of 3.8 GB per volume. Sign in on each Mac separately. It does not automatically recreate a remote index from an existing Desktop account. A new Mac cannot infer the contents of all past Desktop groups from Git. Open Telegram in the dashboard, save the private DJI index and import it on the second Mac. Alternatively, import a Saved Messages JSON export or connect the optional API for a fresh index. These imports do not copy login details or verification receipts. Before a new bulk upload, check for already archived names to avoid duplicate sends.

**Optional Telegram API** is a separate mode. If you choose it, configure your own API ID, API hash and sign-in inside the local app. Sync lists DJI documents in Saved Messages and can take time on a large history. Keep the sign-in code and two-step password out of chat. Never transfer the account file between machines.

## Where things live

| Location | Purpose |
| --- | --- |
| `~/Applications/DJI Transfer.app` | Launcher built on this Mac |
| `~/Library/Application Support/DJI Transfer/` | Catalog, queue, logs, session and private staging |
| `versions/<tag>/` inside that folder | One build with its own Python environment |
| `current` and `previous` inside that folder | App version pointers |
| `~/Movies/DJI/` | Local library |
| `~/Downloads/Telegram Desktop/` | Desktop downloads |
| `~/Movies/DJI Transfer/Входящие/` | Alternate inbox |

## Troubleshooting

- **No published release** — check [Actions](https://github.com/salfetka8387/dji-transfer/actions) for the first passing main build. You can run the synthetic demo from a checkout meanwhile.
- **Port in use** — inspect `lsof -nP -iTCP:17846 -sTCP:LISTEN`. An older unmanaged instance may already be serving your library. Finish all jobs before closing it. The installer refuses to replace an unknown launcher.
- **Camera missing** — confirm the card is mounted in Finder and contains readable media in DCIM. Check Files and Folders permissions, then refresh.
- **Desktop restore waits** — check the exact filename, duplicate suffixes and destination. Wait for downloads to finish before retrying.
- **Update fails** — review the local `update.log`, then read [recovery](VERSIONS.md). Share only sanitized errors.
- **No GitHub write access** — public cloning and release installation need no owner login. To contribute, sign in to GitHub on that Mac and submit a branch or fork through a pull request.

## Existing installations

An earlier locally developed build can share the state directory. Finish all transfers, back up private metadata locally, then stop the old service before switching launchers. Keep the original launcher until the new build opens the same library. Do not copy the old application folder into a checkout.
