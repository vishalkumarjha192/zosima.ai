# SmartPay: Payroll & Attendance Management System: complete project package

Student: Vishal Kumar Jha, Roll No. 2501730124. DBMS Capstone Project (MySQL 8.0, Python Flask, HTML5, CSS3, Bootstrap 5, JavaScript).

**To run the website:** see `START_HERE_WINDOWS.md` (Windows) or section 5 of `5_phase5_application_smartpay/README.md` (Linux, macOS, Windows).

| Folder | Phase | Contents |
|---|---|---|
| `1_phase1_data_modeling` | 1 | `schema.sql` (final schema), `ER_diagram.mmd` (Mermaid source), `Phase1_ER_normalization_schema.md` (ER, relationships, normalization, functional dependencies, relational schema) |
| `2_phase2_procedural` | 2 | `functions.sql`, `procedures.sql`, `triggers.sql`, `sample_data.sql`, `demo_phase2.sql` and its real output `demo_phase2_output.txt` |
| `3_phase3_reports_optimization` | 3 | `reports.sql` (8 reports) and `reports_output.txt`, `indexes.sql`, benchmark scripts and results (before and after indexes) |
| `4_phase4_security_testing` | 4 | `security.sql`, `transactions.sql` and `transactions_output.txt`, `test_cases.md` (60 tests with results), the test runner and raw results |
| `5_phase5_application_smartpay` | 5 | The complete Flask application, `database/` (all SQL in install order), 55 automated tests, README, Windows helper scripts |
| `6_final_report` | Report | `SmartPay_Final_Report.docx` (Word), `SmartPay_Final_Report.md` (same text), `Viva_Questions_30.md` |

## Facts to know

* **One database:** all phases use the database `smartpay`. The schema of Phase 1 was never changed.
* **Install order** (done for you by `database/install_all.sql`): schema, functions, procedures, triggers, sample data, indexes, security.
* **Results (real runs):** 60 database-level tests passed (Phase 4), 55 application tests passed (Phase 5).
* **The phase folders contain copies** of the same SQL files that are inside `5_phase5_application_smartpay/database/`. Use the copy in the application folder to install.
* **`4_phase4_security_testing/run_tests.py`** is the runner I used in my Linux environment (it uses a MySQL socket and the `mysql` command line). It is kept as evidence. On Windows, use the portable pytest suite in the application folder (`run_tests.bat`); `test_cases.md` holds the Phase 4 results.
* **The Pdf report:** open it, right-click the table of contents and choose "Update field" to fill the page numbers. The ER diagrams are Mermaid code blocks; render them at https://mermaid.live and paste the picture if you need one.

