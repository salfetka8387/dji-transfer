# Architecture and data boundaries

DJI Transfer is a single-user Mac application. Its front end is served by a small Python HTTP service bound to the IPv4 loopback address. The browser can be closed while the worker continues. Putting the Mac to sleep or disconnecting a source can interrupt progress.

```mermaid
flowchart LR
  SD[Camera DCIM] --> I[Library index]
  MAC[Movies / DJI] --> I
  I --> UI[Local web dashboard]
  UI --> Q[Durable job queue]
  Q --> M[Mac staging]
  M --> D[Telegram Desktop handoff]
  M --> A[Optional Telegram API]
  D --> S[Saved Messages]
  A --> S
  S --> R[Restore and integrity checks]
  R --> MAC
```

## Source map

| Component | Responsibility |
| --- | --- |
| `dji_transfer.py`, `start.py` | Launcher, service discovery and single-instance startup |
| `storage.py` | Volume discovery, file identity, trip allocation, sidecar grouping and remote completeness |
| `server.py`, `web/` | Local HTTP boundary, status, dialogs and queue views |
| `transfers.py` | Job lifecycle, verified copying, restoration and explicit deletion plans |
| `pipeline.py` | Source choice, room checks, split volumes and handoff packets |
| `desktop.py` | Telegram Desktop handoff, inbox checks and multipart reader |
| `cloud.py` | Optional API, Saved Messages documents and streaming ZIP writer |
| `live_progress.py` | Read-only observer for configured ordered Desktop transfers |
| `manage.py` | Tagged build installation, local version pointers and recovery |
| `demo.py` | Synthetic, read-only HTTP fixture for UI development |

## Model

A trip is a collection of shooting days. The index uses the day and filename stem to group a camera original with matching sidecars. It tracks location-specific versions. Conflicting names require review. A disconnected device may be remembered as offline. Files are checked again before destructive actions.

Each queue job tracks its entries and progress in the private state directory. Temporary files remain local. The API path can fetch a Telegram document by its identifier. The Desktop path hands off files and needs user confirmation. Only use an account belonging to the operator.

## Progress

A regular job exposes its stage and work units. An optional ordered batch supplies an additional local journal, source manifest and process offsets. The observer keeps separate logical byte weights for original files and archive parts so ZIP overhead cannot inflate the total. It retains recent samples across brief gaps and displays a stale state when measurements stop. Day totals come from the records assigned to that capture date.

The Desktop observer is deliberately separated from deletion decisions. It cannot prove remote integrity. The private scripts used to drive a particular Telegram window are excluded. The optional saved.swift helper reads the visible Saved Messages window, checks complete file groups and uses named Save As controls. Its accessibility permissions belong to each Mac. Desktop uploads, including split recordings, keep a separate ticket for each group until that group has its own receipt. A restart never replays UI control requests.

## Safe changes

Local checks bind a path and volume to the device, inode, length, modification time, change time and SHA-256 measured during transfer. The catalog keeps these records private. A completed ordered journal is usable only with a matching job, file version, source stamp and complete part set. Missing evidence blocks removal. The delete endpoint consumes a short-lived, single-use confirmation. It starts a separate service thread and returns immediately. The worker checks the saved receipt and current metadata, then advances the counter only after a successful removal. It never reads the media payload or persists a replayable delete command. Jobs waiting for space may resume after their own approved cleanup succeeds.

Preserve the refusal to follow symlinks for media, revalidate metadata before committing a copy and keep the existing version usable on errors. Add generated fixtures for interrupted writes and partially delivered groups. Any new schema must remain readable by the previous release or include a tested backward migration.

## Recovery boundaries

A file installation adds its snapshot and the source digest to the catalog together. An import updates only the affected row. A full scan at the end of a worker run reconciles the index with the attached disks. A deletion always refreshes the inventory and compares a deterministic selection of files and surviving copies with the confirmed plan.

The queue is written before work starts and before cleanup. If the write fails, the worker holds subsequent work and retries the journal. A failed interactive command restores the previous queue state. Cleanup is limited to job-specific temporary files and recorded attachments. Recovery cannot establish exactly-once delivery across a Telegram Desktop crash. Inspect pending albums in Saved Messages before resending.

A partial legacy ZIP is usable only with its local checkpoint and unchanged message manifest. Recovery still checks the archive contents and CRC. A checkpoint cannot authorize deletion. An API receipt covers the exact message, document identity and digests. Reuse requires a fresh metadata lookup. The optional API and Desktop proof paths remain separate.
