#!/usr/bin/env python3
"""
Revert filenames containing 'SSX' back to 'SS' when the original 'SS' filename
does not currently exist. Logs actions to revert_rename_log.txt.

Use carefully: this will rename files in-place. It skips files where the target
name already exists or where rename fails (e.g., locked files).
"""
import argparse
import sys
from pathlib import Path


def find_ssx(root: Path, recursive: bool):
    if recursive:
        for p in root.rglob("*"):
            if p.is_file() and "SSX" in p.name:
                yield p
    else:
        for p in root.iterdir():
            if p.is_file() and "SSX" in p.name:
                yield p


def try_revert(src: Path, execute: bool, log_file):
    # Replace all occurrences of SSX with SS to attempt revert
    target_name = src.name.replace("SSX", "SS")
    dst = src.with_name(target_name)
    if dst.exists():
        msg = f"SKIP (target exists): {src} -> {dst}\n"
        print(msg.strip())
        log_file.write(msg)
        return False
    print(f"REVERT: {src} -> {dst}")
    log_file.write(f"REVERT: {src} -> {dst}\n")
    if execute:
        try:
            src.rename(dst)
            log_file.write("OK\n")
            return True
        except Exception as e:
            err = f"ERROR renaming {src} -> {dst}: {e}\n"
            print(err.strip())
            log_file.write(err)
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Revert SSX -> SS in filenames when safe.")
    parser.add_argument("path", nargs="?", default=".", help="Directory to process (default current dir)")
    parser.add_argument("-r", "--recursive", action="store_true", help="Recursively process subdirectories")
    parser.add_argument("--execute", action="store_true", help="Perform actual renames (default is dry-run)")
    args = parser.parse_args()

    root = Path(args.path)
    if not root.exists():
        print(f"ERROR: path does not exist: {root}")
        sys.exit(2)

    log_path = Path.home() / "Documents" / "revert_rename_log.txt"
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(f"\n--- Revert run on {root} (execute={args.execute}) ---\n")
        candidates = list(find_ssx(root, args.recursive))
        print(f"Found {len(candidates)} candidate(s) containing 'SSX'.\n")
        for p in candidates:
            try_revert(p, args.execute, log_file)

    print(f"\nDone. Log appended to: {log_path}")


if __name__ == "__main__":
    main()
