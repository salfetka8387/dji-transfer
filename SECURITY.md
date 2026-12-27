# Security and privacy

## Reporting a problem

Do not post a vulnerability, private path, login code, API hash, session file, transfer log, full screenshot or original footage in a public issue. Use GitHub private vulnerability reporting if the repository offers it. Otherwise open a minimal issue titled “Private security contact requested” with no technical or personal details. Wait for the maintainer to arrange a private channel.

Include the affected release, macOS version, expected behavior and a synthetic reproduction in the private discussion. Tell the maintainer if media or credentials may have been exposed.

## Operating boundaries

- Keep the HTTP service on loopback. Do not share the local port, disable request protections or expose it through a tunnel.
- Telegram Desktop handoff uses the installed app. The optional API stores account data locally. Protect your Mac login and that private application directory.
- Keep production logs, catalogs, job journals and footage out of Git. Review screenshots for names, dates, profile photos, account details and filenames.
- Treat every update as executable software. Review the release and its commit before updating. Release tags and commit matching are not independent code signatures.
- Keep a separate copy of important footage. A Telegram delivery mark does not guarantee a successful restore.

The current public release series receives fixes. If a bug risks deleting data, pause that operation, retain the sources and report it privately.
