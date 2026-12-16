import os
import io
import csv
import shutil
import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, Response, send_file, flash
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
SOURCE_DB = os.path.join(BASE, "attendance.db")

if os.environ.get("VERCEL"):
    DB = "/tmp/attendance.db"
    if not os.path.exists(DB) and os.path.exists(SOURCE_DB):
        shutil.copy2(SOURCE_DB, DB)
else:
    DB = SOURCE_DB

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "replace-this-before-deployment")

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT);
        CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, roll_no TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            department TEXT DEFAULT 'CSE', email TEXT, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, title TEXT NOT NULL, subject TEXT NOT NULL,
            started_at TEXT NOT NULL, ended_at TEXT, active INTEGER DEFAULT 1);
                CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id),
            session_id INTEGER NOT NULL REFERENCES sessions(id), marked_at TEXT NOT NULL,
            UNIQUE(student_id, session_id));
        """)
        admin_pw = os.environ.get("ADMIN_PASSWORD", "admin123")
        pw_hash = generate_password_hash(admin_pw)
        if not c.execute("SELECT id FROM admins WHERE username='admin'").fetchone():
            c.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)", ("admin", pw_hash))
        else:
            c.execute("UPDATE admins SET password_hash=? WHERE username='admin'", (pw_hash,))


init_db()

def protected(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin_pw = os.environ.get("ADMIN_PASSWORD", "admin123")
        with connect() as c:
            u = c.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
            if u and (check_password_hash(u["password_hash"], password) or (username == "admin" and password == admin_pw)):
                session["admin"] = u["id"]
                return redirect(url_for("dashboard"))
            if username == "admin" and password == admin_pw:
                session["admin"] = 1
                return redirect(url_for("dashboard"))
        flash("Invalid username or password.")
    return render_template("login.html")
    

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/")
@protected
def dashboard():
    with connect() as c:
        stats = {
            "students": c.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "sessions": c.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
            "today": c.execute("SELECT COUNT(*) FROM attendance WHERE date(marked_at)=date('now','localtime')").fetchone()[0],
            "active": c.execute("SELECT COUNT(*) FROM sessions WHERE active=1").fetchone()[0]
        }
        recent = c.execute("""SELECT a.marked_at,s.name,s.roll_no,se.title FROM attendance a
            JOIN students s ON s.id=a.student_id JOIN sessions se ON se.id=a.session_id
            ORDER BY a.id DESC LIMIT 8""").fetchall()
        active = c.execute("SELECT * FROM sessions WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
    return render_template("dashboard.html", stats=stats, recent=recent, active=active)

@app.get("/students")
@protected
def students():
    with connect() as c:
        rows = c.execute("SELECT * FROM students ORDER BY name").fetchall()
    return render_template("students.html", students=rows)

@app.post("/api/students")
@protected
def add_student():
    d = request.get_json(silent=True) or request.form.to_dict() or {}
    roll = (d.get("roll_no") or d.get("roll") or d.get("rollNumber") or "").strip()
    name = (d.get("name") or d.get("full_name") or d.get("student_name") or "").strip()
    if not roll or not name:
        return jsonify(ok=False, error="Roll number and name are required."), 400
    try:
        with connect() as c:
            c.execute("INSERT INTO students(roll_no,name,department,email,created_at) VALUES(?,?,?,?,?)",
                (roll, name, (d.get("department") or "CSE").strip(), (d.get("email") or "").strip(), datetime.now().isoformat(timespec="seconds")))
        return jsonify(ok=True)
    except sqlite3.IntegrityError:
        return jsonify(ok=False, error="Roll number already exists."), 409

@app.post("/api/students/<int:sid>/delete")
@protected
def delete_student(sid):
    with connect() as c:
        c.execute("DELETE FROM attendance WHERE student_id=?", (sid,))
        c.execute("DELETE FROM students WHERE id=?", (sid,))
    return jsonify(ok=True)

@app.get("/sessions")
@protected
def sessions_page():
    with connect() as c:
        rows = c.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
    return render_template("sessions.html", sessions=rows)

@app.post("/api/sessions")
@protected
def create_session():
    d = request.get_json(force=True)
    title = (d.get("title") or "").strip()
    subject = (d.get("subject") or "").strip()
    if not title or not subject:
        return jsonify(ok=False, error="Enter a title and subject."), 400
    with connect() as c:
        c.execute("UPDATE sessions SET active=0,ended_at=? WHERE active=1", (datetime.now().isoformat(timespec="seconds"),))
        cur = c.execute("INSERT INTO sessions(title,subject,started_at,active) VALUES(?,?,?,1)",
            (title, subject, datetime.now().isoformat(timespec="seconds")))
        sid = cur.lastrowid
    return jsonify(ok=True, id=sid)

@app.post("/api/sessions/<int:sid>/close")
@protected
def close_session(sid):
    with connect() as c:
        c.execute("UPDATE sessions SET active=0,ended_at=? WHERE id=?", (datetime.now().isoformat(timespec="seconds"), sid))
    return jsonify(ok=True)

@app.get("/live")
@protected
def live():
    with connect() as c:
        active = c.execute("SELECT * FROM sessions WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
    return render_template("live.html", active=active)

@app.post("/api/manual-attendance")
@protected
def manual_attendance():
    d = request.get_json(force=True)
    sid = d.get("student_id")
    with connect() as c:
        active = c.execute("SELECT id FROM sessions WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
        student = c.execute("SELECT id FROM students WHERE id=?", (sid,)).fetchone()
        if not active:
            return jsonify(ok=False, error="Start a session first."), 400
        if not student:
            return jsonify(ok=False, error="Student not found."), 404
        cur = c.execute("INSERT OR IGNORE INTO attendance(student_id,session_id,marked_at) VALUES(?,?,?)",
            (sid, active["id"], datetime.now().isoformat(timespec="seconds")))
        added = cur.rowcount > 0
    return jsonify(ok=True, marked=added, message="Attendance marked." if added else "Already marked for this session.")

@app.get("/api/students-list")
@protected
def student_list():
    with connect() as c:
        rows = c.execute("SELECT id,roll_no,name FROM students ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])

@app.get("/attendance")
@protected
def attendance():
    with connect() as c:
        rows = c.execute("""SELECT a.id,s.roll_no,s.name,se.title,se.subject,a.marked_at FROM attendance a
            JOIN students s ON s.id=a.student_id JOIN sessions se ON se.id=a.session_id ORDER BY a.id DESC""").fetchall()
    return render_template("attendance.html", rows=rows)

@app.get("/export.csv")
@protected
def export_csv():
    with connect() as c:
        rows = c.execute("""SELECT s.roll_no,s.name,se.title,se.subject,a.marked_at FROM attendance a
            JOIN students s ON s.id=a.student_id JOIN sessions se ON se.id=a.session_id ORDER BY a.id DESC""").fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Roll Number", "Student", "Session", "Subject", "Marked At"])
    w.writerows([tuple(r) for r in rows])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=attendance.csv"})

@app.get("/export.pdf")
@protected
def export_pdf():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    with connect() as c:
        rows = c.execute("""SELECT s.roll_no,s.name,se.title,se.subject,a.marked_at FROM attendance a
            JOIN students s ON s.id=a.student_id JOIN sessions se ON se.id=a.session_id ORDER BY a.id DESC""").fetchall()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4))
    data = [["Roll No.", "Student", "Session", "Subject", "Marked At"]] + [list(r) for r in rows]
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#172b4d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), .4, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 6)
    ]))
    doc.build([Paragraph("Smart Attendance Report", getSampleStyleSheet()["Title"]), Spacer(1, 14), t])
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="attendance_report.pdf", mimetype="application/pdf")

if __name__ == "__main__":
    app.run(debug=True)
