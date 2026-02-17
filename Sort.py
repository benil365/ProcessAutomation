import os
import shutil
import re

# ===================== CONFIGURATION =====================

SOURCE_DIR = r"\\172.16.22.50\SCCMedia_digital\BENSON_PDF\BEN"
DEST_BASE_DIR = r"C:\Users\bimbwaga\Desktop\NEWSPAPERS"

PAPER_NAME = "DAILY NATION"

MONTHS = {
    "01": "JANUARY",
    "02": "FEBRUARY",
    "03": "MARCH",
    "04": "APRIL",
    "05": "MAY",
    "06": "JUNE",
    "07": "JULY",
    "08": "AUGUST",
    "09": "SEPTEMBER",
    "10": "OCTOBER",
    "11": "NOVEMBER",
    "12": "DECEMBER",
}

# Regex to extract DD MM YY after two letters
FILENAME_PATTERN = re.compile(r"([A-Z]{2})(\d{2})(\d{2})(\d{2})")

# =========================================================


def infer_full_year(two_digit_year: str) -> str:
    """Convert YY to YYYY. Adjust if needed."""
    year = int(two_digit_year)
    if year <= 99:
        return f"19{year:02d}"
    raise ValueError("Invalid year detected")


def sort_files(source_dir: str = SOURCE_DIR, dest_base_dir: str = DEST_BASE_DIR):
    skipped = []
    moved = 0

    for filename in os.listdir(source_dir):
        source_path = os.path.join(source_dir, filename)

        if not os.path.isfile(source_path):
            continue

        match = FILENAME_PATTERN.search(filename)
        if not match:
            skipped.append(filename)
            continue

        _, day, month, year_short = match.groups()

        if month not in MONTHS:
            skipped.append(filename)
            continue

        year_full = infer_full_year(year_short)
        month_name = MONTHS[month]

        dest_dir = os.path.join(
            dest_base_dir,
            year_full,
            PAPER_NAME,
            month_name,
            day
        )

        os.makedirs(dest_dir, exist_ok=True)

        dest_path = os.path.join(dest_dir, filename)

        # Avoid overwriting files
        if os.path.exists(dest_path):
            print(f"⚠ File already exists, skipping: {filename}")
            continue

        shutil.move(source_path, dest_path)
        moved += 1

    print(f"\n✅ Files moved successfully: {moved}")
    print(f"⚠ Files skipped (invalid format): {len(skipped)}")

    if skipped:
        print("\nSkipped files:")
        for f in skipped:
            print(f"  - {f}")


if __name__ == "__main__":
    # Allow interactive override of source and destination paths
    def _normalize_path(p: str) -> str:
        return os.path.abspath(os.path.expanduser(p.strip().strip('"').strip("'")))

    print("Press Enter to accept the default path shown in brackets.")
    src_input = input(f"Source folder path [{SOURCE_DIR}]: ").strip()
    dst_input = input(f"Destination base folder path [{DEST_BASE_DIR}]: ").strip()

    source = _normalize_path(src_input) if src_input else SOURCE_DIR
    dest_base = _normalize_path(dst_input) if dst_input else DEST_BASE_DIR

    sort_files(source, dest_base)
