"""Smart Office Room Booking System - Flask + SQLite (IT234 Mini-Project)"""
import os, sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, abort, g

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "Smart_Office.db")
app = Flask(__name__)
app.secret_key = "it234-smart-office"

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")   # เปิดการบังคับใช้ Foreign Key
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d: d.close()

# ---------- ตั้งค่าตาราง: pk, SQL JOIN ที่ใช้แสดงผล, ฟิลด์ฟอร์ม ----------
# field = (column, label, type, extra)   type: text/number/date/time/select/fk
FK_EMP  = "SELECT emp_id, first_name||' '||last_name FROM employees ORDER BY first_name"
FK_ROOM = "SELECT room_id, room_name||' (Floor '||floor||')' FROM rooms ORDER BY room_name"
FK_DEPT = "SELECT dept_id, dept_name FROM departments ORDER BY dept_name"
T = {
 "bookings": dict(pk="booking_id", title="Bookings", order="b.booking_date DESC, b.start_time",
   sql="""SELECT b.booking_id AS ID, b.booking_date AS Date, b.start_time||'-'||b.end_time AS Time,
          r.room_name AS Room, e.first_name||' '||e.last_name AS Booked_By, d.dept_name AS Department,
          b.attendees AS Attendees, b.purpose AS Purpose, b.status AS Status
          FROM bookings b JOIN employees e ON b.emp_id=e.emp_id
          JOIN rooms r ON b.room_id=r.room_id JOIN departments d ON e.dept_id=d.dept_id""",
   fields=[("emp_id","Employee","fk",FK_EMP),("room_id","Room","fk",FK_ROOM),("booking_date","Date","date",None),
           ("start_time","Start","time",None),("end_time","End","time",None),("attendees","Attendees","number",None),
           ("purpose","Purpose","text",None),("status","Status","select",["Confirmed","Pending","Cancelled"])]),
 "employees": dict(pk="emp_id", title="Employees", order="e.emp_id",
   sql="""SELECT e.emp_id AS ID, e.first_name||' '||e.last_name AS Name, e.email AS Email, e.position AS Position,
          d.dept_name AS Department, e.hire_date AS Hire_Date
          FROM employees e JOIN departments d ON e.dept_id=d.dept_id""",
   fields=[("first_name","First name","text",None),("last_name","Last name","text",None),("email","Email","text",None),
           ("position","Position","text",None),("hire_date","Hire date","date",None),("dept_id","Department","fk",FK_DEPT)]),
 "departments": dict(pk="dept_id", title="Departments", order="d.dept_id",
   sql="""SELECT d.dept_id AS ID, d.dept_name AS Department, d.floor AS Floor, d.phone AS Phone,
          COUNT(e.emp_id) AS Employees FROM departments d LEFT JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_id""",
   fields=[("dept_name","Department name","text",None),("floor","Floor","number",None),("phone","Phone","text",None)]),
 "rooms": dict(pk="room_id", title="Rooms", order="r.room_id",
   sql="""SELECT r.room_id AS ID, r.room_name AS Room, r.floor AS Floor, r.capacity AS Capacity, r.room_type AS Type,
          COUNT(DISTINCT q.equip_id) AS Equipment FROM rooms r LEFT JOIN equipment q ON r.room_id=q.room_id GROUP BY r.room_id""",
   fields=[("room_name","Room name","text",None),("floor","Floor","number",None),("capacity","Capacity","number",None),
           ("room_type","Type","select",["Meeting","Training","Huddle","Boardroom"])]),
 "equipment": dict(pk="equip_id", title="Equipment", order="q.equip_id",
   sql="""SELECT q.equip_id AS ID, q.equip_name AS Equipment, q.equip_type AS Type, q.serial_no AS Serial_No,
          r.room_name AS Room, q.status AS Status FROM equipment q JOIN rooms r ON q.room_id=r.room_id""",
   fields=[("equip_name","Equipment name","text",None),("equip_type","Type","text",None),("serial_no","Serial no.","text",None),
           ("status","Status","select",["Working","Under Repair","Retired"]),("room_id","Room","fk",FK_ROOM)]),
}
ALIAS = {"bookings":"b","employees":"e","departments":"d","rooms":"r","equipment":"q"}

def cfg(t):
    if t not in T: abort(404)
    return T[t]

def options(c):
    out = {}
    for col, _, typ, extra in c["fields"]:
        out[col] = [tuple(r) for r in db().execute(extra).fetchall()] if typ == "fk" else (extra if typ == "select" else None)
    return out

def room_conflict(room_id, date, start, end, ignore=None):
    """ห้องเดียวกัน วันเดียวกัน เวลาซ้อนกัน (ยกเว้นรายการที่ยกเลิก) ถือว่าจองซ้ำ"""
    q = """SELECT COUNT(*) FROM bookings WHERE room_id=? AND booking_date=? AND status!='Cancelled'
           AND start_time<? AND end_time>? AND booking_id!=?"""
    return db().execute(q, (room_id, date, end, start, ignore or -1)).fetchone()[0] > 0

