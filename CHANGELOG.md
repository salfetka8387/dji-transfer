# Release notes

[English](CHANGELOG.md) · [Русский](CHANGELOG.ru.md) · [简体中文](CHANGELOG.zh-CN.md)

## 2026-12-28 · Clearer deletion confirmation and progress <!-- release: visible-delete-confirmation -->

- Review which files will be deleted and from where. A late response can no longer replace a new selection. The confirmation field, errors and buttons stay visible as you scroll through the list.
- When you delete the last copy, the button stays disabled until you type the exact word shown in your language. A Telegram Desktop delivery mark alone cannot guarantee recovery.
- After confirmation, the dialog immediately shows that it is waiting for the local service. Reopen the dashboard to see how many files the service has deleted and the final result.
- No data migration is required. Wait for all jobs to finish before updating or rolling back. A rollback cannot restore deleted files.

## 2026-12-28 · Codex setup on a new Mac <!-- release: codex-first-run -->

- Open the project in Codex on another Mac. The English, Russian and Simplified Chinese setup guides cover first installation, existing jobs, updates and recovery.
- Run `python3 -B scripts/doctor.py --online` to check the local setup, release tag, commit and GitHub Actions before installing.
- Prepare the development environment and run the suite with `python3 -B scripts/check_all.py --setup`. Transfer tests now isolate the Downloads folder and Telegram progress checks.
- The installed app and catalog format are unchanged. No migration or app update is required.

## 2026-12-28 · Faster imports and safer recovery <!-- release: resilient-transfers -->

- Batch imports update each file in the catalog as it arrives. A final scan reconciles the library. Unchanged scans avoid rewriting the catalog. A failed volume probe no longer hides other cards.
- If the Mac cannot save the queue, the worker waits and retries the write. A failed queue command leaves the previous state intact. Updates and removal wait for the journal.
- Resume a split album after disconnecting the camera when the job already has a verified Mac copy of every required file. Telegram Desktop keeps its delivery checks. The optional API reuses verified parts only after checking the live messages.
- Restore interrupted downloads from validated data. An older split ZIP can resume with a matching local checkpoint and manifest. Unverified standalone downloads restart. Oversized responses, replaced files and linked temporary paths are rejected.
- Recover from a stalled dashboard request and invalid progress samples. A failed update preserves the rollback target. The installer can rebuild an interrupted installation.
- No catalog migration is required. Finish pending groups and wait for queue warnings to clear before updating or rolling back. Older builds lack these recovery checks.

## 2026-12-28 · Release notes in three languages <!-- release: multilingual-notes -->

- Read the project overview, the full change history and new GitHub release notes in English, Russian or Simplified Chinese.
- Before publication, GitHub Actions checks for a fresh entry in all three languages. It then checks the published tag, commit and release text.
- This release changes documentation and the publication process only. Your library, queue and installed app need no changes.

## Keep the next album moving · 0.1

- After sending a group in Telegram Desktop, prepare the next recording while the first uploads. Every group keeps a separate, durable receipt and its own temporary files.
- See per-day bytes left, submitted groups, copied card files, measured progress and checked files. A read offset never certifies delivery.
- On supported Macs, check visible Saved Messages albums against names, sizes and double delivery marks. Add 📺 when the menu offers a recognized TV icon. Manual review remains available.
- Start a recording or day download from Telegram Desktop and restore complete recordings in Downloads. Space checks cover attachments and extraction.
- Export a private DJI index for another Mac or read a Saved Messages JSON export. A transferred index cannot authorize deletion. After deleting in Desktop, retire the listed entries from the local catalog.
- Recognize newly arrived sidecars and reuse unchanged Downloads copies. Balance ZIP volumes across the 3.7–3.9 GB target range when a recording permits it.
- Start with an idle queue before updating or rolling back. Keep the new release until any group submitted with it is confirmed.

## Verify at upload and follow removal in the background · 0.1

