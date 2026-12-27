# Codex guide · DJI Transfer

The dashboard runs on the user's Mac. Work on the checkout, keep live state private and test with generated media. Read the user's current request first. Respond in their language. Maintain the UI, README, changelog and GitHub release notes in English, Russian and Simplified Chinese. Keep the three editions in sync in the same commit. Use English for internal engineering guides and issue descriptions. Add UI labels to the translation catalog in web/app.js and check all three languages in the synthetic demo.

## First session on another Mac

1. Read [setup](docs/SETUP.md), [the workflow](docs/WORKFLOW.md) and [the release policy](docs/VERSIONS.md). Confirm the expected origin, working tree and installed version. Keep uncommitted changes.
2. For installation, use `python3 manage.py list`, `python3 manage.py install` and `open "$HOME/Applications/DJI Transfer.app"`. Verify `curl --fail http://127.0.0.1:17846/health` and inspect the dashboard. Installation does not authorize an upload, sync or removal.
3. For development use a separate branch, project-local virtual environment and synthetic demo. Update from the current main branch before starting a new feature. Never overwrite someone else's in-progress branch.
4. Make sure the user understands that the two machines have independent catalogs. Use a separate Telegram login on each Mac. Do not copy sign-in data or publish a catalog.

## Local checks

```sh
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

Use the demo on port 17847 for UI work. It is read-only. Review the day cards, row actions, queue, narrow layout and stale states. The real port 17846 can contain sensitive data and active work. Do not run the production entry point as a test. The optional ZIP64 check needs substantial free disk space. Details are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Changes that deserve particular care

- Preserve file identity checks, path restrictions and atomic installation. Keep sidecars associated. A matching basename cannot prove that two files are identical.
- Distinguish queued documents, estimated bytes, confirmed recordings and restored hashes. Never infer verified delivery from a read offset, a UI progress percentage or an account label.
- Deletion needs explicit intent for a particular scope. Preview the plan and recheck identity at execution. Retain the separate last-copy challenge. Never schedule unconfirmed cleanup in a background worker.
- Preserve loopback binding, host checks, per-launch token and POST origin checks. Never log credentials, Telegram histories, request bodies or paths from a real library.
- Read [architecture](docs/ARCHITECTURE.md) before changing persistence. Keep old metadata readable during downgrade. Test both activation and rollback.
- Keep runtime paths in `manage.RUNTIME` in sync with imports and static assets. For new modules add an installer test. Changes should be safe on a clean account with no camera and no credentials.

## Required checks on every change

Always verify Russian, English and Simplified Chinese together, including fixes outside the UI. Run `.venv/bin/python -B scripts/check_day.py` with Chrome and Playwright alongside the unit tests. Check visible text, button labels, tooltips, accessible names, dates, counters, warnings, errors and confirmation words. Check scrolling and footer visibility on narrow and wide screens. Add regression coverage in every locale for changed flows. Never publish a release with a failing locale check. Use synthetic fixtures for every destructive test.

Keep day delivery and audit counters in original files, including sidecars. A ZIP set represents one original. A handoff or a manual delivery acknowledgment alone cannot enable removal. Require a completed check for every file in the selected scope at preview and at confirmation, including temporary files and cleanup during low-space transfers. Keep typed last-copy confirmation inside the final dialog.

For Telegram Desktop, keep one recording per album. Preserve outstanding groups across restart. Test the Swift helper with --test and keep the native boundary mocked in destructive and transfer tests. Never publish a real window capture or a private index. Review the automatic receipt gate, fallback and checked handoff in all three languages. A cached index cannot authorize removal.

## Shipping

Verify during transfer. Save the digest and file identity together. Never introduce a full media read into deletion. Reject changed or missing evidence. Keep removal as **Delete** followed by **Confirm deletion**. Run a confirmed removal in the local service and show its measured progress and result on the dashboard after a tab closes. Never retry an interrupted deletion automatically. Test tab closure, counters, partial failure and missing proof with generated files.

### Required for every release

1. Start from the latest `origin/main` of `salfetka8387/dji-transfer`. Keep Git as the source of truth across Macs. Work on a separate branch, preserve unrelated work and check the remote again before publishing.
2. Add regression tests for every fix and new behavior. For every release, including documentation and automation changes, prepend one entry to [English](CHANGELOG.md), [Русский](CHANGELOG.ru.md) and [简体中文](CHANGELOG.zh-CN.md). Use the [release format](docs/VERSIONS.md#prepare-a-release). Cover each change, limitations, migrations and rollback implications in the same order. Review translation quality manually. Update all affected README editions together.
3. Run all local checks above and the comparison with the last published tag in the release guide. Stop on any failure. Stage explicit project paths only. Inspect `git diff --cached --check`, `git diff --cached --stat` and the full staged diff for secrets, logs, account data, media, real library captures and unrelated files.
4. For contributions use a pull request. For each owner-authorized release publish one focused commit with source, tests, documentation, public assets and all three changelogs. Write a short English subject and include Russian and Simplified Chinese summaries in the body. Use a fast-forward push to `main` or the GitHub integration with the expected parent. If the remote changed, integrate the new work and retest. Never force-push, rewrite shared history, move a tag or overwrite a release.
5. Let Actions publish the numbered release. Verify the remote commit and tree against the tested checkout, both jobs, the lightweight tag and the public release text in all three languages. Report the commit, tag, links, checks, changed files, limitations and rollback path. For any delay report the exact pending or failed step. Keep installation separate and wait for an idle queue before switching builds.