def validate(t, v, ignore=None):
    if t != "bookings": return None
    if v["start_time"] >= v["end_time"]: return "End time must be after start time."
    cap = db().execute("SELECT capacity FROM rooms WHERE room_id=?", (v["room_id"],)).fetchone()
    if cap and int(v["attendees"]) > cap[0]: return f"Attendees exceed room capacity ({cap[0]})."
    if v["status"] != "Cancelled" and room_conflict(v["room_id"], v["booking_date"], v["start_time"], v["end_time"], ignore):
        return "This room is already booked in that time slot."

# ---------- Dashboard ----------
@app.route("/")
def index():
    q = lambda s: db().execute(s).fetchall()
    counts = {t: q(f"SELECT COUNT(*) FROM {t}")[0][0] for t in T}
    by_dept = q("""SELECT d.dept_name, COUNT(b.booking_id) AS n FROM departments d
        LEFT JOIN employees e ON d.dept_id=e.dept_id LEFT JOIN bookings b ON e.emp_id=b.emp_id AND b.status!='Cancelled'
        GROUP BY d.dept_id ORDER BY n DESC, d.dept_name LIMIT 6""")
    by_room = q("""SELECT r.room_name, r.capacity, COUNT(b.booking_id) AS n FROM rooms r
        LEFT JOIN bookings b ON r.room_id=b.room_id AND b.status!='Cancelled' GROUP BY r.room_id ORDER BY n DESC LIMIT 6""")
    broken = q("""SELECT q.equip_name, q.serial_no, r.room_name, q.status FROM equipment q JOIN rooms r ON q.room_id=r.room_id
        WHERE q.status!='Working' ORDER BY q.status""")
    recent = q(T["bookings"]["sql"] + " ORDER BY b.booking_date DESC, b.start_time LIMIT 6")
    return render_template("index.html", counts=counts, by_dept=by_dept, by_room=by_room, broken=broken, recent=recent)

# ---------- CRUD ทุกตาราง ----------
@app.route("/<t>")
def list_(t):
    c = cfg(t); kw = request.args.get("q", "").strip()
    sql = c["sql"]; params = []
    rows = db().execute(sql + " ORDER BY " + c["order"]).fetchall()
    if kw: rows = [r for r in rows if kw.lower() in " ".join(str(x) for x in tuple(r)).lower()]
    return render_template("list.html", t=t, c=c, rows=rows, cols=rows[0].keys() if rows else [], kw=kw)

@app.route("/<t>/new", methods=["GET", "POST"])
def create(t):
    c = cfg(t)
    if request.method == "POST":
        v = {f[0]: request.form.get(f[0], "").strip() for f in c["fields"]}
        err = validate(t, v)
        if not err:
            try:
                cols = [k for k in v]; vals = [v[k] if v[k] != "" else None for k in cols]
                db().execute(f"INSERT INTO {t}({','.join(cols)}) VALUES ({','.join('?'*len(cols))})", vals)
                db().commit(); flash(f"Added to {c['title']} successfully.", "ok")
                return redirect(url_for("list_", t=t))
            except sqlite3.DatabaseError as e: err = f"Cannot save: {e}"
        flash(err, "err"); return render_template("form.html", t=t, c=c, v=v, opts=options(c), mode="Add")
    return render_template("form.html", t=t, c=c, v={}, opts=options(c), mode="Add")

@app.route("/<t>/<int:i>/edit", methods=["GET", "POST"])
def edit(t, i):
    c = cfg(t)
    row = db().execute(f"SELECT * FROM {t} WHERE {c['pk']}=?", (i,)).fetchone() or abort(404)
    if request.method == "POST":
        v = {f[0]: request.form.get(f[0], "").strip() for f in c["fields"]}
        err = validate(t, v, ignore=i)
        if not err:
            try:
                sets = ",".join(f"{k}=?" for k in v)
                db().execute(f"UPDATE {t} SET {sets} WHERE {c['pk']}=?", [x if x != "" else None for x in v.values()] + [i])
                db().commit(); flash(f"Updated record #{i} successfully.", "ok")
                return redirect(url_for("list_", t=t))
            except sqlite3.DatabaseError as e: err = f"Cannot save: {e}"
        flash(err, "err"); return render_template("form.html", t=t, c=c, v=v, opts=options(c), mode="Edit", i=i)
    return render_template("form.html", t=t, c=c, v=dict(row), opts=options(c), mode="Edit", i=i)

@app.route("/<t>/<int:i>/delete", methods=["POST"])
def delete(t, i):
    c = cfg(t)
    try:
        db().execute(f"DELETE FROM {t} WHERE {c['pk']}=?", (i,)); db().commit()
        flash(f"Deleted record #{i}.", "ok")
    except sqlite3.IntegrityError:
        flash("Cannot delete: this record is still referenced by other tables (Foreign Key).", "err")
    return redirect(url_for("list_", t=t))

if __name__ == "__main__":
    if not os.path.exists(DB):
        import init_db; init_db.main()
    app.run(debug=True)
