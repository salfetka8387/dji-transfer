# Reading a transfer

## What the dashboard measures

A recording groups files by shooting day and stem. An OSV file and its LRF sidecar make one recording. ZIP volumes are delivery documents. They never become separate recordings in the day count.

| Label in the app | Meaning | What to do |
| --- | --- | --- |
| Карта → Mac | Read or preparation progress | Keep the card connected while it is being read. |
| Mac → Telegram | Estimated outgoing bytes in an ordered queue | Keep the Mac awake, online and connected to power. |
| Передано | All expected documents for a recording have passed the read stage | Wait for delivery evidence. |
| Сверено | All expected attachments have a receipt in the transfer journal | Inspect the group before cleanup. |
| Список Telegram | A cached inventory entry | Refresh or verify the group. |
| На сверке | Bytes read, receipt pending | Do not delete anything based on this state. |
| Уточняем время | The rate is missing, unstable or stale | Wait for recent progress. |

The day percentage uses **bytes**. The day card compares **original files** at each location, delivered and checked. A video and its LRF occupy two of those slots. The queue also tracks whole recordings and individual Telegram attachments with separate labels. The app estimates time by the slower remaining stage because copying and sending can overlap. The ETA excludes the final manual review.

## Desktop handoff

Open the recording or choose a batch. The app prepares files locally and passes them to Telegram Desktop. Verify the recipient is Saved Messages and choose document mode. Keep **Group items** enabled. Very large recordings can span multiple groups. A 3.8 GB volume target assumes the receiving account accepts those file sizes. The last volume can be smaller.

Click **Sent · prepare next group** after sending. DJI reserves those parts until their own delivery check finishes. Telegram can read the previous files while the Mac prepares the next recording. The queue shows read progress separately from verification. Keep every group available until it passes. Pause if you need to stop. A restarted service preserves submitted groups for review and leaves automatic window control off.

## Desktop assistance

Use the official Telegram Desktop app on macOS. Open your own Saved Messages on the correct account. The optional helper uses the Swift compiler in Command Line Tools, Accessibility control and Screen Recording for the visible verification and reaction UI. Grant access to the application that macOS identifies in Privacy & Security. Keep the app in front while saving. You can instead use the manual checklist and the inbox watcher without granting window control.

For a submitted group, leave the entire album visible. The helper checks exact recognized filenames, displayed sizes within Telegram rounding, item count, delivery status and both check marks. Standard Retina scale and supported Telegram layouts are required. It tries to apply 📺 to the matched upload, skipping ambiguous menus, unsupported layouts and existing reactions. It never presses Send or Delete. A metadata match does not certify byte equality.

For **Download via Desktop**, position Saved Messages around the newest group you need. DJI looks backward in the visible history. For each matching group it opens Save As, reads the actual filename, and requests only allowlisted attachments in its inbox. Allow space for the inbox files plus the originals. If any are missing, use the queue to retry from the appropriate position, or save the remaining attachments manually. Existing files stay in place. The inbox watch continues after closing the browser.

For removal in Desktop, review the exact names and delete those attachments in Telegram. Confirm in DJI only after completing that step. The confirmation updates this Mac’s index. Direct remote deletion is available only with an authenticated API index and eligible receipts.

**Private index** accepts DJI index files or a single saved_messages chat in a Telegram JSON export with file names and byte counts. Only selected camera metadata reaches the local service. Imports never carry receipts, paths or chat text. Keep exports off GitHub. Import at most 7,000 attachments per request and use a local file below 64 MiB.

## Restore rehearsal

1. Use a disposable clip. Keep the source elsewhere and record `shasum -a 256 "/path/to/source"`.
2. Transfer it with its LRF. Check the group, exact displayed names, sizes and all parts. Note that displayed sizes can be rounded.
3. With a separately archived copy available, restore the recording to a clean location. For Desktop download every volume into the configured inbox.
4. Compare the restored file's SHA-256 with the source. Open the clip in your editor. Check the sidecar separately.
5. If any part is missing or the digests differ, keep the source, stop cleanup and collect a redacted report.

## Cleanup

During upload choose **Check Saved Messages** in the Desktop handoff. Inspect every name and displayed size, verify the complete group and check the delivery marks. Confirm only when all three match. This records a manual metadata audit. A byte-level Telegram check requires independently downloaded attachments or a connected API transfer. The app records local content hashes as files move.

The app locks removal until every selected recording, including every sidecar and archive volume, has verification evidence. An acknowledgment of delivery alone cannot unlock it. Click a location, choose **Delete**, check the selected copies, then **Confirm deletion**. If another complete copy cannot be established, the same dialog requires the localized confirmation word. Both the preview and the server check the selection. Changed verification evidence invalidates the confirmation.

Review the selected date, file names and locations every time. Files can be removed permanently. A whole recording includes its companion files. A delivered group and a downloaded, hash-matched archive provide different levels of evidence. An application rollback does not recover media.

Once the local service accepts confirmation, the dashboard reports completed copies against the total. An archive counts when all its volumes and known staging links are gone. Closing the window leaves the operation running. The result stays available until dismissed or the service ends. A crash or system shutdown stops work and requires a new review. If file identity changed or an older catalog has no matching snapshot, removal stays locked.
