"""สร้าง Smart_Office.db พร้อมตาราง 5 ตาราง และ Mock Data (รัน: python init_db.py)"""
import sqlite3, os, random
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Smart_Office.db")
SCHEMA = """
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS bookings; DROP TABLE IF EXISTS equipment;
DROP TABLE IF EXISTS employees; DROP TABLE IF EXISTS rooms; DROP TABLE IF EXISTS departments;

CREATE TABLE departments (
  dept_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  dept_name TEXT NOT NULL UNIQUE,
  floor     INTEGER NOT NULL,
  phone     TEXT
);
CREATE TABLE employees (
  emp_id     INTEGER PRIMARY KEY AUTOINCREMENT,
  first_name TEXT NOT NULL,
  last_name  TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  position   TEXT,
  hire_date  TEXT NOT NULL,
  dept_id    INTEGER NOT NULL,
  FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);
CREATE TABLE rooms (
  room_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  room_name TEXT NOT NULL UNIQUE,
  floor     INTEGER NOT NULL,
  capacity  INTEGER NOT NULL CHECK (capacity > 0),
  room_type TEXT NOT NULL CHECK (room_type IN ('Meeting','Training','Huddle','Boardroom'))
);
CREATE TABLE equipment (
  equip_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  equip_name TEXT NOT NULL,
  equip_type TEXT NOT NULL,
  serial_no  TEXT NOT NULL UNIQUE,
  status     TEXT NOT NULL DEFAULT 'Working' CHECK (status IN ('Working','Under Repair','Retired')),
  room_id    INTEGER NOT NULL,
  FOREIGN KEY (room_id) REFERENCES rooms(room_id)
);
CREATE TABLE bookings (
  booking_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  emp_id       INTEGER NOT NULL,
  room_id      INTEGER NOT NULL,
  booking_date TEXT NOT NULL,
  start_time   TEXT NOT NULL,
  end_time     TEXT NOT NULL,
  attendees    INTEGER NOT NULL DEFAULT 1 CHECK (attendees > 0),
  purpose      TEXT,
  status       TEXT NOT NULL DEFAULT 'Confirmed' CHECK (status IN ('Confirmed','Pending','Cancelled')),
  FOREIGN KEY (emp_id)  REFERENCES employees(emp_id),
  FOREIGN KEY (room_id) REFERENCES rooms(room_id)
);
"""
depts = [("IT Support",3,"101"),("Human Resources",2,"102"),("Finance",2,"103"),("Marketing",4,"104"),
 ("Sales",4,"105"),("Research & Development",5,"106"),("Legal",2,"107"),("Customer Service",1,"108"),
 ("Logistics",1,"109"),("Executive Office",6,"110")]
emps = [("สมชาย","ใจดี","somchai.j","Network Engineer","2021-03-01",1),("สุดารัตน์","แก้วมณี","sudarat.k","IT Manager","2019-07-15",1),
 ("วิชัย","ศรีสุข","wichai.s","HR Officer","2020-01-10",2),("พิมพ์ชนก","รุ่งเรือง","pimchanok.r","HR Manager","2018-05-20",2),
 ("ธนากร","มั่นคง","thanakorn.m","Accountant","2022-02-14",3),("ณัฐธิดา","บุญมา","nattida.b","Finance Manager","2017-09-01",3),
 ("กิตติพงษ์","วงศ์ใหญ่","kittipong.w","Marketing Executive","2023-04-03",4),("อรอุมา","สุขสันต์","orauma.s","Content Creator","2022-11-21",4),
 ("ปกรณ์","เจริญผล","pakorn.c","Sales Executive","2021-08-09",5),("มนัสนันท์","ทองดี","manatsanan.t","Sales Manager","2016-06-30",5),
 ("ภูริชญ์","อินทร์แก้ว","phurit.i","Data Scientist","2023-01-16",6),("ศิริพร","พงษ์พานิช","siriporn.p","Research Lead","2018-12-03",6),
 ("ชยพล","ลิขิตกุล","chayapon.l","Legal Counsel","2020-10-05",7),("รัตนา","สว่างจิต","rattana.s","Call Center Agent","2024-02-12",8),
 ("อนุชา","พรหมวงศ์","anucha.p","Logistics Coordinator","2022-07-18",9)]
rooms = [("Alpha",1,8,"Meeting"),("Bravo",1,6,"Meeting"),("Charlie",2,12,"Training"),("Delta",2,4,"Huddle"),
 ("Echo",3,20,"Training"),("Foxtrot",3,10,"Meeting"),("Golf",4,4,"Huddle"),("Hotel",5,16,"Boardroom"),
 ("India",5,6,"Meeting"),("Juliet",6,24,"Boardroom")]
eq_types = [("Projector","PJ"),("Smart TV 65\"","TV"),("Whiteboard","WB"),("Video Conference Camera","VC"),
 ("Conference Speaker","SP"),("Wireless Microphone","MIC"),("Air Conditioner","AC")]
status_cycle = ["Working"]*6 + ["Under Repair","Working","Retired"]
purposes = ["Weekly sync","Client meeting","Interview","Training session","Sprint planning","Budget review",
 "Product demo","Brainstorming","Board meeting","Project kickoff"]

def main():
    if os.path.exists(DB): os.remove(DB)
    con = sqlite3.connect(DB); con.executescript(SCHEMA)
    con.executemany("INSERT INTO departments(dept_name,floor,phone) VALUES (?,?,?)", depts)
    con.executemany("INSERT INTO employees(first_name,last_name,email,position,hire_date,dept_id) VALUES (?,?,?,?,?,?)",
        [(f,l,e+"@smartoffice.co.th",p,h,d) for f,l,e,p,h,d in emps])
    con.executemany("INSERT INTO rooms(room_name,floor,capacity,room_type) VALUES (?,?,?,?)", rooms)
    for i in range(15):
        n,c = eq_types[i % len(eq_types)]
        con.execute("INSERT INTO equipment(equip_name,equip_type,serial_no,status,room_id) VALUES (?,?,?,?,?)",
            (n, n.split()[0], f"SN-{c}-{1001+i}", status_cycle[i % len(status_cycle)], i % 10 + 1))
    random.seed(8)
    slots = [("09:00","10:00"),("10:00","12:00"),("13:00","14:30"),("14:30","16:00"),("16:00","17:00")]
    used = set()
    n = 0
    while n < 20:
        r = random.randint(1,10); d = f"2026-12-{random.randint(1,20):02d}"; s = random.choice(slots)
        if (r,d,s) in used: continue
        used.add((r,d,s)); n += 1
        cap = rooms[r-1][2]
        con.execute("INSERT INTO bookings(emp_id,room_id,booking_date,start_time,end_time,attendees,purpose,status) VALUES (?,?,?,?,?,?,?,?)",
            (random.randint(1,15), r, d, s[0], s[1], random.randint(2,cap), random.choice(purposes),
             random.choice(["Confirmed"]*4+["Pending","Cancelled"])))
    con.commit()
    for t in ("departments","employees","rooms","equipment","bookings"):
        print(t, con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    con.close()
if __name__ == "__main__": main()
