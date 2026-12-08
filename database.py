"""SQLite: stores students and daily attendance."""
import sqlite3
from datetime import datetime

DB_FILE = "attendance.db"


def conn():
    c = sqlite3.connect(DB_FILE)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS students (
            reg_no TEXT PRIMARY KEY, name TEXT NOT NULL, department TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT, reg_no TEXT NOT NULL,
            date TEXT NOT NULL, weekday TEXT NOT NULL, time TEXT NOT NULL,
            status TEXT NOT NULL, synced INTEGER DEFAULT 0,
            UNIQUE(reg_no, date))""")        # one record per student per day


def add_student(reg_no, name, dept=""):
    with conn() as c:
        registered = {r[0] for r in c.execute("SELECT reg_no FROM students")}
        if reg_no in registered:             # set -> no duplicate register numbers
            raise ValueError(f"{reg_no} is already registered.")
        c.execute("INSERT INTO students VALUES (?,?,?)", (reg_no, name, dept))


def get_student(reg_no):
    with conn() as c:
        return c.execute("SELECT * FROM students WHERE reg_no=?", (reg_no,)).fetchone()


def scanned_today(date):
    with conn() as c:
        return {r[0] for r in c.execute("SELECT reg_no FROM attendance WHERE date=?", (date,))}


def mark(reg_no, status, now):
    with conn() as c:
        c.execute("INSERT INTO attendance (reg_no,date,weekday,time,status) VALUES (?,?,?,?,?)",
                  (reg_no, now.strftime("%Y-%m-%d"), now.strftime("%A"),
                   now.strftime("%H:%M:%S"), status))


def close_day(date):
    """Everyone who did not scan on `date` becomes Absent. Returns the absentees."""
    weekday = datetime.strptime(date, "%Y-%m-%d").strftime("%A")
    with conn() as c:
        absent = c.execute("""SELECT * FROM students WHERE reg_no NOT IN
                              (SELECT reg_no FROM attendance WHERE date=?)""", (date,)).fetchall()
        for s in absent:
            c.execute("INSERT INTO attendance (reg_no,date,weekday,time,status) "
                      "VALUES (?,?,?,'-','Absent')", (s["reg_no"], date, weekday))
    return absent


def day_records(date):
    with conn() as c:
        return c.execute("""SELECT a.reg_no, s.name, a.time, a.status FROM attendance a
                            JOIN students s ON s.reg_no=a.reg_no
                            WHERE a.date=? ORDER BY a.time""", (date,)).fetchall()


def day_summary(date):
    with conn() as c:
        count = lambda st: c.execute("SELECT COUNT(*) FROM attendance WHERE date=? AND status=?",
                                     (date, st)).fetchone()[0]
        total = c.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    present, late, absent = count("Present"), count("Late"), count("Absent")
    pct = round((present + late) / total * 100, 1) if total else 0.0
    return dict(date=date, total=total, present=present, late=late, absent=absent, pct=pct)


def unsynced():
    with conn() as c:
        return c.execute("""SELECT a.id, a.reg_no, s.name, s.department, a.date, a.weekday,
                                   a.time, a.status FROM attendance a
                            JOIN students s ON s.reg_no=a.reg_no
                            WHERE a.synced=0 ORDER BY a.id""").fetchall()


def mark_synced(ids):
    with conn() as c:
        c.executemany("UPDATE attendance SET synced=1 WHERE id=?", [(i,) for i in ids])
