"""Barcode Attendance System  -  Tkinter screen
Student ID card -> Scanner -> Python -> SQLite -> Google Sheets
Run:  python main.py
"""
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime, time

import database as db

# ---------------- settings ----------------
PRESENT_UNTIL = time(9, 15)     # on/before = Present, after = Late, no scan = Absent
ENABLE_SHEETS = True            # False = work without Google Sheets
REG_MIN, REG_MAX = 4, 15        # register number: digits only, 4-15 long

COLOR = {"Idle": "#5b6abf", "Present": "#2e9e5b", "Late": "#e8912d", "Error": "#d64545"}
ICON = {"Idle": "▣", "Present": "✔", "Late": "⏰", "Error": "✖"}
BG = "#f3f4fb"


# ---------------- checks ----------------
def check_reg_no(text):
    code = text.strip()
    if not code.isdigit():
        raise ValueError(f"Invalid barcode '{code}' - digits only")
    if not REG_MIN <= len(code) <= REG_MAX:
        raise ValueError(f"Invalid length - must be {REG_MIN}-{REG_MAX} digits")
    return code


def check_name(text):
    name = " ".join(text.split())
    if not name or not name.replace(".", "").replace(" ", "").isalpha():
        raise ValueError("Name must have letters only")
    return name


def get_status(now):
    if now.time() <= PRESENT_UNTIL:
        return "Present"
    else:
        return "Late"


# ---------------- Google Sheets (runs in background) ----------------
sync_lock = threading.Lock()


def sync(summary=None):
    if not ENABLE_SHEETS or not sync_lock.acquire(blocking=False):
        return
    print("Sync function started")

    def work():
        try:
            import sheets_sync
            rows = db.unsynced()
            if rows:
                db.mark_synced(sheets_sync.push_rows(rows))
            if summary:
                sheets_sync.push_summary(summary)
            print("Google Sheets updated")
        except Exception as e:                       # offline / no key: data stays in SQLite
            print("Google Sheets not updated:", e)
        finally:
            sync_lock.release()

    threading.Thread(target=work, daemon=True).start()