- Save the local SHA-256 check when copying, uploading or restoring. Telegram Desktop now includes a checklist for names, sizes, grouping and delivery during the upload. Live API transfers verify received bytes.
- Choose **Delete** and **Confirm deletion**. The app validates saved receipts and file identity without reading videos again. A changed file or missing proof locks removal.
- Follow the file count, percentage and final result above the dashboard. Close the browser window and return to the same operation. A stopped service never replays a destructive request.
- Existing completed transfer journals can supply exact card snapshots. Keep private catalogs on the original Mac.
- Verify the sidebar at eight window sizes in each language after the browser applies the new layout.

## One unit for delivery and verification · 0.1

- Compare delivered and checked files side by side with the same total. Each day shows the mix of videos, photos and LRF sidecars. ZIP volumes count as a single source.
- Keep deletion locked until the whole selection has been checked. Choose **Delete**, review the scrollable list and confirm. Last-copy protection is part of that same dialog.
- Recheck the receipt, file identity and available source hashes before removal, including low-space cleanup. Delivery acknowledgment alone cannot authorize deletion.
- Check the dashboard, restoration, confirmation words, disabled actions and long lists in Russian, English and Simplified Chinese on every build.

## Check day recovery in every build · 0.1

- Use **Download day** below the Telegram count to restore recordings and sidecars to `~/Downloads/DJI/YYYY-MM-DD/`. The queue lists missing attachments and extracts complete recordings in any order.
- Check the storage counts and Saved Messages verification before choosing a removal. The final confirmation applies to the selected location only.
- Exercise the whole restore flow and last-copy protection in Chrome before publishing each release. Retrying a stalled macOS check now selects a different runner image.

## Restore recordings as they arrive · 0.1

- Choose **Download day** directly below the Telegram count. Restore originals and sidecars to `~/Downloads/DJI/YYYY-MM-DD/` with automatic split ZIP extraction.
- Download Desktop attachments in any order. A later recording can finish before the first. See restored files, remaining attachments and exact missing names in the queue.
- Resume a partly downloaded day after restarting the worker. A new browser test checks the complete flow on an isolated library, including location-specific cleanup and last-copy confirmation.

## Restore a day and review each location · 0.1

- Open the card, Mac or Telegram count on a day. Review only the selected location and see what copies remain. Sensitive removals require a second confirmation.
- See which recordings were checked against Saved Messages. Cached names, observed delivery and byte verification are distinct.
- Use **Download day** to restore available Telegram originals and sidecars to `~/Downloads/DJI/YYYY-MM-DD/`. Desktop mode waits for downloaded attachments and unpacks complete sets automatically. Connected API mode can fetch indexed attachments directly.
- Track temporary copies after clearing completed transfers and protect modified files during restore and cleanup.

## A smaller language picker and a dashboard that fits · 0.1

- Choose a language from a circular flag in the toolbar. Native keyboard selection and full language names remain available.
- Resize the window without losing the rightmost day or leaving a sidebar over the library. Cached Telegram counts carry an approximation mark.
- Exercise startup, account states, the loopback API, the transfer worker, staged copies and Git-based rollback with generated fixtures.

## File counts on every day · 0.1

- See exact file counts on the camera card, Mac and Telegram, including zeroes. A clip and its LRF count as two files and one recording.
- See how many Mac files are temporary. A full set of ZIP volumes counts as one source. A missing part, an alias or a file still being sent cannot inflate the total.
- Read delivery counts while a transfer is running. A cached list and an offline card carry separate labels.

## Three interface languages · 0.1

- Switch between Russian, English and Simplified Chinese in the top bar. Your browser remembers the selection.
- Read the project overview in English or Simplified Chinese with matching demo screenshots.
- Review the Telegram Premium upload profile before sending. The app caps individual files at 3.9 GB and normally targets 3.8 GB per part.

## First public series · 0.1

- Browse a trip by shooting day and see where each original and its LRF companion live.
- Copy selected recordings, prepare grouped Telegram Desktop handoffs and restore split ZIP files.
- Follow the transfer queue. For ordered batches with a local journal, the dashboard separates estimated bytes from checked deliveries.
- Install into a private Mac folder, update from a tested tag and return to a previous local build without replacing the catalog.

## Build history

Each green push to `main` publishes its own tag and a release page with a link to the exact commit. A missing number can represent a branch, pull request, failed test or manual run. See [versioning](docs/VERSIONS.md) for the rollback procedure.
