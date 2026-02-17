import os
import calendar

# Base directory
BASE_PATH = r"C:\Users\bimbwaga\Desktop\NEWSPAPERS_DUPLICATES"

# Newspapers
NEWSPAPERS_DUPLICATES = [
    "BUSINESS DAILY",
    "TAIFA LEO",
    "THE EAST AFRICA",
    "DAILY NATION"
]

# Year range
START_YEAR = 1961
END_YEAR = 1969

for year in range(START_YEAR, END_YEAR + 1):
    print(f"Creating structure for year {year}...")

    for paper in NEWSPAPERS_DUPLICATES:
        print(f" - {paper}")

        for month in range(1, 13):
            month_name = calendar.month_name[month].upper()

            # Correct number of days in month (handles leap years)
            days_in_month = calendar.monthrange(year, month)[1]

            # Full path: BASE/YEAR/NEWSPAPER/MONTH
            month_path = os.path.join(
                BASE_PATH,
                str(year),
                paper,
                month_name
            )

            # Create month directory
            os.makedirs(month_path, exist_ok=True)

            # Create day directories (01, 02, ...)
            for day in range(1, days_in_month + 1):
                day_folder = f"{day:02d}"
                os.makedirs(os.path.join(month_path, day_folder), exist_ok=True)

print("✅ Completed: Years 1961–1969 with all newspapers, months, and days created.")
