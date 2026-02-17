#!/usr/bin/env python3
"""
Interactive automation to rename files according to folder-derived date and prefix rules.

Rules implemented:
- New filename format: {page:03}{PREFIX}{DD}{MM}{YYYY}{ext}
  e.g. 001DNC26011968
- Page number is taken from leading digits in the existing filename (first match at start).
- Year, month, day are derived from the input folder path. Year is any 4-digit segment.
  Month is detected from a month-name segment (e.g., JANUARY) or numeric segment after
  the year. Day is the last numeric folder segment (1-31) after the month.
- Files whose names contain `SS` or `MA` get prefix `SSX`.
- Files whose names contain `TF` get prefix `TFC`.
- Files whose names contain `DN` or `SN` are treated as `DNC` by default; if the target
  filename already exists, the script will try `DNF`, then `DNM`, then `DNR` to avoid
  collisions.
- The script performs a dry-run by default and logs planned changes to
  `Documents\rename_automation_log.txt`. Use `--execute` to apply renames.

Run: `python rename_automation.py` and follow prompts (or pass folder path and flags).
"""
from pathlib import Path
import argparse
import re
import sys
from collections import defaultdict

MONTHS = {
    'JANUARY': 1, 'FEBRUARY': 2, 'MARCH': 3, 'APRIL': 4, 'MAY': 5, 'JUNE': 6,
    'JULY': 7, 'AUGUST': 8, 'SEPTEMBER': 9, 'OCTOBER': 10, 'NOVEMBER': 11, 'DECEMBER': 12,
    'JAN':1,'FEB':2,'MAR':3,'APR':4,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12
}

def mkdir_parent(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)


def find_date_from_path(path: Path):
    parts = [p for p in path.parts if p]
    year = None
    year_idx = None
    for i, p in enumerate(parts):
        if re.fullmatch(r"\d{4}", p):
            year = int(p)
            year_idx = i
            break

    # default fallback
    day = None
    month = None
    if year_idx is not None:
        # consider segments after year for month/day
        after = parts[year_idx+1:]
        # find month name in after
        for seg in after:
            key = re.sub(r"[^A-Za-z]", "", seg).upper()
            if key in MONTHS:
                month = MONTHS[key]
                # day likely the next numeric segment
                # find numeric segment after this
                try:
                    idx = after.index(seg)
                    for nxt in after[idx+1:]:
                        if re.fullmatch(r"\d{1,2}", nxt):
                            day = int(nxt)
                            break
                except Exception:
                    pass
                break
        # if month still None, search any numeric month segment (1-12) in after
        if month is None:
            for seg in after:
                if re.fullmatch(r"\d{1,2}", seg):
                    v = int(seg)
                    if 1 <= v <= 12:
                        month = v
                        break
        # if day still None, take last numeric segment in path
        if day is None:
            for seg in reversed(parts):
                if re.fullmatch(r"\d{1,2}", seg):
                    # ensure it's not the year
                    if not re.fullmatch(r"\d{4}", seg):
                        day = int(seg)
                        break

    return day, month, year


def extract_page(fname: str):
    # try leading digits
    m = re.match(r"0*(\d{1,3})", fname)
    if m:
        return int(m.group(1))
    # fallback: first digit group
    m = re.search(r"(\d{1,3})", fname)
    if m:
        return int(m.group(1))
    return None


def build_new_name(page: int, prefix: str, day: int, month: int, year: int, ext: str, suffix: str=""):
    return f"{page:03d}{prefix}{day:02d}{month:02d}{year}{suffix}{ext}"


def choose_dn_prefix(base_path: Path, page: int, day: int, month: int, year: int, ext: str,
                     reserved: set):
    prefixes = ["DNC", "DNF", "DNM", "DNR"]
    for p in prefixes:
        candidate = build_new_name(page, p, day, month, year, ext)
        if candidate not in reserved and not (base_path / candidate).exists():
            return p, candidate
    # if all taken, append numeric suffix to DNC
    i = 1
    while True:
        cand = build_new_name(page, "DNC", day, month, year, ext, suffix=f"_{i}")
        if cand not in reserved and not (base_path / cand).exists():
            return "DNC", cand
        i += 1


