#!/usr/bin/env python3
"""Rename files replacing 'DNC' with 'SSX' in filenames.

Prompts the user to enter a folder path and options interactively.
"""
from __future__ import annotations
import os
import sys
from typing import Tuple


def rename_in_dir(path: str, dry_run: bool = True, recursive: bool = False, overwrite: bool = False) -> Tuple[int,int,int]:
    total_matches = 0
    would_rename = 0
    skipped_conflicts = 0

    for root, dirs, files in os.walk(path):
        for fname in files:
            if 'DNC' in fname:
                total_matches += 1
                new_fname = fname.replace('DN', 'SSX', 1)
                src = os.path.join(root, fname)
                dst = os.path.join(root, new_fname)

                if os.path.exists(dst) and not overwrite:
                    print(f"Skipping (target exists): {dst}")
                    skipped_conflicts += 1
                    continue

                print(f"{src} -> {dst}")
                would_rename += 1

                if not dry_run:
                    try:
                        os.replace(src, dst)
                    except Exception as e:
                        print(f"Error renaming {src}: {e}", file=sys.stderr)

        if not recursive:
            break

    return total_matches, would_rename, skipped_conflicts


def main() -> int:
    # Ask user for folder path
    path = input("Enter folder path: ").strip()
    
    if not path:
        print("Folder path cannot be empty.", file=sys.stderr)
        return 1
    
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        print(f"Not a directory: {path}", file=sys.stderr)
        return 2

    # Ask for options
    recursive_input = input("Recurse into subdirectories? (y/n, default: n): ").strip().lower()
    recursive = recursive_input == 'y'
    
    execute_input = input("Execute changes? (y/n, default: n - dry-run mode): ").strip().lower()
    dry_run = execute_input != 'y'
    
    overwrite_input = input("Overwrite target files if they exist? (y/n, default: n): ").strip().lower()
    overwrite = overwrite_input == 'y'

    print(f"Scanning: {path}")
    print("Mode: " + ("dry-run (no changes)" if dry_run else "execute (will rename files)"))

    total, would_rename, skipped = rename_in_dir(path, dry_run=dry_run, recursive=recursive, overwrite=overwrite)

    print('\nSummary:')
    print(f"  Matches found: {total}")
    print(f"  Files to rename: {would_rename}")
    print(f"  Skipped due to conflicts: {skipped}")

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
