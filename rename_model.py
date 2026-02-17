#!/usr/bin/env python3
"""
Rename files containing a target substring to a new substring.

Default: replace first occurrence of "SS" with "SSX".

Usage examples in README.md.
"""
import argparse
import sys
from pathlib import Path


def find_targets(root: Path, targets, recursive: bool):
    if recursive:
        for p in root.rglob("*"):
            if p.is_file() and any(t in p.name for t in targets):
                yield p
    else:
        for p in root.iterdir():
            if p.is_file() and any(t in p.name for t in targets):
                yield p


def safe_rename(src: Path, dst: Path, execute: bool):
    if dst.exists():
        print(f"SKIP: target exists -> {dst}")
        return False
    print(f"RENAME: {src} -> {dst}")
    if execute:
        try:
            src.rename(dst)
        except Exception as e:
            print(f"ERROR renaming {src} -> {dst}: {e} -- SKIP")
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Rename files replacing substrings (default 'MA' and 'SS' -> 'SSX').")
    parser.add_argument("path", nargs="?", default=".", help="Directory to process (default current dir)")
    parser.add_argument("--from", dest="frm", default=None, help="Comma-separated substrings to replace (default 'MA,SS')")
    parser.add_argument("--to", dest="to", default="SSX", help="Replacement substring (default 'SSX')")
    parser.add_argument("-r", "--recursive", action="store_true", help="Recursively process subdirectories")
    parser.add_argument("--execute", action="store_true", help="Perform actual renames (default is dry-run)")
    parser.add_argument("--first-only", action="store_true", help="Replace only the first occurrence in filename")
    args = parser.parse_args()

    root = Path(args.path)
    if not root.exists():
        print(f"ERROR: path does not exist: {root}")
        sys.exit(2)

    replacement = args.to

    if args.frm:
        targets = [s for s in (t.strip() for t in args.frm.split(',')) if s]
    else:
        targets = ["MA", "SS"]

    print(f"Replacing {targets} -> {replacement}\n")

    candidates = list(find_targets(root, targets, args.recursive))
    if not candidates:
        print("No files found matching the target substring.")
        return

    print(f"Found {len(candidates)} candidate(s) (dry-run={not args.execute}).\n")

    changes = []
    for p in candidates:
        if replacement in p.name:
            print(f"SKIP (already contains replacement): {p}")
            continue
        if args.first_only:
            new_name = p.name.replace(target, replacement, 1)
        else:
            new_name = p.name.replace(target, replacement)
        new_path = p.with_name(new_name)
        changes.append((p, new_path))

    if not changes:
        print("No renames required after filtering.")
        return

    for src, dst in changes:
        safe_rename(src, dst, args.execute)

    if not args.execute:
        print("\nDry-run complete. Re-run with --execute to apply changes.")


if __name__ == "__main__":
    main()
import os
import re
import time
from datetime import datetime

VARIANT_CODES = ["DNC", "DNF", "DNM", "DNN", "DNR"]
SEQUENTIAL_CODES = {"SS", "MA"}

# Pattern for old DN, sequential, or already-correctly-renamed files
PATTERN = re.compile(
    r"^(\d{1,3})"                 # page number
    r"([A-Z]{2,3})"               # DN / SS / MA / DNC / DNF etc.
    r"(\d{6,8})"                  # date
    r"([A-Z0-9_()]+)?$",          # optional suffix
    re.IGNORECASE
)


def force_folder_date(folder_path: str) -> str:
    """Extract date components from folder and format DDMMYYYY."""
    parts = folder_path.split(os.sep)
    day = parts[-1].zfill(2)
    month_name = parts[-2].upper()

    month_map = {
        "JANUARY": "01", "FEBRUARY": "02", "MARCH": "03", "APRIL": "04",
        "MAY": "05", "JUNE": "06", "JULY": "07", "AUGUST": "08",
        "SEPTEMBER": "09", "OCTOBER": "10", "NOVEMBER": "11", "DECEMBER": "12",
    }

    month = month_map.get(month_name, "01")
    year = parts[-4]
    return f"{day}{month}{year}"


