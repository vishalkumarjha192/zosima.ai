import subprocess, re, json, sys, statistics
S = "/var/run/mysqld/mysqld.sock"
DB = sys.argv[2] if len(sys.argv) > 2 else "smartpay_bench"
stage = sys.argv[1]
Q = {
 "R1 monthly attendance (1 month)": "SELECT employee_id, SUM(status='Present') p, SUM(status='Absent') a, SUM(is_late) l FROM Attendance WHERE attendance_date BETWEEN '2026-09-01' AND '2026-09-30' GROUP BY employee_id",
 "R3 late marks (3 months)": "SELECT e.employee_id, COUNT(*) c FROM Attendance a JOIN Employee e ON e.employee_id=a.employee_id WHERE a.is_late=1 AND a.attendance_date BETWEEN '2026-08-01' AND '2026-10-31' GROUP BY e.employee_id HAVING COUNT(*)>=2",
 "R8 absences (3 months)": "SELECT a.employee_id, YEAR(a.attendance_date) y, MONTH(a.attendance_date) m, SUM(a.status='Absent')+0.5*SUM(a.status='Half Day') ab FROM Attendance a WHERE a.attendance_date BETWEEN '2026-08-01' AND '2026-10-31' AND a.status IN ('Absent','Half Day') GROUP BY a.employee_id, y, m HAVING ab>=3",
 "R4 dept expenditure (1 month)": "SELECT d.department_name, COUNT(*), SUM(p.net_salary) FROM Payroll p JOIN Employee e ON e.employee_id=p.employee_id JOIN Department d ON d.department_id=e.department_id WHERE p.pay_year=2026 AND p.pay_month=9 GROUP BY d.department_name",
 "R5 payroll summary (1 year)": "SELECT p.pay_month, COUNT(*), SUM(p.net_salary) FROM Payroll p WHERE p.pay_year=2026 GROUP BY p.pay_month",
 "R6 pending leave list": "SELECT l.leave_id, e.employee_code, l.leave_type, l.start_date, l.end_date FROM Leave_Request l JOIN Employee e ON e.employee_id=l.employee_id WHERE l.status='Pending' ORDER BY l.start_date",
 "P1 payroll register (1 month)": "SELECT payroll_id, employee_id, net_salary, payment_status FROM Payroll WHERE pay_year=2026 AND pay_month=9",
 "C1 one employee attendance (control)": "SELECT attendance_date, status, check_in_time FROM Attendance WHERE employee_id=123 AND attendance_date BETWEEN '2026-09-01' AND '2026-09-30'",
 "C2 payslip lookup (control)": "SELECT * FROM Payroll WHERE employee_id=123 AND pay_year=2026 AND pay_month=9",
}
def run(sql, extra=("-B","-N","--raw")):
    r = subprocess.run(["mysql","--socket="+S,"-uroot",DB,*extra,"-e",sql],capture_output=True,text=True)
    if r.returncode: raise SystemExit(r.stderr)
    return r.stdout
res = {}
for name, sql in Q.items():
    plan = run("EXPLAIN "+sql, ("-B",)).strip().splitlines()
    hdr = plan[0].split("\t"); rows=[dict(zip(hdr,l.split("\t"))) for l in plan[1:]]
    run("EXPLAIN ANALYZE "+sql)
    times=[]; tree=""
    for _ in range(5):
        tree = run("EXPLAIN ANALYZE "+sql)
        m = re.search(r"actual time=([\d.e-]+)\.\.([\d.e-]+)", tree); times.append(float(m.group(2))) if m else sys.exit(name + " :: " + tree[:300])
    access=[l.strip() for l in tree.splitlines() if re.search(r"(Table scan|Index range scan|Index lookup|Covering index|Index scan|Single-row index lookup)", l) and ("Attendance" in l or "Payroll" in l or "Leave_Request" in l)]
    res[name] = {"explain":[{k:r[k] for k in ("table","type","key","rows","Extra")} for r in rows],
                 "median_ms": round(statistics.median(times),2), "access": access[0][:170] if access else ""}
json.dump(res, open(f"/tmp/bench_{stage}.json","w"), indent=1)
for n,v in res.items(): print(f"{n:40s} {v['median_ms']:8.2f} ms | {v['access']}")
