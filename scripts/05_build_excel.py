"""Build the Excel deliverable, including live formulas for cleaning, summary and validation."""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L

ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data"
clean = pd.read_csv(D / "hr_clean.csv", parse_dates=["Date_of_Birth", "Hire_Date", "Termination_Date"])
raw = pd.read_csv(D / "hr_raw.csv", dtype=str, keep_default_na=False)
wb = Workbook(); wb.remove(wb.active)
HF, HFill = Font(name="Arial", bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")

def sheet(name, header, rows, widths=None):
    ws = wb.create_sheet(name); ws.append(list(header))
    for r in rows: ws.append(list(r))
    for row in ws.iter_rows():
        for x in row: x.font = Font(name="Arial", size=10)
    for x in ws[1]:
        x.font, x.fill = HF, HFill
        x.alignment = Alignment(wrap_text=True, vertical="center")
    for i, h in enumerate(header, 1):
        ws.column_dimensions[L(i)].width = widths[i-1] if widths else max(14, min(len(str(h)) + 3, 30))
    ws.freeze_panes = "A2"
    return ws

def frame(name, df, widths=None):
    return sheet(name, df.columns, df.astype(object).where(df.notna(), None).itertuples(index=False), widths)

sheet("README", ["Sheet", "Contents"], [
 ("Clean_Data", "Final cleaned dataset, one row per employee (simulated data, snapshot 30 Nov 2026)"),
 ("Raw_Data", "Original messy extract, stored as text and unchanged"),
 ("Formula_Cleaning", "Excel formulas that demonstrate text and salary parsing on every raw row (before de-duplication; validity rules and imputation are applied only in Python)"),
 ("Mappings", "Lookup tables used by Formula_Cleaning"),
 ("Cleaning_Log", "Every cleaning action and the number of records affected (from Python)"),
 ("Missing_Values", "Missing counts before and after cleaning"),
 ("Summary", "Department summary calculated with formulas on Clean_Data"),
 ("Validation", "Formula-based rule checks on Clean_Data"),
 ("Data_Dictionary", "Meaning and rules for each column")], [22, 100])

ws = frame("Clean_Data", clean)
col = {c: L(i) for i, c in enumerate(clean.columns, 1)}
last = len(clean) + 1
for c in ["Date_of_Birth", "Hire_Date", "Termination_Date"]:
    for x in ws[col[c]][1:]: x.number_format = "yyyy-mm-dd"
for x in ws[col["Annual_Salary_INR"]][1:]: x.number_format = "#,##0"
ws.auto_filter.ref = ws.dimensions
frame("Raw_Data", raw)

# Mapping table, mirrors the Python dictionaries
src = (ROOT / "scripts" / "02_clean_hr_data.py").read_text()
ns = {}; exec(src[src.index("MAPS = {"):src.index("for col, mapping in MAPS.items()")], ns)
pairs = [(f, k, v) for f in ["Gender", "Department", "Location"] for k, v in ns["MAPS"][f].items()]
sheet("Mappings", ["Field", "Variant", "Standard_Value"], pairs, [16, 22, 22])
rng = {}
for f in ["Gender", "Department", "Location"]:
    idx = [i + 2 for i, p in enumerate(pairs) if p[0] == f]
    rng[f] = (f"Mappings!$B${idx[0]}:$B${idx[-1]}", f"Mappings!$C${idx[0]}:$C${idx[-1]}")

rc = {c: L(i) for i, c in enumerate(raw.columns, 1)}
MISS = '{t}="",{t}="N/A",{t}="NA",{t}="null",{t}="-",{t}="?"'
rows = []
for r in range(2, len(raw) + 2):
    ref = lambda c: f"Raw_Data!{rc[c]}{r}"
    line = [f"=UPPER(TRIM({ref('Employee_ID')}))", f"=PROPER(TRIM({ref('Full_Name')}))"]
    for f in ["Gender", "Department", "Location"]:
        t = f"TRIM({ref(f)})"; k, v = rng[f]
        line.append(f'=IF(OR({MISS.format(t=t)}),"",IFERROR(INDEX({v},MATCH({t},{k},0)),"CHECK"))')
    t = f"TRIM({ref('Annual_Salary_INR')})"
    line.append(f'=IF(OR({MISS.format(t=t)}),"",IF(RIGHT({t},3)="LPA",ROUND(VALUE(LEFT({t},LEN({t})-3))*100000,0),'
                f'VALUE(TRIM(SUBSTITUTE(SUBSTITUTE({t},"INR",""),",","")))))')
    line.append(f'=IF(COUNTIF($A$2:$A${len(raw)+1},A{r})>1,"Duplicate ID","Unique")')
    rows.append(line)
ws = sheet("Formula_Cleaning", ["Employee_ID", "Full_Name", "Gender", "Department", "Location", "Salary_INR", "Duplicate_Check"], rows, [16, 24, 14, 20, 14, 16, 18])
for x in ws["F"][1:]: x.number_format = "#,##0"

frame("Cleaning_Log", pd.read_csv(D / "cleaning_log.csv"), [14, 22, 52, 42, 18])
frame("Missing_Values", pd.read_csv(D / "missing_summary.csv"), [24, 18, 24])

R = lambda c: f"Clean_Data!${col[c]}$2:${col[c]}${last}"
rows = []
for i, d in enumerate(sorted(clean.Department.unique()), 2):
    rows.append([d, f"=COUNTIF({R('Department')},A{i})",
                 f'=IFERROR(COUNTIFS({R("Department")},A{i},{R("Employment_Status")},"Terminated")/B{i},0)',
                 f"=AVERAGEIF({R('Department')},A{i},{R('Annual_Salary_INR')})",
                 f"=AVERAGEIF({R('Department')},A{i},{R('Performance_Rating')})",
                 f"=AVERAGEIF({R('Department')},A{i},{R('Engagement_Score')})"])
n = len(rows) + 1
rows.append(["All employees", f"=SUM(B2:B{n})", f'=COUNTIF({R("Employment_Status")},"Terminated")/B{n+1}',
             f"=AVERAGE({R('Annual_Salary_INR')})", f"=AVERAGE({R('Performance_Rating')})", f"=AVERAGE({R('Engagement_Score')})"])
ws = sheet("Summary", ["Department", "Headcount", "Share_Terminated", "Average_Salary_INR", "Average_Rating", "Average_Engagement"], rows, [22, 14, 20, 22, 18, 22])
for r in range(2, n + 2):
    for c, f in zip("CDEF", ["0.0%", "#,##0", "0.00", "0.0"]): ws[f"{c}{r}"].number_format = f
for x in ws[n + 1]: x.font = Font(name="Arial", size=10, bold=True)

between = lambda c, lo, hi: f'=COUNTIF({R(c)},"<{lo}")+COUNTIF({R(c)},">{hi}")'
checks = [("Duplicate Employee IDs", f"=ROWS({R('Employee_ID')})-SUMPRODUCT(1/COUNTIF({R('Employee_ID')},{R('Employee_ID')}))"),
 ("Missing department", f"=COUNTBLANK({R('Department')})"),
 ("Missing salary", f"=COUNTBLANK({R('Annual_Salary_INR')})"),
 ("Salary zero or negative", f'=COUNTIF({R("Annual_Salary_INR")},"<=0")'),
 ("Age outside 18-70", between("Age", 18, 70)),
 ("Rating outside 1-5", between("Performance_Rating", 1, 5)),
 ("Engagement outside 0-100", between("Engagement_Score", 0, 100)),
 ("Absence days outside 0-260", between("Absence_Days", 0, 260)),
 ("Exit date before hire date", f'=SUMPRODUCT(({R("Termination_Date")}<>"")*({R("Hire_Date")}<>"")*({R("Termination_Date")}<{R("Hire_Date")}))'),
 ("Active employee with exit date", f'=SUMPRODUCT(({R("Employment_Status")}="Active")*({R("Termination_Date")}<>""))'),
 ("Hire date after snapshot", f'=COUNTIF({R("Hire_Date")},">"&DATE(2026,11,30))')]
sheet("Validation", ["Rule (count of violations)", "Violations", "Result"],
      [(a, f"=ROUND({f[1:]},0)", f'=IF(B{i}=0,"PASS","FAIL")') for i, (a, f) in enumerate(checks, 2)], [36, 14, 12])

desc = {"Employee_ID": "Unique key, EMP####", "Full_Name": "Fictitious name", "Gender": "Male / Female / Non-binary / Not Specified",
 "Date_of_Birth": "Blank if unknown", "Age": "Years at snapshot; from date of birth, else plausible recorded value",
 "Department": "One of seven departments", "Job_Title": "Role title", "Job_Level": "1 (junior) to 5 (head)",
 "Location": "City or Not Specified", "Education": "Highest qualification or Not Specified",
 "Hire_Date": "Blank if original was invalid", "Termination_Date": "Blank for active staff or invalid original",
 "Employment_Status": "Active / Terminated", "Annual_Salary_INR": "Annual pay in rupees",
 "Performance_Rating": "1-5; blank if missing or invalid", "Engagement_Score": "0-100", "Training_Hours": "Hours (period not defined in simulation)",
 "Absence_Days": "Days absent (period not defined in simulation)", "Tenure_Years": "Hire to exit or snapshot; blank if a needed date is unknown"}
sheet("Data_Dictionary", ["Column", "Description"], [(c, desc.get(c, "TRUE if the value was flagged, corrected or imputed as named")) for c in clean.columns], [36, 80])
wb.save(ROOT / "HR_Data_Week1.xlsx")
print("Workbook written")
