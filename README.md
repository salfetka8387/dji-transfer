<div align="center">
  <img src="assets/cover.svg" width="100%" alt="DJI Transfer for macOS. Every shoot, sorted by day. Every copy, accounted for.">
  <p><strong>English</strong>　·　<a href="README.ru.md">Русский</a>　·　<a href="README.zh-CN.md">简体中文</a></p>
  <a href="https://github.com/salfetka8387/dji-transfer/releases"><img alt="Latest public release" src="https://img.shields.io/github/v/release/salfetka8387/dji-transfer?style=flat-square&amp;label=release&amp;color=1278e2"></a>
  <a href="https://github.com/salfetka8387/dji-transfer/actions/workflows/release.yml"><img alt="macOS checks" src="https://img.shields.io/github/actions/workflow/status/salfetka8387/dji-transfer/release.yml?branch=main&amp;style=flat-square&amp;label=macOS%20tests"></a>
  <a href="docs/SETUP.md"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-236597?style=flat-square"></a>
  <a href="CONTRIBUTING.md"><img alt="Contributors welcome" src="https://img.shields.io/badge/contributors-welcome-047c63?style=flat-square"></a>
  <p><a href="#install-on-a-mac"><strong>Install</strong></a>　·　<a href="#see-it-in-action">Preview</a>　·　<a href="docs/VERSIONS.md">Update &amp; roll back</a>　·　<a href="CHANGELOG.md">Changelog</a>　·　<a href="AGENTS.md">Codex</a>　·　<a href="ROADMAP.md">Roadmap</a></p>
</div>

# DJI Transfer

You finish a day of shooting with a full card, a few clips on your Mac and a folder of split archives in Telegram. **Which recordings still need a backup?** DJI Transfer puts the card, your Mac and Telegram Saved Messages on the same row. Open a shooting day and follow one recording from the camera to its last archive part.

Built for macOS. Choose **English, 简体中文 or Русский** using the round flag in the upper-right corner. Each browser remembers its own choice. This is an independent community project, unaffiliated with DJI or Telegram.

**Designed for Telegram Premium.** DJI Transfer caps each outgoing file at **3.9 GB** (3,900,000,000 bytes). Larger recordings are split into ZIP volumes targeting 3.8 GB, with a smaller final volume when necessary. This is the app’s cap. Your Telegram account must support the selected sizes.

## See it in action

![A sample trip showing four days, the two transfer stages and the location of each recording](assets/library.png)

**Reading a day card** · Each location shows files present out of all original files. One video and its LRF count as two files and one recording. Temporary Mac files have a separate note. A complete set of ZIP parts counts once. The progress bar below counts bytes in transit and shows checked recordings separately.

*North Coast is a generated example. The read-only demo below uses the same front end as the installed library.*

| On a shoot | What you can do |
| --- | --- |
| The card comes back full | Find new files across mounted DCIM folders. Browse trips and shooting days without generating previews. |
| A camera creates sidecars | Keep the original and its LRF or other matching sidecars together. Select a row, several recordings or a day. |
| A clip exceeds the upload limit | Prepare split ZIP volumes on the Mac without transcoding. Use grouped document handoff in Telegram Desktop. |
| Space gets tight | Review the proposed cleanup before the next batch. The transfer worker never decides to erase camera originals. |
| You need an edit next month | Collect the matching parts, restore the original and check its size and available integrity information. |

## Install on a Mac

You need **macOS**, Git, Python 3.9 or newer with `venv`, and an internet connection for the first install. For Desktop handoff use the Telegram Desktop app signed in to your own account. No bot is needed.

```sh
git clone https://github.com/salfetka8387/dji-transfer.git
cd dji-transfer
python3 manage.py install
open "$HOME/Applications/DJI Transfer.app"
```

