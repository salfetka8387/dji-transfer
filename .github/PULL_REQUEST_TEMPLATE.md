## Outcome

What changes for someone using the app in the field? Link the relevant issue.

## Verification

- [ ] I tested generated data or the read-only demo.
- [ ] I added regression coverage and ran the Python, JavaScript and Swift checks.
- [ ] I ran `scripts/check_day.py` in Chrome for English, Russian and Simplified Chinese.
- [ ] I added matching entries to `CHANGELOG.md`, `CHANGELOG.ru.md` and `CHANGELOG.zh-CN.md` and checked them against the last release with `scripts/check_release.py --base`.
- [ ] I reviewed all three translations, including any README changes, limitations and migration instructions.
- [ ] I checked the diff for credentials, private filenames and real media.
- [ ] I reviewed the behavior of existing catalogs, queued work and rollback.

## Risk and recovery

Describe what happens if the network drops, a volume disconnects or a part is missing. Include rollback instructions and redacted screenshots where useful.
