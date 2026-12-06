"""Build the PDF methodology report. Tables and counts are read from the cleaning outputs."""
from pathlib import Path
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak

ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data"
rd = lambda f: pd.read_csv(D / f)
raw, clean, log = rd("hr_raw.csv"), rd("hr_clean.csv"), rd("cleaning_log.csv")
miss, val, stats = rd("missing_summary.csv"), rd("validation_checks.csv"), rd("summary_statistics.csv")
dept, eff, acc = rd("department_summary.csv"), rd("imputation_effect.csv"), rd("accuracy_check.csv")
n = lambda col, issue: int(log[(log.Column == col) & log.Issue.str.startswith(issue)].Records_Affected.sum())

S = getSampleStyleSheet()
for k in ["Normal", "Bullet"]: S[k].fontSize, S[k].leading = 9.5, 13
S["Heading2"].textColor = colors.HexColor("#1F4E78")
cell = S["Normal"].clone("cell", fontSize=8, leading=10)
head = cell.clone("head", textColor=colors.white, fontName="Helvetica-Bold")
story = []
H = lambda t: story.append(Paragraph(t, S["Heading2"]))
P = lambda t: story.extend([Paragraph(t, S["Normal"]), Spacer(1, 5)])
B = lambda items: story.extend([Paragraph(t, S["Bullet"], bulletText="•") for t in items] + [Spacer(1, 5)])
def T(header, rows, widths):
    data = [[Paragraph(str(h), head) for h in header]] + [[Paragraph(str(v), cell) for v in r] for r in rows]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#BBBBBB")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F9")])]))
    story.extend([t, Spacer(1, 8)])

story.append(Paragraph("Week 1: HR Data Collection and Preparation", S["Title"]))
P("Methodology report")
H("1. Objective and data source")
P(f"The goal was to produce a structured, validated HR dataset ready for analysis. A <b>simulated</b> dataset was used, "
  f"which avoids exposing real personal data and allows quality problems to be introduced in a controlled way. "
  f"A seeded Python script generated 1,000 fictitious employees, then added errors typical of HR exports. The raw file has "
  f"{len(raw):,} rows and {raw.shape[1]} columns covering demographics, job, pay, employment dates, performance, engagement, "
  f"training and absence. The snapshot date is 30 November 2026.")
H("2. Tools and workflow")
P("Python with pandas and NumPy for cleaning; openpyxl for the Excel workbook; ReportLab for this report. The order matters:")
B(["Import every column as text, and keep the raw file unchanged.",
   "Trim spaces and convert placeholders (blank, N/A, NA, null, -, ?) to true missing values.",
   "Standardise IDs, names and category labels using explicit mapping tables; unknown labels stop the script.",
   "Remove duplicates, after standardisation so that differently formatted copies match.",
   "Convert data types, invalidate impossible values, and reconcile related fields.",
   "Derive age and tenure, treat missing values, validate, summarise and export."])
H("3. How problems were identified and handled")
exact, dup = int(raw.duplicated().sum()), n("All columns", "Repeated")
T(["Problem and detection method", "Treatment", "Records"], [
 ["Variant labels, e.g. Engg or Bangalore (listing unique values)", "Mapped to one label per category", sum(n(c, "Variant") for c in ["Gender","Department","Location","Education","Employment_Status"])],
 [f"Duplicate rows ({exact} exact in raw; the rest visible only after standardisation)", "First copy kept; IDs then confirmed unique", dup],
 ["Three date formats (pattern matching)", "Parsed format by format; slash dates are day-first", sum(n(c, "Non-ISO") for c in ["Date_of_Birth","Hire_Date","Termination_Date"])],
 ["Salary as text: commas, INR prefix, lakh per annum", "Converted to annual rupees", n("Annual_Salary_INR", "Salary stored")],
 ["Ratings written as words", "Converted to numbers", n("Performance_Rating", "Rating written")],
 ["Rating, engagement or absence outside valid range", "Set to missing", n("Performance_Rating","Outside") + n("Engagement_Score","Outside") + n("Absence_Days","Negative")],
 ["Salary not positive, or over 5x / under 0.2x the department and level median", "Set to missing, then imputed", n("Annual_Salary_INR","Zero") + n("Annual_Salary_INR","More")],
 ["Hire date after snapshot", "Blanked and flagged", n("Hire_Date", "Hire date after")],
 ["Exit date before hire date", "Blanked and flagged", n("Termination_Date", "Exit date before")],
 ["Marked Active but has an exit date", "Changed to Terminated and flagged", n("Employment_Status", "Marked Active")],
 ["Age disagrees with date of birth", "Recalculated from date of birth", n("Age", "Recorded age")]], [8.2, 6.8, 2])