def process_folder(base: Path, day=None, month=None, year=None, log_path=None):
    """Process a single folder with optional auto-detected/provided date."""
    if not log_path:
        log_path = Path.home() / "Documents" / "rename_automation_log.txt"

    if not (day and month and year):
        day, month, year = find_date_from_path(base)
        if not (day and month and year):
            print("Could not automatically determine day/month/year from path segments.")
            print("Detected: day=%s month=%s year=%s" % (day, month, year))
            # prompt user for missing fields
            if not day:
                day = int(input("Enter day (1-31): ").strip())
            if not month:
                mraw = input("Enter month number (1-12) or name: ").strip()
                if mraw.isdigit():
                    month = int(mraw)
                else:
                    month = MONTHS.get(mraw.upper(), None)
                    if month is None:
                        print("Invalid month, aborting.")
                        return None
            if not year:
                year = int(input("Enter 4-digit year: ").strip())

    print(f"Using date: {day:02d}-{month:02d}-{year}")

    # gather candidates
    files = [p for p in base.rglob("*") if p.is_file()]

    planned = []
    reserved = set()  # names that will be taken by this run
    for p in files:
        name = p.name
        lname = name.upper()
        ext = p.suffix
        # Determine if file should be processed: contain DN, SS, MA, TF, SN (case-insensitive)
        if ("DN" not in lname) and ("SS" not in lname) and ("MA" not in lname) and ("TF" not in lname) and ("SN" not in lname):
            continue

        page = extract_page(name)
        if page is None:
            print(f"SKIP (no page found): {p}")
            continue

        if "TF" in lname:
            prefix = "TFC"
            new_name = build_new_name(page, prefix, day, month, year, ext)
            if new_name in reserved or (p.parent / new_name).exists():
                i = 1
                while True:
                    cand = build_new_name(page, prefix, day, month, year, ext, suffix=f"_{i}")
                    if cand not in reserved and not (p.parent / cand).exists():
                        new_name = cand
                        break
                    i += 1
            planned.append((p, p.parent / new_name))
            reserved.add(new_name)
        elif "SS" in lname or "MA" in lname:
            prefix = "SSX"
            new_name = build_new_name(page, prefix, day, month, year, ext)
            if new_name in reserved or (p.parent / new_name).exists():
                i = 1
                while True:
                    cand = build_new_name(page, prefix, day, month, year, ext, suffix=f"_{i}")
                    if cand not in reserved and not (p.parent / cand).exists():
                        new_name = cand
                        break
                    i += 1
            planned.append((p, p.parent / new_name))
            reserved.add(new_name)
        elif "DN" in lname or "SN" in lname:
            prefix, candidate = choose_dn_prefix(p.parent, page, day, month, year, ext, reserved)
            planned.append((p, p.parent / candidate))
            reserved.add(candidate)

    mkdir_parent(log_path)
    with log_path.open("a", encoding="utf-8") as logf:
        logf.write(f"\n--- Run on {base} ---\n")
        if not planned:
            print("No matching files found to rename.")
            logf.write("No matching files found.\n")
            return None

        print(f"\nPlanned {len(planned)} rename(s):\n")
        for src, dst in planned:
            print(f"  {src.name} -> {dst.name}")
            logf.write(f"{src} -> {dst.name}\n")

        # Ask user to confirm execution
        while True:
            resp = input("\nExecute these renames? (yes/no): ").strip().lower()
            if resp in ("yes", "y"):
                execute = True
                break
            elif resp in ("no", "n"):
                execute = False
                break
            else:
                print("Enter 'yes' or 'no'.")

        if not execute:
            print("Skipped. Dry-run logged.")
            return planned

        # perform renames
        for src, dst in planned:
            try:
                src.rename(dst)
                print(f"RENAMED: {src.name} -> {dst.name}")
                logf.write(f"RENAMED: {src.name} -> {dst.name}\n")
            except Exception as e:
                print(f"ERROR renaming {src.name} -> {dst.name}: {e}")
                logf.write(f"ERROR renaming {src.name} -> {dst.name}: {e}\n")

        print("Execution complete.")
        return planned


def main():
    parser = argparse.ArgumentParser(description="Rename files into standardized archival names.")
    parser.add_argument("path", nargs="?", help="Folder to process (will prompt if omitted)")
    args = parser.parse_args()

    log_path = Path.home() / "Documents" / "rename_automation_log.txt"

    # If path provided on command line, process once and exit
    if args.path:
        base = Path(args.path).expanduser()
        if not base.exists() or not base.is_dir():
            print(f"Invalid folder: {base}")
            return
        process_folder(base, log_path=log_path)
        return

    # Interactive loop: prompt for folder paths
    while True:
        print("\n" + "="*60)
        folder = input("Enter folder path to process (or 'quit' to exit): ").strip()
        if folder.lower() in ("quit", "q", "exit"):
            print("Exiting Process!")
            break
        if not folder:
            print("No folder provided, please try again.")
            continue

        base = Path(folder).expanduser()
        if not base.exists() or not base.is_dir():
            print(f"Invalid folder: {base}")
            continue

        process_folder(base, log_path=log_path)

    print(f"\nLog appended to: {log_path}")


if __name__ == '__main__':
    main()