The installer selects the highest published release and gives it a private Python environment. Open **DJI Transfer** from your Applications folder on subsequent launches. The dashboard runs at [127.0.0.1:17846](http://127.0.0.1:17846/). You can drag the app to the Dock or create an alias on the Desktop.

**Setting up another Mac with Codex?** Open this repository in Codex and paste the following request.

> Read AGENTS.md and docs/SETUP.md. Install the latest tested release of DJI Transfer on this Mac, launch it and verify the local dashboard. Keep my catalog, media, Telegram account and download folders private. Stop before sending or deleting any files.

A second Mac gets the app and its development history. Its local catalog starts independently. See [moving between Macs](docs/SETUP.md#two-macs) for archive access, code changes and the limits of Desktop handoff.

## Queue a day without waiting between albums

Choose **Upload all to TG**. DJI first copies missing files from the camera to the Mac. Send the prepared group as documents to Saved Messages with grouping enabled. Click **Sent · prepare next group** as soon as Telegram accepts it. Each recording retains its own parts, LRF and receipt. The queue reports card copies, remaining bytes and groups awaiting a check.

On a supported Mac, show the entire requested group in Saved Messages. DJI compares every displayed name and size, the group layout and both delivery marks. It attempts to add 📺 when the corresponding reaction is visible. If recognition is unavailable, the review checklist stays open. [Desktop permissions and limits](docs/WORKFLOW.md#desktop-assistance)

**Moving to another Mac?** In the Telegram panel choose **Save DJI index**. Transfer that private JSON file separately and choose **Import DJI index** on the other Mac. You can also import a Telegram Desktop JSON export of Saved Messages. An imported listing carries names, dates and sizes only. Keep it private.

## Restore one shooting day

Choose **Download day** below the Telegram count. Check the day, number of available files and free space. The destination is **`~/Downloads/DJI/YYYY-MM-DD/`**. Check that a full day fits, including temporary volumes.

- **Telegram Desktop** · Open Saved Messages at the correct day and choose **Download via Desktop**. Keep Telegram in front while DJI uses Save As. You can also start the watch and download attachments manually to Downloads or Downloads/Telegram Desktop in any order. DJI extracts each recording as its parts and sidecars arrive. The queue lists missing attachments and shows how many files have been restored.
- **Connected API** · After indexing Saved Messages, the queue can fetch the documents directly. It keeps sidecars and checks stored digests when available.
- **Existing edits** · A different file at the destination stops that restore. The queue preserves downloaded parts and existing output.

**Delivered** and **Checked** count original files, including LRF sidecars. A day with 22 videos and 22 LRF files has 44 files. Acknowledging delivery alone leaves deletion locked. Once all selected files pass verification, choose **Delete**, review the list and confirm. The last-copy word appears in the same dialog.

**Verify during upload.** DJI saves the content hash and local file identity together. In Telegram Desktop, compare names, displayed sizes, groups and delivery marks in Saved Messages using the upload checklist. Use the independent download option for a byte comparison. The connected API performs a byte check during upload. When removing copies, DJI validates the saved evidence without reading the footage again. Closing the browser leaves the local service running. Reopen DJI to see the count, percentage and outcome. Keep the Mac awake and the selected drive attached until completion.

Click any day’s card, Mac or Telegram count to inspect the location. A separate review lists names and remaining copies. Mac library, Downloads, temporary files and editing folders can be selected independently. A last copy needs typed confirmation. For Desktop-only messages, finish removal inside Telegram. Direct Telegram deletion requires an authenticated API index.

## From card to archive

![A recording and an LRF sidecar become a group of three Telegram documents](assets/workflow.svg)

1. **Connect the camera.** Pick a trip and shooting day. Inspect the Mac, card and Telegram columns.
2. **Choose a destination.** Copy to the Mac or queue an archive. For Desktop, select Saved Messages, send as files, keep grouping enabled and confirm the completed handoff in the queue.
3. **Verify before cleanup.** Check every part, the sidecar and delivery marks. For irreplaceable material, restore to a separate folder and compare the original and restored SHA-256 digests.
4. **Choose what to remove.** Review the exact locations. Deletion can bypass the Trash. A last-copy prompt is an extra safeguard.

<details>
<summary><strong>How to read the queue and the numbers on a day card</strong></summary>

![Illustrative dashboard with separate camera and Telegram progress bars](assets/queue.png)

The upper stage tracks card reads. The lower stage tracks Telegram reads. For ordered transfers with an attached journal, the byte count estimates how far the client has read. Blue recording marks await confirmation. Green marks require every expected attachment. The day card covers that day, while the queue covers its entire batch. A full bar alone cannot establish that a remote file can be restored.

[Read the status guide](docs/WORKFLOW.md)
</details>

## After an interruption

If a queue warning appears, check free space and write access on your Mac. Leave DJI Transfer open while it retries the journal write. A command that returned an error may need to be submitted again. Check the queue first.

If you unplug the camera during a long recording’s upload, the job can finish preparing the album from its own verified Mac copies. Keep the camera connected until all required files, including sidecars, are on the Mac. Telegram Desktop still needs a delivery check for every group.

## Try it without a camera

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo.py
```

Open [the read-only demo](http://127.0.0.1:17847/). Explore the trip, filters and queue. The demo displays generated data and rejects changes. Press Control-C to close it.

## Version history you can use

Each tested release has a tag, a link to its exact commit and notes in English, Russian and Simplified Chinese. Click the version in the sidebar to check for updates or switch to the previous local release. You can also run these commands from the checkout.

```sh
python3 manage.py list
python3 manage.py update
python3 manage.py rollback
```

Run the command you need. Finish transfers before switching. A rollback changes the application code and environment. It cannot undo a file deletion. [Release policy and recovery](docs/VERSIONS.md) · [Changes](CHANGELOG.md)

## Build with us

We need people who shoot in the field, people who restore old footage and people who build reliable Mac tools. A reproducible report using a synthetic filename is often as useful as a patch.

- [Choose a task](ROADMAP.md) · [Open issues](https://github.com/salfetka8387/dji-transfer/issues) · [Contribution guide](CONTRIBUTING.md)
- [Architecture](docs/ARCHITECTURE.md) · [Setup and troubleshooting](docs/SETUP.md) · [Codex working agreement](AGENTS.md)
- [Privacy and security](SECURITY.md) · [Release history](https://github.com/salfetka8387/dji-transfer/releases)

**Project status** · Early public release. Test a small round trip before trusting any archive. Keep another independent copy of footage you cannot replace. No open-source license has been selected yet.