P("Counts for steps performed before de-duplication (labels and spacing) include the duplicate rows; later counts do not.")
H("4. Missing-value strategy")
T(["Field", "Treatment and reason"], [
 ["Department", f"Recovered from job title ({n('Department','Missing department')} records), a one-to-one relationship in this data"],
 ["Gender, Location, Education", "Labelled Not Specified; personal facts are not guessed"],
 ["Annual salary", "Median of department and job level, because pay depends on both"],
 ["Engagement, training hours, absence", "Median of department"],
 ["Age", "Calculated from date of birth; otherwise a plausible recorded age is kept"],
 ["Performance rating", "Left missing; an invented appraisal could bias later analysis"],
 ["Date of birth, hire and exit dates", "Left missing; tenure is blank where a required date is unknown"]], [5, 12])
P("Missing values by column (columns with none in both versions are omitted). Raw counts include duplicate rows and exclude values that were present but invalid. A blank exit date is expected for current employees.")
m = miss[(miss.Missing_in_raw > 0) | (miss.Missing_after_cleaning > 0)]
T(["Column", "Missing in raw", "Missing after cleaning"], m.values.tolist(), [7, 4, 5])
H("5. Validation")
P("All rules were tested in Python and the script halts on any failure. The main rules are repeated as live formulas in the Excel Validation sheet.")
T(["Check", "Result"], val.values.tolist(), [10, 3])
story.append(PageBreak())
H("6. Key statistics of the clean dataset")
P(f"The clean file holds {len(clean):,} unique employees. {(clean.Employment_Status == 'Terminated').mean():.1%} are recorded as terminated (all-time share in this snapshot, not an annual attrition rate).")
fmt = lambda v: f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}"
T(["Measure", "Count", "Mean", "Median", "Min", "Max"], [[r.iloc[0], int(r['count']), fmt(r['mean']), fmt(r['50%']), fmt(r['min']), fmt(r['max'])] for _, r in stats.iterrows()], [4.6, 1.8, 2.7, 2.7, 2.5, 2.7])
T(["Department", "Headcount", "Terminated %", "Median salary (INR)", "Avg rating", "Avg engagement"],
  [[r.Department, r.Headcount, r.Attrition_Pct, f"{r.Median_Salary:,.0f}", r.Avg_Rating, r.Avg_Engagement] for r in dept.itertuples()], [4, 2.2, 2.4, 3.4, 2.2, 2.8])
H("7. Effect of imputation and accuracy check")
T(["Column", "Values imputed", "Mean, observed only", "Mean after imputation"], [[r.Column, r.Imputed, f"{r.Mean_observed_only:,.2f}", f"{r.Mean_after_imputation:,.2f}"] for r in eff.itertuples()], [5, 3, 4.5, 4.5])
P(f"Means change very little. Because the data is simulated, retained observed values could also be compared with the error-free original: "
  f"{int(acc.Mismatches.sum())} mismatches in {int(acc.Observed_values_compared.sum()):,} comparisons. Imputed, blank and Not Specified values were excluded. "
  "This confirms the rules reverse the introduced errors; it does not show they would catch every problem in real data.")
H("8. Limitations")
B(["Simulated relationships are simpler than real ones; findings should not be generalised to any organisation.",
   "Median imputation narrows variation. Use the Flag columns to exclude imputed values where this matters.",
   "A wrong but plausible value, such as a mistyped salary within the normal range, cannot be detected by these rules.",
   "With real data, flagged records should be confirmed with the HR system owner, and personal data minimised and access-controlled."])
H("9. Reproducing the work")
P("Run <font face='Courier'>sh run_all.sh</font> from the project folder. Scripts 01 to 06 generate the raw data, clean it, check accuracy, build the notebook and workbook, and create this report. The random seed is 42.")

def footer(c, d):
    c.setFont("Helvetica", 8); c.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {d.page}")
SimpleDocTemplate(str(ROOT / "HR_Data_Week1_Report.pdf"), pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                  topMargin=1.7*cm, bottomMargin=1.8*cm, title="Week 1 HR Data Preparation").build(story, onFirstPage=footer, onLaterPages=footer)
print("Report written")
