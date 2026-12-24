"""Run:  py test_portal.py   (same folder as hr_tracker.py). Uses a temporary database."""
import io, os, re, html, tempfile, datetime as dt
from PIL import Image
from openpyxl import load_workbook
import hr_tracker as h

tmp = tempfile.mkdtemp()
h.DATA_DIR = tmp
h.DB = os.path.join(tmp, "test.db")
h.LEGACY_DB = h.DB
h.BACKUP_DIR = os.path.join(tmp, "backups")
h.init()
c = h.app.test_client()
fails = []

def check(name, ok):
    print("PASS" if ok else "FAIL", "-", name)
    if not ok: fails.append(name)

def one(sql, *a):
    k = h.db(); r = k.execute(sql, a).fetchone(); k.close(); return r

def post(url, **data):
    return c.post(url, data=data, follow_redirects=True, content_type="multipart/form-data")

def popup(name, response, text, error=False):
    """Check a pop-up with this text and colour (green = success, red = error)."""
    found = re.findall(r'<div class="toast( warn)?"><span>(.*?)</span>', response.get_data(as_text=True), re.S)
    check("Pop-up: " + name, any(text in html.unescape(msg) and bool(warn) == error for warn, msg in found))

month = dt.date.today().strftime("%Y-%m")

check("Pages need login", "/login" in c.get("/").headers.get("Location", ""))
check("Wrong password refused", b"Invalid username" in post("/login", username="admin", password="x").data)
check("Login", post("/login", username="admin", password="admin").status_code == 200)

# Employees
for eid, group in (("T1", "Mega"), ("T2", "Oxy")):
    post("/form/employees/new", emp_id=eid, name="Test " + group, employee_group=group,
         joining_date="2025-01-01", basic_salary="1000", designation="Driver")
    check(f"Add {group} employee", one("SELECT 1 FROM employees WHERE emp_id=?", eid))
post("/form/employees/new", emp_id="T1", name="Copy")
check("Duplicate ID refused", one("SELECT COUNT(*) FROM employees WHERE emp_id='T1'")[0] == 1)
rid = one("SELECT rowid FROM employees WHERE emp_id='T1'")[0]
post(f"/form/employees/{rid}", emp_id="T1", name="Edited", employee_group="Mega",
     joining_date="2025-01-01", basic_salary="1500")
check("Edit employee", one("SELECT name FROM employees WHERE emp_id='T1'")[0] == "Edited")
post("/emp/T1/status", status="Terminated")
check("Change status", one("SELECT employment_status FROM employees WHERE emp_id='T1'")[0] == "Terminated")
for url in ("/", "/t/employees", "/t/employees?group=Oxy", "/t/employees?q=Edited", "/emp/T1", "/payroll",
            "/t/vehicles", "/t/company", f"/payroll/edit/T1?month={month}"):
    check("Open " + url, c.get(url).status_code == 200)

# Photo
png = io.BytesIO(); Image.new("RGB", (50, 50), "red").save(png, "PNG")
post("/emp/T1/photo", photo=(io.BytesIO(png.getvalue()), "me.png"))
check("Upload photo", c.get("/emp/T1/photo").data == png.getvalue())
post("/emp/T1/photo/delete")
check("Remove photo", c.get("/emp/T1/photo").status_code == 404)

# Documents
post("/emp/T1/documents/upload", document=(io.BytesIO(b"%PDF-1.4 test"), "a.pdf"))
doc = one("SELECT id FROM employee_documents WHERE emp_id='T1'")
check("Upload document", doc)
if doc:
    check("Download document", c.get(f"/emp/T1/documents/{doc[0]}").data.startswith(b"%PDF"))
    post(f"/emp/T1/documents/{doc[0]}/delete")
    check("Delete document", not one("SELECT 1 FROM employee_documents"))

# Leave
post("/emp/T1/leave", from_date="2026-03-01", to_date="2026-03-05", flight="Own")
leave = one("SELECT rowid FROM leaves WHERE emp_id='T1'")
check("Add leave", leave)
post("/emp/T1/leave", from_date="2026-03-03", to_date="2026-03-04")
check("Overlapping leave refused", one("SELECT COUNT(*) FROM leaves")[0] == 1)
if leave:
    post(f"/leave/{leave[0]}/edit", from_date="2026-03-01", to_date="2026-03-06", flight="Own")
    check("Edit leave", one("SELECT to_date FROM leaves")[0] == "2026-03-06")
    post(f"/delete/leaves/{leave[0]}")
    check("Delete leave", not one("SELECT 1 FROM leaves"))

# Payroll, logos, downloads
post(f"/payroll/edit/T1?month={month}", month=month, working_days="30", actual_days="30",
     overtime="100", advance="0", deduction="0")
check("Save salary details", one("SELECT 1 FROM payroll WHERE emp_id='T1'"))
for eid, logo in (("T1", h.MEGA_LOGO_JPEG_B64), ("T2", h.OXY_LOGO_JPEG_B64)):
    pdf = c.get(f"/payroll/slip/{eid}?month={month}").data
    try:
        img = h.base64.b64decode(logo)
        Image.open(io.BytesIO(img)).load()
        ok = pdf.startswith(b"%PDF") and img in pdf
    except Exception:
        ok = False
    check(f"Payslip with logo ({eid})", ok)
