"""Google Sheets: a separate worksheet for every day, e.g. '2026-12-08 Tuesday'."""
import json
import gspread
from google.oauth2.service_account import Credentials

CREDENTIALS_FILE = "credentials.json"
SPREADSHEET_NAME = "Attendance System"
SPREADSHEET_ID = ""      # optional: paste the long id from the sheet's URL (docs.google.com/spreadsheets/d/<ID>/edit)
SCOPES = ["https://www.googleapis.com/auth/spreadsheets",
          "https://www.googleapis.com/auth/drive"]


def _sheet(book, title, header):
    try:
        return book.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = book.add_worksheet(title=title, rows=1000, cols=10)
        ws.append_row(header)
        return ws


def _book():
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)
    client = gspread.authorize(creds)
    email = json.load(open(CREDENTIALS_FILE))["client_email"]
    try:
        if SPREADSHEET_ID:
            return client.open_by_key(SPREADSHEET_ID)
        files = client.list_spreadsheet_files()          # sheets this key can see
        same = [f for f in files if f["name"].strip().lower() == SPREADSHEET_NAME.strip().lower()]
        if not same and len(files) == 1:                 # only one shared sheet -> use it
            same = files
        if not same:
            raise RuntimeError(f"No sheet named '{SPREADSHEET_NAME}' is shared with {email}. "
                               f"Sheets visible: {[f['name'] for f in files]}")
        return client.open_by_key(same[0]["id"])
    except gspread.exceptions.APIError as e:
        detail = getattr(getattr(e, "response", None), "text", str(e))
        raise RuntimeError(f"Google API error: {detail}")


def push_rows(rows):
    """Send attendance rows to the worksheet of their own day. Returns the synced ids."""
    book = _book()
    days = {}
    for r in rows:
        days.setdefault((r["date"], r["weekday"]), []).append(r)
    for (date, weekday), items in days.items():
        ws = _sheet(book, f"{date} {weekday}",
                    ["Register No", "Name", "Department", "Date", "Day", "Time", "Status"])
        ws.append_rows([[r["reg_no"], r["name"], r["department"], r["date"],
                         r["weekday"], r["time"], r["status"]] for r in items],
                       value_input_option="USER_ENTERED")
    return [r["id"] for r in rows]


def push_summary(s):
    ws = _sheet(_book(), "Daily Summary",
                ["Date", "Total", "Present", "Late", "Absent", "Attendance %"])
    ws.append_row([s["date"], s["total"], s["present"], s["late"], s["absent"], s["pct"]])
