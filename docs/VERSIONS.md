# Versions and recovery

## From commit to release

| Event | Result |
| --- | --- |
| Push any branch | The commit SHA identifies the exact source. A numbered Actions run checks it. |
| Pull request | Two Python versions on macOS check offline behavior. Chrome restores a synthetic day. No release is published. |
| Push to main, all checks pass | The release job targets the tested commit with a new `v0.1.N` tag and release notes. |
| Test failure | The revision remains in Git. Installed clients keep their existing version. |
| Manual check | Runs the checks without publishing a build. |

The current series uses the workflow run number as the patch number. Gaps are intentional. During a major or minor upgrade, raise the prefix in the workflow, keep the previous tags in place and document state compatibility. Re-running a successful job checks the existing target. It never moves a tag.

The first attempt runs on macOS 15. If the macOS job expires in the runner queue, choose **Re-run failed jobs** in Actions. A retry uses macOS 26 for the same revision and keeps the same build number. Both images run the full test suite. The end-to-end test uses a disposable folder, a loopback server and Chrome with a fresh profile.

- [All releases](https://github.com/salfetka8387/dji-transfer/releases)
- [Build results](https://github.com/salfetka8387/dji-transfer/actions/workflows/release.yml)
- [Main history](https://github.com/salfetka8387/dji-transfer/commits/main/)

## On your Mac

Click the **DJI Transfer · v…** button near the bottom of the sidebar. Check the published version, finish pending work, then choose **Обновить** to update or **Вернуть** to switch to the previous release. An update is a user-initiated action. A developer checkout is independent of the installed build.

The command-line equivalents work from a cloned checkout.

```sh
python3 manage.py list
python3 manage.py update
```

To switch back to the previous installed build, even without internet, use the following command.

```sh
python3 manage.py rollback
```

For a specific release, substitute a real tag from the list. A release missing locally needs an internet connection.

```sh
python3 manage.py rollback --version v0.1.1
```

The installer resolves a versioned tag, compares its commit ID with the fetched commit, copies an explicit list of runtime files, installs pinned dependencies into a separate environment and smoke-tests imports. It rechecks whether the current service can stop before switching. A startup failure triggers an attempt to restart the prior build. An installed build keeps its Python dependencies, so leave the base Python installation available.

## Recover a bad change for everyone

1. Identify the last working tag and the first bad commit. Reproduce with generated data.
2. Make a repair branch from main. Revert the offending change or submit a patch, including a regression test.
3. Update the changelog, review the diff and merge through a pull request.
4. Confirm both macOS test runs and the release page. Clients can now update to a higher version.

Keep the local catalog backed up separately. Switching code cannot reconstruct missing media or roll back remote changes. Never remove a release directory while it is active, referenced by the previous pointer or running a transfer.
