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
.venv/bin/python demo.py
```

Use the demo on port 17847 for UI work. It is read-only. Review the day cards, row actions, queue, narrow layout and stale states. The real port 17846 can contain sensitive data and active work. Do not run the production entry point as a test. The optional ZIP64 check needs substantial free disk space. Details are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Changes that deserve particular care

- Preserve file identity checks, path restrictions and atomic installation. Keep sidecars associated. A matching basename cannot prove that two files are identical.
- Distinguish queued documents, estimated bytes, confirmed recordings and restored hashes. Never infer verified delivery from a read offset, a UI progress percentage or an account label.
- Deletion needs explicit intent for a particular scope. Preview the plan and recheck identity at execution. Retain the separate last-copy challenge. Never add cleanup to a background worker.
- Preserve loopback binding, host checks, per-launch token and POST origin checks. Never log credentials, Telegram histories, request bodies or paths from a real library.
- Read [architecture](docs/ARCHITECTURE.md) before changing persistence. Keep old metadata readable during downgrade. Test both activation and rollback.
- Keep runtime paths in `manage.RUNTIME` in sync with imports and static assets. For new modules add an installer test. Changes should be safe on a clean account with no camera and no credentials.

## Shipping

Update the first entry in [CHANGELOG.md](CHANGELOG.md) with user-visible changes and any migration notes. Review staged paths and content. Push only when authorized. Prefer a PR against `main`. Each passing push to main gets a release via Actions. Never recycle a tag, overwrite a release or rewrite shared history. Check the workflow and public release before reporting a version as available. Record tests, limitations, the changed files and rollback instructions in the handoff.
