# Barcode Attendance System
Student ID Card -> Barcode Scanner -> Python (Tkinter) -> SQLite -> Google Sheets

## Features
- Register students (Register No + Name + Department)
- Scan ID card: shows name instantly; Present (on time) / Late (after time) using if-else
- Absent report when the day is closed, daily attendance percentage
- Duplicate scan prevention (set + UNIQUE key), wrong barcode handled with exceptions
- Every day has its own worksheet in Google Sheets (e.g. `2026-12-08 Tuesday`)

## Files
- `main.py` - screen (Tkinter) and logic
- `database.py` - SQLite code
- `sheets_sync.py` - Google Sheets code

## Run
    pip install -r requirements.txt
    python main.py

Class time and Google Sheets on/off are at the top of `main.py`.

## Google Sheets (optional)
Create a service account, save its key as `credentials.json` in this folder, create a sheet
named `Attendance System` and share it with the service-account email.
Never upload `credentials.json` or `attendance.db` to GitHub.
