# Roadmap · help wanted

The most useful improvements protect a recording, reduce manual work or make a stalled transfer easier to understand. These are proposals. See the [issue tracker](https://github.com/salfetka8387/dji-transfer/issues) for active work.

| Priority | Project | A useful first deliverable | Completion check |
| --- | --- | --- | --- |
| 1 | Portable Desktop receipts | Model queued, sent and checked states without relying on a particular Telegram window | A hidden chat, reordered messages and partial group never produce a false confirmation |
| 1 | Recovery rehearsal | Add a one-recording restore test to a disposable destination | A missing part or incorrect digest fails visibly and leaves every source untouched |
| 1 | Two-Mac catalog handoff | Specify a portable, reviewable manifest with names, sizes and digests | Import deduplicates safely and rejects private paths, secrets and stale account references |
| 2 | Language polish | Review English and Simplified Chinese copy and add a locale with tests | Users can switch languages without losing their selected day or queue position |
| 2 | Camera compatibility | Collect synthetic filename patterns per camera and firmware | Tests cover mixed sidecars, missing time metadata, long clips and duplicate stems |
| 2 | Storage forecasting | Show the maximum working space per recording before starting a batch | The estimate accounts for originals, temporary volumes, interrupted work and reserve space |
| 3 | Accessible progress | Make status, stage and location changes legible by keyboard and VoiceOver | Progress remains meaningful with color removed and at larger type sizes |
| 3 | Distribution | Add a reproducible signed app build with an independently verifiable release manifest | Installation, upgrade and rollback pass on a clean Mac |

## Ways to help without writing code

- **Camera owners** can share camera model, firmware and invented filename examples with real extensions.
- **Editors** can describe the first place a restore workflow becomes confusing.
- **Translators** can review status names, especially the distinction between sending and verification.
- **Maintainers** can test a release on a second Mac and record steps to reproduce installation problems.

Use the [contribution guide](CONTRIBUTING.md) to get started. For sensitive reports follow [the private reporting procedure](SECURITY.md).
