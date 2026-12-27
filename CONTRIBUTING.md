# Contribute to DJI Transfer

A small reproducible case is the best place to start. We especially welcome field reports from camera owners, accessibility feedback, translators and people who build dependable storage tools.

## Pick a first task

Browse the [roadmap](ROADMAP.md) and [open issues](https://github.com/salfetka8387/dji-transfer/issues). Comment with your plan and how you will verify it. If your idea affects cleanup, credentials, the archive format or multiple Macs, describe the failure cases before implementation.

## Build and test

Use a fork or an authorized feature branch. Start from a current main revision. The commands below assume a fresh checkout.

```sh
git switch -c feature/my-change
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest discover -v
.venv/bin/python -B scripts/check_release.py
for file in web/*.js; do node --check "$file"; done
node --test scripts/test_*.cjs
swift saved.swift --test
.venv/bin/python -B scripts/check_day.py
.venv/bin/python demo.py
```

The demo uses port 17847. Press Control-C to stop it. If Chrome and the optional Playwright package are installed, run `node scripts/preview.cjs` in a second terminal while the demo is open. The preview script accepts only the fixture port. Review any regenerated artwork before committing.

Run `.venv/bin/python -B scripts/check_day.py` with the same Chrome and Playwright installation for a full restore rehearsal. It starts its own temporary server, generates split ZIP files and a sidecar, verifies restored bytes and exercises the deletion prompts on disposable files. It requires no real camera, account or Downloads folder.

For multipart changes, consider `.venv/bin/python tests/zip64_check.py`. It writes a synthetic file larger than 4 GiB plus an archive and restore output. The script checks free space first. Use a machine with at least 20 GB available. Routine tests work with much smaller fixtures.

## Submit a focused PR

1. Add a test that covers the behavior and explain what can go wrong.
2. Keep local data and accounts outside your diff. Review `git diff --cached --stat` and the actual staged changes.
3. Include synthetic screenshots for UI changes. Follow the [release checklist](docs/VERSIONS.md#prepare-a-release) for every PR. Add the same changes in English, Russian and Simplified Chinese to all three changelogs. Update all affected README editions and check the translations side by side.
4. Open a pull request. Explain installation, verification and reversal. Wait for the macOS jobs.
5. After a merge, verify the release target and test upgrade and rollback on a disposable installation.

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

The dashboard test uses Node's built-in test runner. Run `.venv/bin/python -B scripts/check_day.py` on every change. The release checks exercise Russian, English and Simplified Chinese at eight dashboard widths, then check a scrollable file list and the confirmation dialog. Review the file counts with an incomplete group as well as a completed queue. A real Telegram receipt still requires a separate review in Saved Messages.

## Measure batch import

Run `.venv/bin/python -B scripts/benchmark.py --clips 80 --rounds 3` in the checkout. This offline benchmark imports 80 synthetic recordings and their LRF files into a temporary library with 400 other catalog entries. It verifies every output byte and reports the median elapsed time and full scan count. Compare the same script and settings on the same Mac. It measures catalog overhead with tiny files and cannot predict SD card or Telegram throughput.