# ---------------- screen ----------------
class App:
    def __init__(self, root):
        self.root = root
        root.title("Barcode Attendance System")
        root.geometry("560x680")
        root.configure(bg=BG)

        tk.Label(root, text="Attendance System", font=("Segoe UI", 24, "bold"),
                 bg=BG, fg="#2d3a8c").pack(pady=(20, 0))
        tk.Label(root, text=f"{datetime.now():%A, %d %B %Y}", font=("Segoe UI", 12),
                 bg=BG, fg="#666").pack(pady=(0, 14))

        tk.Label(root, text="Scan ID card here", font=("Segoe UI", 11), bg=BG).pack()
        self.entry = tk.Entry(root, font=("Segoe UI", 20), justify="center", relief="solid")
        self.entry.pack(fill="x", padx=50, ipady=8)
        self.entry.bind("<Return>", self.scan)       # scanner types the number + Enter
        self.entry.focus()

        self.card = tk.Frame(root, height=240)
        self.card.pack(fill="x", padx=40, pady=20)
        self.card.pack_propagate(False)
        self.icon = tk.Label(self.card, font=("Segoe UI", 54), fg="white")
        self.big = tk.Label(self.card, font=("Segoe UI", 24, "bold"), fg="white", wraplength=440)
        self.small = tk.Label(self.card, font=("Segoe UI", 13), fg="white", wraplength=440)
        for w in (self.icon, self.big, self.small):
            w.pack(expand=True)
        self.show("Idle", "Ready to scan", "")

        self.stats = tk.Label(root, font=("Segoe UI", 12, "bold"), bg=BG, fg="#2d3a8c")
        self.stats.pack(pady=4)

        row = tk.Frame(root, bg=BG)
        row.pack(pady=14)
        for text, cmd in [("Register Student", self.register),
                          ("View Today", self.view_today),
                          ("Close Day", self.close_day)]:
            tk.Button(row, text=text, command=cmd, font=("Segoe UI", 11, "bold"),
                      bg="#2d3a8c", fg="white", padx=12, pady=6,
                      relief="flat").pack(side="left", padx=6)

        self.today = ""
        self.scanned = set()
        self.refresh()

    # ----- helpers -----
    def show(self, kind, big, small):
        for w in (self.card, self.icon, self.big, self.small):
            w.configure(bg=COLOR[kind])
        self.icon.configure(text=ICON[kind])
        self.big.configure(text=big)
        self.small.configure(text=small)

    def refresh(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self.today:                      # new day -> reload the set
            self.today = today
            self.scanned = db.scanned_today(today)
        s = db.day_summary(today)
        self.stats.configure(text=f"Total {s['total']}  |  Present {s['present']}  |  "
                                  f"Late {s['late']}  |  Absent {s['absent']}  |  {s['pct']}%")

    # ----- scan -----
    def scan(self, event=None):
        raw = self.entry.get()
        self.entry.delete(0, tk.END)
        try:
            self.refresh()
            reg_no = check_reg_no(raw)
            student = db.get_student(reg_no)
            if student is None:
                raise ValueError(f"{reg_no} is not a registered student")
            if reg_no in self.scanned:
                raise ValueError(f"{student['name']} already scanned today")
            now = datetime.now()
            status = get_status(now)
            db.mark(reg_no, status, now)
            self.scanned.add(reg_no)
            self.show(status, student["name"],
                      f"Register No: {reg_no}\n{status} at {now:%H:%M:%S}")
            sync()
        except ValueError as e:
            self.show("Error", "Error", str(e))
        except Exception as e:
            self.show("Error", "Unexpected error", str(e))
        self.refresh()

    # ----- register -----
    def register(self):
        win = tk.Toplevel(self.root)
        win.title("Register Student")
        win.geometry("340x300")
        win.configure(bg=BG)
        boxes = []
        for label in ("Register No", "Name", "Department"):
            tk.Label(win, text=label, bg=BG).pack(pady=(12, 0))
            e = tk.Entry(win, font=("Segoe UI", 12))
            e.pack(ipady=3)
            boxes.append(e)

        def save():
            try:
                reg_no = check_reg_no(boxes[0].get())
                name = check_name(boxes[1].get())
                db.add_student(reg_no, name, boxes[2].get().strip())
                messagebox.showinfo("Saved", f"{reg_no} - {name} registered", parent=win)
                for e in boxes:
                    e.delete(0, tk.END)
                boxes[0].focus()
                self.refresh()
            except ValueError as err:
                messagebox.showerror("Error", str(err), parent=win)

        tk.Button(win, text="Save", command=save, bg="#2e9e5b", fg="white",
                  font=("Segoe UI", 11, "bold"), padx=20).pack(pady=16)
        boxes[0].focus()

    # ----- view today -----
    def view_today(self):
        win = tk.Toplevel(self.root)
        win.title(f"Attendance - {self.today}")
        win.geometry("520x380")
        table = ttk.Treeview(win, columns=("reg", "name", "time", "status"), show="headings")
        for col, text, width in [("reg", "Register No", 120), ("name", "Name", 190),
                                 ("time", "Time", 90), ("status", "Status", 90)]:
            table.heading(col, text=text)
            table.column(col, width=width)
        table.pack(fill="both", expand=True)
        for r in db.day_records(self.today):
            table.insert("", "end", values=(r["reg_no"], r["name"], r["time"], r["status"]))

    # ----- close day -----
    def close_day(self):
        if not messagebox.askyesno("Close Day", "Mark everyone who did not scan as Absent?"):
            return
        absent = db.close_day(self.today)
        s = db.day_summary(self.today)
        names = "\n".join(f"{a['reg_no']}  {a['name']}" for a in absent) or "None"
        messagebox.showinfo("Absent Report",
                            f"ABSENT:\n{names}\n\nPresent {s['present']} | Late {s['late']} | "
                            f"Absent {s['absent']}\nAttendance {s['pct']}%")
        self.scanned = db.scanned_today(self.today)
        sync(summary=s)
        self.refresh()


if __name__ == "__main__":
    db.init_db()
    root = tk.Tk()
    App(root)
    sync()
    root.mainloop()
