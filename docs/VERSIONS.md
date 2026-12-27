# Versions and recovery

## Prepare a release

Use one reviewed commit per release. Include its code, tests, documentation and required public assets. Every release, including a documentation or automation update, needs a new entry in [English](../CHANGELOG.md), [Русский](../CHANGELOG.ru.md) and [简体中文](../CHANGELOG.zh-CN.md). Update the [English](../README.md), [Russian](../README.ru.md) and [Simplified Chinese](../README.zh-CN.md) guides together when instructions change.

Prepend the entry below the language links. Give it an ISO date, a translated title and a new shared key. Keep each change on one bullet line in the same order across languages. Describe the user impact of additions, fixes and removals. Call out limitations, required actions, migrations and rollback risks where relevant. Preserve command names, inline code and quantities. Review the meaning in all three languages before publishing.

```markdown
## 2026-12-28 · Faster day restore <!-- release: faster-day-restore -->

- Restore each recording as soon as all of its parts are available.
```

Run the [full local checks](../AGENTS.md#local-checks) and compare with the last published tag before submitting. Use the actual tag from Git history. Actions assigns the next version number.

```sh
git fetch origin main --tags
base=$(git describe --first-parent --tags --abbrev=0 --match 'v[0-9]*.[0-9]*.[0-9]*' origin/main)
.venv/bin/python -B scripts/check_release.py --base "$base"
git diff --cached --check
git diff --cached --stat
git diff --cached
```

Stage explicit paths and exclude credentials, local state, media and real screenshots. If a build failed before publication, keep its changes in the single pending entry and include the repair. Keep published entries in place. Pull requests and pushes to `main` check the new entry against the latest reachable release tag on the base revision. The check compares dates, release keys, bullets and inline code. It can detect missing text and common placeholders. A reviewer must check translation accuracy.

Use a PR for contributions. An authorized maintainer can fast-forward `main` after checking the expected parent and full diff. If the branch advances, integrate it and rerun the checks. Never force-push. Keep GitHub Actions pinned to verified full commit IDs and limit write permission to the publication job.

## From commit to release

| Event | Result |
| --- | --- |
| Push any branch | The commit SHA identifies the exact source. A numbered Actions run checks it. |
| Pull request | Two Python versions on macOS check offline behavior. Chrome restores a synthetic day. No release is published. |
| Push to main, all checks pass | The release job targets the tested commit with a new `v0.1.N` tag and release notes. |
| Test failure | The revision remains in Git. Installed clients keep their existing version. |
| Manual check | Runs the checks without publishing a build. |

The current series uses the workflow run number as the patch number. Gaps are intentional. During a major or minor upgrade, update the prefix in the workflow and publication script together, keep the previous tags in place and document state compatibility.

Let Actions create the release from the exact tested SHA. The installer reads lightweight Git tags directly, so never push a version tag by hand. The publication job checks the tag target, published status and complete multilingual notes on creation and retry. A conflict stops the job. Never move tags or overwrite published notes. Verify the remote tree, both jobs and the public release before reporting success. If verification fails after tag creation, report the tag and the specific failure immediately because the updater may already see that tag.

The first attempt runs on macOS 15. If the macOS job expires in the runner queue, choose **Re-run failed jobs** in Actions. A retry uses macOS 26 for the same revision and keeps the same build number. Both images run the full test suite. The end-to-end test uses a disposable folder, a loopback server and Chrome with a fresh profile.

- [All releases](https://github.com/salfetka8387/dji-transfer/releases)
- [Build results](https://github.com/salfetka8387/dji-transfer/actions/workflows/release.yml)
- [Main history](https://github.com/salfetka8387/dji-transfer/commits/main/)

## On your Mac

Click the **DJI Transfer · v…** button near the bottom of the sidebar. Check the published version, finish pending work, then choose **Обновить** to update or **Вернуть** to switch to the previous release. An update is a user-initiated action. A developer checkout is independent of the installed build.

Run the check from a cloned checkout. For [existing installations](SETUP.md#existing-installations), check pending work before restarting a stopped service. Set the shell variable `tag` to the exact published version printed by the check before running an update.

```sh
python3 -B scripts/doctor.py --online
# After confirming the queue is idle, use the published tag from the check.
python3 -B manage.py update --version "${tag:?Set tag to the verified release first}"
```

To switch back to the previous installed build, even without internet, use the following command.

```sh
python3 manage.py rollback
```

For a specific release, set `tag` to an existing verified release from the list first. A release missing locally needs an internet connection.

```sh
python3 -B manage.py rollback --version "${tag:?Choose a verified release tag first}"
```

The installer resolves a versioned tag, compares its commit ID with the fetched commit, copies an explicit list of runtime files, installs pinned dependencies into a separate environment and smoke-tests imports. It rechecks whether the current service can stop before switching. A startup failure triggers an attempt to restart the prior build. An installed build keeps its Python dependencies, so leave the base Python installation available.

## Recover a bad change for everyone

1. Identify the last working tag and the first bad commit. Reproduce with generated data.
2. Make a repair branch from main. Revert the offending change or submit a patch, including a regression test.
3. Update all three changelogs, review the diff and merge through a pull request.
4. Confirm both macOS test runs and the release page. Clients can now update to a higher version.

Keep the local catalog backed up separately. Switching code cannot reconstruct missing media or roll back remote changes. Never remove a release directory while it is active, referenced by the previous pointer or running a transfer.