def make_unique_target(folder: str, page_str: str, date_str: str, ext: str,
                       used_count_for_base: int):
    """Assign next free variant code for duplicates."""
    idx = used_count_for_base

    while True:
        if idx < len(VARIANT_CODES):
            candidate = f"{page_str}{VARIANT_CODES[idx]}{date_str}{ext}"
            if not os.path.exists(os.path.join(folder, candidate)):
                return candidate, idx + 1
            idx += 1
        else:
            suffix_counter = used_count_for_base - len(VARIANT_CODES) + 1
            if suffix_counter < 1:
                suffix_counter = 1
            while True:
                candidate = f"{page_str}{VARIANT_CODES[-1]}{date_str}_{suffix_counter}{ext}"
                if not os.path.exists(os.path.join(folder, candidate)):
                    return candidate, len(VARIANT_CODES) + suffix_counter
                suffix_counter += 1


def rename_old_files(folder_path: str) -> None:

    if not os.path.isdir(folder_path):
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    folder_date = force_folder_date(folder_path)

    items = sorted(
        f for f in os.listdir(folder_path)
        if os.path.isfile(os.path.join(folder_path, f))
    )

    parsed = []
    unmatched_entries = []
    for fn in items:
        name, ext = os.path.splitext(fn)
        m = PATTERN.match(name)
        if m:
            page_raw, code_raw, date_digits, tail = m.groups()

            parsed.append({
                "orig": fn,
                "page_raw": int(page_raw),
                "code": code_raw.upper(),
                "date_digits": date_digits,
                "ext": ext
            })
        else:
            unmatched_entries.append({
                "orig": fn,
                "page_raw": 0,  # will assign later
                "code": "DNC",
                "date_digits": folder_date,
                "ext": ext
            })

    # classification
    dn_entries = []
    sequential_entries = []
    other_entries = []

    for p in parsed:
        if p["code"] in {"DN", "DNC", "DNF", "DNM", "DNN", "DNR"}:
            dn_entries.append(p)
        elif p["code"] in SEQUENTIAL_CODES:
            sequential_entries.append(p)
        else:
            other_entries.append(p)

    used_bases = {}
    rename_log = []

    # DN ENTRIES
    dn_entries.sort(key=lambda x: x["page_raw"])
    max_page = 0

    # Reserve variant slots for files that already have variant codes
    # using the target folder date so converted files won't reuse them.
    for e in dn_entries:
        if e["code"] in VARIANT_CODES:
            page_str = f"{e['page_raw']:03d}"
            try:
                idx = VARIANT_CODES.index(e["code"])
                base_key = f"{page_str}{folder_date}"
                used_bases[base_key] = max(used_bases.get(base_key, 0), idx + 1)
            except ValueError:
                # ignore unexpected codes
                pass

    for entry in dn_entries:
        page_str = f"{entry['page_raw']:03d}"
        max_page = max(max_page, entry["page_raw"])

        orig_code = entry["code"]
        orig_date = entry["date_digits"]
        ext = entry["ext"]

        # -----------------------------------------
        # RULE: Files already in correct format with variant codes retain their names
        # -----------------------------------------
        if orig_code in VARIANT_CODES:
            # Already has a variant code. Update its date to folder_date
            # (so filename follows folder path) but avoid collisions.
            new_name = entry["orig"]
            base_key_new = f"{page_str}{folder_date}"

            # If date already matches folder date, reserve the slot and keep name
            if orig_date == folder_date:
                used_bases.setdefault(base_key_new, 0)
                try:
                    idx = VARIANT_CODES.index(orig_code)
                    used_bases[base_key_new] = max(used_bases.get(base_key_new, 0), idx + 1)
                except ValueError:
                    pass
            else:
                # Build the intended new filename (same variant code, new date)
                try:
                    idx = VARIANT_CODES.index(orig_code)
                except ValueError:
                    idx = None

                candidate = f"{page_str}{orig_code}{folder_date}{ext}"
                candidate_path = os.path.join(folder_path, candidate)
                orig_path = os.path.join(folder_path, entry["orig"])

                if not os.path.exists(candidate_path):
                    # target free — use it
                    new_name = candidate
                    if idx is not None:
                        used_bases[base_key_new] = max(used_bases.get(base_key_new, 0), idx + 1)
                else:
                    # conflict: find next available variant/unique name
                    used_count = used_bases.get(base_key_new, 0)
                    new_name, new_count = make_unique_target(
                        folder_path, page_str, folder_date, ext, used_count
                    )
                    used_bases[base_key_new] = new_count

        else:
            # Old DN format → requires conversion: update date, assign variant from DNC upward
            base_key = f"{page_str}{folder_date}"
            used_count = used_bases.get(base_key, 0)
            new_name, new_count = make_unique_target(
                folder_path, page_str, folder_date, ext, used_count
            )
            used_bases[base_key] = new_count

        # Rename only if different
        if new_name != entry["orig"]:
            os.rename(os.path.join(folder_path, entry["orig"]),
                      os.path.join(folder_path, new_name))
            rename_log.append(f"{entry['orig']} → {new_name}")
            time.sleep(0.01)  # Small delay to allow Windows to release file handles

    # OTHER ENTRIES
    other_entries.sort(key=lambda x: x["page_raw"])

    for entry in other_entries:
        page_str = f"{entry['page_raw']:03d}"
        max_page = max(max_page, entry["page_raw"])

        ext = entry["ext"]
        base_key = f"{page_str}{folder_date}"
        used_count = used_bases.get(base_key, 0)

        new_name, new_count = make_unique_target(
            folder_path, page_str, folder_date, ext, used_count
        )
        used_bases[base_key] = new_count

        if new_name != entry["orig"]:
            os.rename(os.path.join(folder_path, entry["orig"]),
                      os.path.join(folder_path, new_name))
            rename_log.append(f"{entry['orig']} → {new_name}")
            time.sleep(0.01)  # Small delay to allow Windows to release file handles

    # SEQUENTIAL ENTRIES (SS / MA)
    for entry in sequential_entries:
        new_page_num = max_page + entry["page_raw"]
        page_str = f"{new_page_num:03d}"

        ext = entry["ext"]
        base_key = f"{page_str}{folder_date}"
        used_count = used_bases.get(base_key, 0)

        new_name, new_count = make_unique_target(
            folder_path, page_str, folder_date, ext, used_count
        )
        used_bases[base_key] = new_count

        if new_name != entry["orig"]:
            os.rename(os.path.join(folder_path, entry["orig"]),
                      os.path.join(folder_path, new_name))
            rename_log.append(f"{entry['orig']} → {new_name}")
            time.sleep(0.01)  # Small delay to allow Windows to release file handles

    # UNMATCHED ENTRIES
    unmatched_entries.sort(key=lambda x: x["orig"])

    for i, entry in enumerate(unmatched_entries, start=1):
        entry["page_raw"] = max_page + i

    for entry in unmatched_entries:
        page_str = f"{entry['page_raw']:03d}"
        max_page = max(max_page, entry["page_raw"])

        ext = entry["ext"]
        base_key = f"{page_str}{folder_date}"
        used_count = used_bases.get(base_key, 0)

        new_name, new_count = make_unique_target(
            folder_path, page_str, folder_date, ext, used_count
        )
        used_bases[base_key] = new_count

        if new_name != entry["orig"]:
            os.rename(os.path.join(folder_path, entry["orig"]),
                      os.path.join(folder_path, new_name))
            rename_log.append(f"{entry['orig']} → {new_name}")
            time.sleep(0.01)  # Small delay to allow Windows to release file handles

    # WRITE LOG
    time.sleep(0.1)  # Ensure all file handles are released before writing log
    log_path = os.path.join(folder_path, "rename_log.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(rename_log))

    print(f"Renamed {len(rename_log)} files. Log saved to {log_path}.")


# MAIN LOOP
if __name__ == "__main__":
    while True:
        folder = input("\nEnter folder path (or press Enter to quit): ").strip('"').strip()
        if not folder:
            print("Exiting.")
            break

        if not os.path.isdir(folder):
            print("Invalid folder.")
            continue

        try:
            rename_old_files(folder)
        except Exception as e:
            print(f"Error: {e}")