for url, start in ((f"/payroll/export/all?month={month}", b"%PDF"), ("/emp/T1/salary-history.pdf", b"%PDF"),
                   ("/emp/T1/salary-history.xlsx", b"PK"), ("/dash/export/pdf", b"%PDF"),
                   ("/dash/export/xlsx", b"PK"), ("/export/Employees", b"PK"), ("/export/Leaves", b"PK"),
                   ("/export/Vehicles", b"PK"), ("/export/Company", b"PK"), ("/template/Employees", b"PK"),
                   (f"/payroll/excel?month={month}", b"PK")):
    check("Download " + url, c.get(url).data.startswith(start))

# Import
wb = load_workbook(io.BytesIO(c.get("/template/Vehicles").data))
wb["Vehicles"].append(["V9", "Imported truck"])
x = io.BytesIO(); wb.save(x); x.seek(0)
post("/import/Vehicles", f=(x, "v.xlsx"))
check("Import Excel", one("SELECT 1 FROM vehicles WHERE vehicle_no='V9'"))
x = io.BytesIO(c.get(f"/payroll/excel?month={month}").data)
check("Upload pay details", b"2 employees updated" in post("/payroll/import", month=month, f=(x, "p.xlsx")).data)

# Vehicles, company, delete
for t, key in (("vehicles", "vehicle_no"), ("company", "company_id")):
    post(f"/form/{t}/new", **{key: "X1"})
    row = one(f"SELECT rowid FROM {t} WHERE {key}='X1'")
    check("Add " + t, row)
    if row:
        post(f"/delete/{t}/{row[0]}")
        check("Delete " + t, not one(f"SELECT 1 FROM {t} WHERE {key}='X1'"))
post(f"/delete/employees/{rid}")
check("Delete employee", not one("SELECT 1 FROM employees WHERE emp_id='T1'"))
# Pop-up notifications (run before logout)
def emp_form(**kw):
    return post("/form/employees/new", **kw)
popup("employee saved", emp_form(emp_id="P1", name="Popup", employee_group="Mega", joining_date="2025-01-01"), "Saved.")
popup("duplicate ID", emp_form(emp_id="P1", name="Copy"), "Duplicate value", True)
popup("missing ID", emp_form(name="No ID"), "is required", True)
popup("bad salary", emp_form(emp_id="P2", basic_salary="abc"), "Not saved", True)
popup("status changed", post("/emp/P1/status", status="On Leave"), "changed to On Leave")
popup("no photo chosen", post("/emp/P1/photo"), "select a profile photo", True)
popup("wrong photo type", post("/emp/P1/photo", photo=(io.BytesIO(b"x"), "a.gif")), "Unsupported", True)
popup("photo saved", post("/emp/P1/photo", photo=(io.BytesIO(png.getvalue()), "a.png")), "photo saved")
popup("photo removed", post("/emp/P1/photo/delete"), "photo removed")
popup("wrong document type", post("/emp/P1/documents/upload", document=(io.BytesIO(b"x"), "a.txt")), "Unsupported", True)
popup("document uploaded", post("/emp/P1/documents/upload", document=(io.BytesIO(b"%PDF"), "a.pdf")), "Document uploaded")
popup("leave added", post("/emp/P1/leave", from_date="2025-02-01", to_date="2025-02-02"), "Leave added")
popup("leave overlap", post("/emp/P1/leave", from_date="2025-02-01", to_date="2025-02-02"), "overlaps", True)
popup("salary saved", post(f"/payroll/edit/P1?month={month}", month=month, working_days="30", actual_days="30"), "Salary details saved")
popup("bad import file", post("/import/Vehicles", f=(io.BytesIO(b"x"), "bad.xlsx")), "could not read", True)
popup("record deleted", post(f"/delete/employees/{one('SELECT rowid FROM employees WHERE emp_id=?', 'P1')[0]}"), "Deleted.")

page = c.get("/emp/T2").get_data(as_text=True)
check("Pop-up code on page", "function hrToast" in page and "Preparing your download" in page)
post("/emp/T2/photo", photo=(io.BytesIO(png.getvalue()), "a.png"))
check("Remove photo asks to confirm", 'data-confirm="Remove this profile photo?"' in c.get("/emp/T2").get_data(as_text=True))
# Employment status colours
for value, css in (("Working", "st-Working"), ("On Leave", "st-OnLeave"), ("Terminated", "st-Terminated")):
    post("/emp/T2/status", status=value)
    check("Status colour: " + value, f"status-select {css}" in c.get("/t/employees").get_data(as_text=True))
c.get("/logout")
check("Logout", "/login" in c.get("/").headers.get("Location", ""))

print("\nALL PASSED" if not fails else f"\n{len(fails)} FAILED: {fails}")
