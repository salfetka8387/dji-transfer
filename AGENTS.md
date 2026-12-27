# DJI Transfer · start here

This repository contains a macOS app for camera footage. It groups originals and LRF sidecars by shooting day, copies and verifies them, hands off albums to Telegram Desktop or the optional API, and restores split archives. A local Python service owns the queue. A browser shows the dashboard. Reply in the user's language.

## First session on another Mac

Assume no chat history and no shared installation. The canonical repository is [salfetka8387/dji-transfer](https://github.com/salfetka8387/dji-transfer). Use this checkout as the project root. A GitHub-only session can read and change code. App installation, launch and macOS checks require a local session on the intended Mac.

1. Read the request. Access alone authorizes orientation. Leave the app, accounts, media and remotes untouched unless the user requests work on them. For orientation summarize the current project, the last release and what this Mac needs.
2. Inspect `git status -sb`, `git log -3 --oneline --decorate` and the latest [changelog](CHANGELOG.md). Verify the origin privately. Preserve all uncommitted changes, worktrees and local branches. Never print a credential-bearing URL. Fetch `git fetch origin main --tags` from the expected repository when starting authorized development or preparing a release installation. Keep the checkout revision, published tag and installed version distinct.
3. Pick the path below. Read the linked guide for that task before acting. Avoid hardcoded usernames, install versions, previous chat assumptions and machine-specific tool locations.

| User's goal | What to do |
| --- | --- |
| Install on a new Mac | Read [setup](docs/SETUP.md) ([Русский](docs/SETUP.ru.md) · [简体中文](docs/SETUP.zh-CN.md)). Run `python3 -B scripts/doctor.py --online`. For a fresh Mac, use the exact versioned commands it prints. Verify the tag, commit, local health and sidebar. Never use the development entry point to install. |
| Inspect or update an existing app | Start with `python3 -B scripts/doctor.py`. Check [existing installations](docs/SETUP.md#existing-installations) and [recovery](docs/VERSIONS.md). Keep the rollback target and wait for idle work. Opening a stopped app can resume previous jobs. Never kill the service to force an update. |
| Explain a transfer or restore | Read [the field guide](docs/WORKFLOW.md). Establish the source, selection, destination, remaining space and verification method. Keep real media operations separate from setup, testing and Git work. |
| Fix, extend or review | Read [architecture and source map](docs/ARCHITECTURE.md), [contributing](CONTRIBUTING.md) and [privacy](SECURITY.md). Start a separate branch from current `origin/main` for changes. Find the matching functions and tests, reproduce with generated data and add regression cases. |
| Publish an authorized version | Follow [the release policy](docs/VERSIONS.md) and the checklist below. If there is no write access, preserve the work and identify the exact missing permission. |

## Two Macs

Git carries code, tests, documentation and release history. Each Mac owns its library, queue, credentials, verification evidence and previous build. Never copy private application state, logs or sessions between machines. Sign in separately. An API login starts an index sync. Explain private index import only when relevant. Importing a list cannot certify delivery or authorize cleanup.

## Local checks

From the repository root on a Mac, use `python3 -B scripts/check_all.py --setup` for the first development run. This prepares the local environment and runs the suite. See [prerequisites](CONTRIBUTING.md#build-and-test). Installing the end-user app needs no development environment.

- For subsequent changes run `python3 -B scripts/check_all.py`. It runs the release checks, Python suite, JavaScript syntax and tests, Swift self-test and the full three-language Chrome rehearsal. It exits on failure.
- Before a new release use `python3 -B scripts/check_all.py --base "$base"` with the [last published tag](docs/VERSIONS.md#prepare-a-release). Omit `--base` when verifying an already released checkout.
- For interactive review start `.venv/bin/python -B demo.py`, inspect the read-only [synthetic dashboard](http://127.0.0.1:17847/) and stop only that process when done. Check day cards, row actions, queue and stale states. The real port 17846 can contain private data and active jobs. Never run `dji_transfer.py` or scan connected cards as a test. Use the optional ZIP64 test for multipart changes when space permits.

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

## Verification and removal

Verify during transfer. Save the digest and file identity together. Never introduce a full media read into deletion. Reject changed or missing evidence. Keep removal as **Delete** followed by **Confirm deletion**. Run a confirmed removal in the local service and show its measured progress and result on the dashboard after a tab closes. Never retry an interrupted deletion automatically. Test tab closure, counters, partial failure and missing proof with generated files.

## Required for every release

Maintain the UI, README, setup guide, changelog and GitHub release notes in English, Russian and Simplified Chinese. Keep all affected editions in sync. Use English for internal engineering guides and issue descriptions. Add UI labels to the translation catalog in `web/app.js` and exercise all three languages.

1. Start from the latest `origin/main` of `salfetka8387/dji-transfer`. Keep Git as the source of truth across Macs. Work on a separate branch, preserve unrelated work and check the remote again before publishing.
2. Add regression tests for every fix and new behavior. For every release, including documentation and automation changes, prepend one entry to [English](CHANGELOG.md), [Русский](CHANGELOG.ru.md) and [简体中文](CHANGELOG.zh-CN.md). Use the [release format](docs/VERSIONS.md#prepare-a-release). Cover each change, limitations, migrations and rollback implications in the same order. Review translation quality manually. Update all affected README editions together.
3. Run the full suite with the last published tag as the release base. Stop on any failure. Stage explicit project paths only. Inspect `git diff --cached --check`, `git diff --cached --stat` and the full staged diff for secrets, logs, account data, media, real library captures and unrelated files.
4. For contributions use a pull request. For each owner-authorized release publish one focused commit with source, tests, documentation, public assets and all three changelogs. Write a short English subject and include Russian and Simplified Chinese summaries in the body. Use a fast-forward push to `main` or the GitHub integration with the expected parent. If the remote changed, integrate the new work and retest. Never force-push, rewrite shared history, move a tag or overwrite a release.
5. Let Actions publish the numbered release. Verify the remote commit and tree against the tested checkout, both jobs, the lightweight tag and the public release text in all three languages. Report the commit, tag, links, checks, changed files, limitations and rollback path. For any delay report the exact pending or failed step. Keep installation separate and wait for an idle queue before switching builds.
