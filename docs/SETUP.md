# DJI Transfer on another Mac

[English](SETUP.md) · [Русский](SETUP.ru.md) · [简体中文](SETUP.zh-CN.md)

## Start with the task

Open a **local** Codex session on the destination Mac. Give it the [repository](https://github.com/salfetka8387/dji-transfer) or open the local checkout. A session with GitHub access alone can review the project. Installing and opening the app requires access to that Mac's terminal and desktop. [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/) live in [AGENTS.md](../AGENTS.md).

> Prepare DJI Transfer on this Mac from https://github.com/salfetka8387/dji-transfer. Read AGENTS.md. Check the environment, install the latest verified release if this is a fresh Mac, open it and verify the installation. Preserve existing work. Leave my media and Telegram account alone.

| Goal | First step | Done when |
| --- | --- | --- |
| Learn the project | Read [AGENTS.md](../AGENTS.md), [architecture](ARCHITECTURE.md) and the latest [changes](../CHANGELOG.md) | Explain the current version, open work and next step. Leave the Mac unchanged. |
| Install and open | Follow the checks below | The active tag and commit match, the local service responds and the dashboard opens. |
| Develop or test | Follow [Build and test](../CONTRIBUTING.md#build-and-test) in a separate branch | All checks pass with generated data. The installed app is untouched. |
| Use the app | Read [the transfer guide](WORKFLOW.md) | Explain source, destination and verification. Wait for a specific request before acting on real files. |
| Update, roll back or publish | Read [the version guide](VERSIONS.md) | Report the exact commit, version and checks. Treat publishing and installation as separate tasks. |

## On a fresh Mac

Use macOS, Git, Python 3.9+ with `venv` and `ensurepip`, and internet access to GitHub and PyPI. Python 3.11 and 3.12 match CI. For missing Apple developer tools, use `xcode-select --install` and let the user complete the system prompt. Chrome, Node, npm, a camera and a Telegram login are unnecessary for installing the app.

1. Check `git --version` and `python3 --version`. Clone only if there is no checkout. Keep source outside your camera, library, Downloads and Application Support.

```sh
mkdir -p "$HOME/Developer"
cd "$HOME/Developer"
git clone https://github.com/salfetka8387/dji-transfer.git
cd dji-transfer
```

2. From the checkout root read `AGENTS.md`. Inspect `git status -sb` locally. Preserve uncommitted work and use a clean clone for installation if the checkout is modified or unfamiliar. Verify the official origin before fetching. Keep any credentials in remote URLs private. For an existing trusted clone, fetch tags with `git fetch origin main --tags`. Only if `git branch --show-current` prints `main` and the working tree is clean, run `git merge --ff-only origin/main`. Confirm `git rev-parse HEAD` matches `git rev-parse origin/main`. On any other branch or mismatch, leave it alone and clone separately. Reread the instructions.

3. Run the read-only check. It inspects the checkout, app markers and the local health endpoint. With `--online` it compares the latest public stable release with local and remote Git tags and the successful GitHub Actions run. It never opens a media catalog, queue, Telegram session or log.

```sh
python3 -B scripts/doctor.py --online
```

4. Only on a fresh Mac, when installation and launch were requested, run the three commands printed by the check, one at a time. Stop on the first error. The first command pins `manage.py install --version` to the verified tag. It prepares the runtime in a private Python environment. The second command opens `~/Applications/DJI Transfer.app`. The third runs `scripts/doctor.py --verify` with the same tag. It compares `current/VERSION` and `current/COMMIT` with the tag and waits for the service.

5. Check that [the dashboard](http://127.0.0.1:17846/) opens and the sidebar version matches. The service identifies itself as `DJI Library 2` at `/health`. Health alone cannot identify the build. Avoid screenshots, page dumps and private filenames. Select English, Русский or 简体中文 in the top bar. The library may be empty. Launching the app starts local discovery of mounted cards and the library. Let the user choose any macOS folder permissions.

Report the installed tag, commit, service status and whether a previous version exists. No login, sync, real transfer or deletion is part of installation. Keep the base Python installation available. This per-user launcher is built locally. Leave Gatekeeper enabled.

## Existing installations

Run `python3 -B scripts/doctor.py` for a local check without contacting GitHub. An installed version, leftover app data, an unknown launcher or a busy port needs separate handling. Never overwrite a folder, terminate a service or reset a catalog to make setup pass.

- **Already installed.** Compare the active version with `--online`. If it is current, avoid reinstalling. Reopening an existing stopped service may resume queued transfers or pending downloads. Establish that it is safe before launching. Closing a browser tab does not stop the worker.
- **Update requested.** Finish transfers, checks, pending groups and Telegram sign-in. Resolve queue warnings. A stopped service cannot report whether work is idle. Once safe, run `python3 -B manage.py update --version TAG` using the verified tag in place of `TAG`. Open the launcher and run `python3 -B scripts/doctor.py --verify TAG`. Confirm the earlier version remains available.
- **Rollback requested.** With an idle queue and a known previous build, run `python3 -B manage.py rollback`. Verify the restored version. A first installation has no previous build. Switching versions cannot recover deleted media.
- **Unclear ownership or damaged state.** Leave it intact. Follow [recovery](VERSIONS.md) and report the specific blocker without private paths or log contents.
- **Interrupted first install.** A failed download can leave an app data folder, so the check stops. Only if you witnessed a clean first attempt, no launcher or version pointers were created and no service is running, fix the network or dependency problem and retry the original verified `python3 -B manage.py install --version TAG` command. Verify the tag again on GitHub first. Never remove the state folder or edit version links to retry. If the earlier state is uncertain, stop and report it.

## Two Macs

| Shared through Git | Private to each Mac |
| --- | --- |
| Source, guides, tests, generated illustrations and release tags | Media, previews, catalog, downloads, queue, verification records, credentials and sessions |

Sign in separately on each Mac. Keep app state outside Git and synced folders. Never use the same physical card from two machines at once. Before another batch, check what is already archived.

**Telegram Desktop** is the default. The app caps each outgoing file at 3.9 GB and targets 3.8 GB per volume. It cannot reconstruct all past albums just from a Desktop login. If requested, privately export the DJI index from the first Mac and import it on the second, or use a Saved Messages JSON export. Imports carry names, dates and sizes. Verification receipts and deletion rights stay on the original Mac.

**Optional Telegram API.** The user enters credentials directly in the local app. Successful login starts an index sync. Keep login codes, API secrets, two-step passwords and session files out of chat and Git. See [Desktop permissions and recovery](WORKFLOW.md#desktop-assistance).

## Where things live

| Location | Purpose |
| --- | --- |
| `~/Applications/DJI Transfer.app` | Local launcher |
| `~/Library/Application Support/DJI Transfer/` | Catalog, queue, logs, session and private staging |
| `versions/<tag>/` inside that folder | One build with its own Python environment |
| `current` and `previous` inside that folder | App version pointers |
| `~/Movies/DJI/` | Local library |
| `~/Downloads/Telegram Desktop/` | Desktop downloads |
| `~/Movies/DJI Transfer/Входящие/` | Alternate inbox |

## Troubleshooting

- **GitHub unavailable or tags disagree.** Check [releases](https://github.com/salfetka8387/dji-transfer/releases) and [Actions](https://github.com/salfetka8387/dji-transfer/actions/workflows/release.yml). Retry after connectivity, API limits or the pending job recover. Avoid installing an unverified tag. `manage.py list` lists Git tags and can show `dev` on an empty Mac.
- **Port occupied.** Inspect `lsof -nP -iTCP:17846 -sTCP:LISTEN` locally. Keep unknown processes running. Port 17847 is a separate synthetic demo.
- **Camera missing.** Check Finder, DCIM and the intended folder or removable-volume permissions. Refresh the dashboard.
- **Restore waiting.** Check exact filenames, duplicate suffixes and the destination folder. Let downloads finish before retrying.
- **No write access.** Public cloning and installation work without owner credentials. Use a fork or authorized branch for contributions. Never put tokens in clone URLs.
