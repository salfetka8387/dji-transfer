# Contribute to DJI Transfer

A small reproducible case is the best place to start. We especially welcome field reports from camera owners, accessibility feedback, translators and people who build dependable storage tools.

## Pick a first task

Browse the [roadmap](ROADMAP.md) and [open issues](https://github.com/salfetka8387/dji-transfer/issues). Comment with your plan and how you will verify it. If your idea affects cleanup, credentials, the archive format or multiple Macs, describe the failure cases before implementation.

## Build and test

On a new Mac, clone [DJI Transfer](https://github.com/salfetka8387/dji-transfer) into a development folder and open the checkout in Codex. Read [AGENTS.md](AGENTS.md) first. Development and [app installation](docs/SETUP.md) are independent. The tests use generated data and a temporary server. Leave the real dashboard on port 17846 alone.

Use Git and Swift from Xcode Command Line Tools (`xcode-select --install` if missing), Python 3.9+ with `venv` and pip (prefer 3.11 or 3.12), Node.js 22+ with npm, and Google Chrome in `/Applications`. Verify the origin and working tree privately. Redact credentials from remote URLs. Preserve uncommitted work and use a separate branch from the latest upstream main. Run these commands from the root of a fresh clone of this repository.

```sh
git fetch origin main --tags
git switch --no-track -c feature/my-change origin/main
python3 -B scripts/check_all.py --setup
```

Setup creates or reuses the local `.venv`, installs the Python requirements and runs all checks. It reuses the CI version of Playwright if Node can already resolve it, including through `NODE_PATH`. Otherwise it installs that version with npm under `.venv/browsercheck`. Allow network access for setup. If an existing environment is broken, keep it intact and use a clean checkout.

For each subsequent change, run `python3 -B scripts/check_all.py` offline. Before a release, use `python3 -B scripts/check_all.py --base "$base"` with the [last published tag](docs/VERSIONS.md#prepare-a-release) to verify a fresh entry in each changelog. Omit `--base` when checking the already released version.

The runner stops on the first failure. It checks the release payload, Python tests, JavaScript syntax and dashboard tests, Swift helper and `.venv/bin/python -B scripts/check_day.py`. Chrome checks Russian, English and Simplified Chinese at eight widths, restores synthetic split archives and a sidecar, verifies the bytes and exercises removal safeguards on disposable files. No camera, Telegram account or personal Downloads folder is required.

### Inspect the demo

Run `.venv/bin/python -B demo.py`, open [the read-only demo](http://127.0.0.1:17847/) and press Control-C when finished. For new screenshots only, run the following command in a second terminal from the same checkout. It rewrites demo images under `assets/`. Review the diff before committing.

```sh
NODE_PATH="$PWD/.venv/browsercheck/node_modules${NODE_PATH:+:$NODE_PATH}" node scripts/preview.cjs
```

For multipart changes, consider `.venv/bin/python tests/zip64_check.py`. It writes a synthetic file larger than 4 GiB plus an archive and restore output. The script checks free space first. Use a machine with at least 20 GB available. Routine tests work with much smaller fixtures.

## Submit a focused PR

1. Add a test that covers the behavior and explain what can go wrong.
2. Keep local data and accounts outside your diff. Review `git diff --cached --stat` and the actual staged changes.
3. Include synthetic screenshots for UI changes. Follow the [release checklist](docs/VERSIONS.md#prepare-a-release) for every PR. Add the same changes in English, Russian and Simplified Chinese to all three changelogs. Update all affected README editions and check the translations side by side.
4. Review incomplete and completed file counts, list scrolling and confirmation dialogs in all three languages. A real Telegram receipt still requires a separate review in Saved Messages.
5. Open a pull request. Explain installation, verification and reversal. Wait for the macOS jobs.
6. After a merge, verify the release target and test upgrade and rollback on a disposable installation.

## How the owner can help

Prioritize issues, provide anonymized filename patterns and approximate sizes, confirm which camera models you can test, and review English, Russian and Simplified Chinese terminology. A short description of the expected outcome helps more than a full transfer log.

## Community expectations

Be specific, kind and respectful of the people whose footage might appear in a report. Keep reviews about the change. Respect privacy requests immediately. See [security guidance](SECURITY.md). The repository is public for review and collaboration. No open-source license has been selected. Please discuss redistribution and licensing with the owner before contributing substantial third-party material.

## Measure test coverage

Use the development environment. The coverage tool is optional for local runs and is never installed in the app.

```sh
.venv/bin/python -m pip install coverage==7.10.7
.venv/bin/python -B -m coverage run --branch --source=. --omit=".venv/*,tests/*,test_*.py,scripts/*" -m unittest discover
.venv/bin/python -m coverage report -m
```

## Measure batch import

Run `.venv/bin/python -B scripts/benchmark.py --clips 80 --rounds 3` in the checkout. This offline benchmark imports 80 synthetic recordings and their LRF files into a temporary library with 400 other catalog entries. It verifies every output byte and reports the median elapsed time and full scan count. Compare the same script and settings on the same Mac. It measures catalog overhead with tiny files and cannot predict SD card or Telegram throughput.
