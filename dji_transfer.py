#!/usr/bin/env python3
"""Launch the local library. No automatic transfers or media deletion."""

import argparse

from server import serve

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--check-camera", action="store_true")
    parser.add_argument("--setup", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve()
    elif args.check_camera:
        from storage import cards, local_files

        for drive in cards().values():
            paths = list(local_files(drive / "DCIM"))
            print(drive.name, len(paths), round(sum(p.stat().st_size for p in paths) / 1e9, 2), "ГБ")
    else:
        from start import start

        start()
