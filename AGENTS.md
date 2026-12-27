# Codex guide · DJI Transfer

The dashboard runs on the user's Mac. Work on the checkout, keep live state private and test with generated media. Read the user's current request first. Respond in their language. Write repository docs, issue descriptions and release notes in English. The UI supports Russian, English and Simplified Chinese. Add UI labels to the translation catalog in web/app.js and check all three languages in the synthetic demo. Keep README.md and README.zh-CN.md consistent.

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
node --check web/app.js
node --test scripts/test_*.cjs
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

Write an automated regression test for every fix and cover new behavior before release. Keep each shipped change traceable to a new numbered release. Update the first entry in [CHANGELOG.md](CHANGELOG.md) with user-visible changes and any migration notes. Review staged paths and content. Push only when authorized. Prefer a PR against `main`. Each passing push to main gets a release via Actions. Never recycle a tag, overwrite a release or rewrite shared history. Check the workflow and public release before reporting a version as available. Record tests, limitations, the changed files and rollback instructions in the handoff.

### Shipping changes for the maintainer

For every maintainer-authorized DJI Transfer fix or feature, ship source, documentation, tests, required public assets and changelog together. Make a new commit for each release and publish the reviewed changes to this project's GitHub repository. Keep Git as the source of truth across Macs. For contributions use a pull request. For maintainer work with direct publishing authorization, use a fast-forward push to main or an authenticated GitHub integration with an expected parent. Confirm that the remote tree matches the tested checkout, the workflow passes and the release tag resolves to the exact commit before calling the release available. If blocked, report the commit and pending check. Never publish private runtime data, test captures from a real library or unrelated workspace files.
