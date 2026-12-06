# %% [markdown]
# # Week 1: HR Data Collection and Preparation
# **Data:** simulated HR extract (`data/hr_raw.csv`), snapshot date 30 Nov 2026. All records are fictitious.
#
# **Principles:** (1) never edit the raw file; (2) invalid values become missing before any imputation;
# (3) every imputed or corrected record is flagged; (4) outcomes such as performance rating are not invented.

# %% [markdown]
# ## 1. Import
# Everything is read as text so that pandas does not silently guess types or hide bad entries.

# %%
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path.cwd() if (Path.cwd() / "data").exists() else Path.cwd().parent
AS_OF = pd.Timestamp("2026-11-30")
raw = pd.read_csv(ROOT / "data" / "hr_raw.csv", dtype=str, keep_default_na=False)
df = raw.copy()
log = []      # audit trail: (step, column, issue, action, count)
def record(step, column, issue, action, count):
    log.append((step, column, issue, action, int(count)))
print(df.shape)
print(df.head(5).T.to_string())

# %% [markdown]
# ## 2. Trim spaces and unify missing-value markers

# %%
padded = sum((df[c] != df[c].str.strip()).sum() for c in df)
df = df.apply(lambda s: s.str.strip())
record("Standardise", "All text", "Leading/trailing spaces", "Trimmed", padded)

MISSING = ["", "N/A", "NA", "null", "-", "?"]
for c in df.columns:
    n = df[c].isin(MISSING).sum()
    if n and c != "Termination_Date":      # a blank exit date is normal for current staff
        record("Missing", c, "Blank or placeholder text", "Converted to true missing", n)
df = df.replace(MISSING, np.nan)
missing_before = df.isna().sum()
print(missing_before.to_string())

# %% [markdown]
# ## 3. Standardise identifiers, names and categories
# Explicit mapping tables are used. Any label not in a map stops the script instead of passing through.

# %%
def fix(column, new, issue, action):
    changed = (df[column].notna() & (df[column] != new)).sum()
    df[column] = new
    record("Standardise", column, issue, action, changed)

fix("Employee_ID", df["Employee_ID"].str.upper(), "Lower-case ID", "Upper-cased")
fix("Full_Name", df["Full_Name"].str.title(), "Inconsistent casing", "Title case")

MAPS = {
 "Gender": {"male": "Male", "m": "Male", "female": "Female", "f": "Female",
            "non-binary": "Non-binary", "non binary": "Non-binary", "nb": "Non-binary"},
 "Department": {"engineering": "Engineering", "engg": "Engineering", "sales": "Sales",
                "marketing": "Marketing", "mktg": "Marketing", "finance": "Finance", "fin": "Finance",
                "human resources": "Human Resources", "human resource": "Human Resources", "hr": "Human Resources",
                "operations": "Operations", "ops": "Operations",
                "customer support": "Customer Support", "cust support": "Customer Support"},
 "Location": {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
              "delhi": "Delhi", "new delhi": "Delhi", "hyderabad": "Hyderabad", "hyd": "Hyderabad",
              "pune": "Pune", "chennai": "Chennai", "madras": "Chennai"},
 "Education": {"diploma": "Diploma", "bachelor's": "Bachelor's", "bachelors": "Bachelor's", "bachelor": "Bachelor's",
               "ug": "Bachelor's", "master's": "Master's", "masters": "Master's", "pg": "Master's",
               "doctorate": "Doctorate", "phd": "Doctorate"},
 "Employment_Status": {"active": "Active", "terminated": "Terminated", "exited": "Terminated"},
}
for col, mapping in MAPS.items():
    new = df[col].str.lower().map(mapping)
    unknown = df.loc[df[col].notna() & new.isna(), col].unique()
    assert len(unknown) == 0, f"Unmapped values in {col}: {list(unknown)}"
    fix(col, new, "Variant spellings/abbreviations", "Mapped to one canonical label")

# %% [markdown]
# ## 4. Remove duplicates
# This runs after standardisation, so copies that differed only in formatting now match.

# %%
exact_raw = raw.duplicated().sum()
before = len(df)
df = df.drop_duplicates()
record("Duplicates", "All columns", f"Repeated rows ({exact_raw} exact in raw, rest differ in format)",
       "Kept first copy", before - len(df))
assert df["Employee_ID"].is_unique, "Same ID with conflicting data: needs manual review"
df = df.sort_values("Employee_ID").reset_index(drop=True)
print(f"{before} -> {len(df)} rows")

# %% [markdown]
# ## 5. Correct data types
# Dates arrive as `YYYY-MM-DD`, `DD/MM/YYYY` and `DD-Mon-YYYY`; each format is parsed explicitly.

# %%
def parse_dates(s):
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"]:
        out = out.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))
    failed = s.notna() & out.isna()
    assert not failed.any(), f"Unparsed dates: {s[failed].unique()[:5]}"
    return out

for c in ["Date_of_Birth", "Hire_Date", "Termination_Date"]:
    n = (df[c].notna() & ~df[c].fillna("").str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()
    df[c] = parse_dates(df[c])
    record("Data types", c, "Non-ISO date format", "Parsed to datetime", n)

def parse_salary(x):
    """Handles '1,200,000', 'INR 1200000' and '12.00 LPA' (lakh per annum)."""
    if pd.isna(x):
        return np.nan
    t = x.replace(",", "").replace("INR", "").strip()
    return round(float(t[:-3]) * 100000) if t.endswith("LPA") else float(t)

n = df["Annual_Salary_INR"].str.contains(r"INR|LPA|,", na=False).sum()
df["Annual_Salary_INR"] = df["Annual_Salary_INR"].map(parse_salary).astype(float)
record("Data types", "Annual_Salary_INR", "Salary stored as formatted text", "Converted to rupees", n)

words = {"One": "1", "Two": "2", "Three": "3", "Four": "4", "Five": "5"}
n = df["Performance_Rating"].isin(list(words)).sum()
df["Performance_Rating"] = df["Performance_Rating"].replace(words)
record("Data types", "Performance_Rating", "Rating written as a word", "Converted to number", n)

for c in ["Age", "Job_Level", "Performance_Rating", "Engagement_Score", "Training_Hours", "Absence_Days"]:
    df[c] = pd.to_numeric(df[c], errors="raise").astype(float)

# %% [markdown]
# ## 6. Detect and correct invalid values

# %%
def invalidate(column, mask, issue):
    df.loc[mask, column] = np.nan
    record("Validity", column, issue, "Set to missing", mask.sum())

invalidate("Performance_Rating", df["Performance_Rating"].notna() & ~df["Performance_Rating"].between(1, 5), "Outside 1-5 scale")
invalidate("Engagement_Score", df["Engagement_Score"].notna() & ~df["Engagement_Score"].between(0, 100), "Outside 0-100 scale")
invalidate("Absence_Days", df["Absence_Days"].notna() & ~df["Absence_Days"].between(0, 260), "Negative or above working days in a year")
invalidate("Annual_Salary_INR", df["Annual_Salary_INR"] <= 0, "Zero or negative salary")

# Salary outliers are judged against peers (same department and level), since pay differs widely by grade
peer = df.groupby(["Department", "Job_Level"])["Annual_Salary_INR"].transform("median")
peer = peer.fillna(df.groupby("Job_Level")["Annual_Salary_INR"].transform("median"))
ratio = df["Annual_Salary_INR"] / peer
invalidate("Annual_Salary_INR", (ratio > 5) | (ratio < 0.2), "More than 5x or under 0.2x peer median")

# Dates
future = df["Hire_Date"] > AS_OF
df["Flag_Hire_Date_Invalid"] = future
df.loc[future, "Hire_Date"] = pd.NaT
record("Consistency", "Hire_Date", "Hire date after snapshot date", "Set to missing and flagged (not guessed)", future.sum())

early_exit = df["Termination_Date"] < df["Hire_Date"]
df["Flag_Exit_Date_Invalid"] = early_exit
df.loc[early_exit, "Termination_Date"] = pd.NaT
record("Consistency", "Termination_Date", "Exit date before hire date", "Set to missing and flagged", early_exit.sum())

stale = df["Termination_Date"].notna() & (df["Employment_Status"] == "Active")
df["Flag_Status_Corrected"] = stale
df.loc[stale, "Employment_Status"] = "Terminated"
record("Consistency", "Employment_Status", "Marked Active but has an exit date", "Changed to Terminated", stale.sum())

# %% [markdown]
# ## 7. Derive age and tenure
# Age is recalculated from date of birth, which is more reliable than a separately typed number.
# Where date of birth is missing, a plausible recorded age (18-70) is retained.

# %%
age_calc = np.floor((AS_OF - df["Date_of_Birth"]).dt.days / 365.25)
plausible = df["Age"].where(df["Age"].between(18, 70))
wrong = df["Age"].notna() & age_calc.notna() & (df["Age"] != age_calc)
record("Consistency", "Age", "Recorded age disagrees with date of birth", "Replaced with calculated age", wrong.sum())
record("Missing", "Age", "Missing age with known date of birth", "Calculated", (df["Age"].isna() & age_calc.notna()).sum())
df["Age"] = age_calc.fillna(plausible)

end = df["Termination_Date"].fillna(AS_OF)
# A leaver with no valid exit date has unknown tenure
end = end.mask((df["Employment_Status"] == "Terminated") & df["Termination_Date"].isna())
df["Tenure_Years"] = ((end - df["Hire_Date"]).dt.days / 365.25).round(2)

# %% [markdown]
# ## 8. Handle remaining missing values
# | Field | Treatment | Reason |
# |---|---|---|
# | Department | Recovered from job title | Title determines department here |
# | Gender, Location, Education | "Not Specified" | Personal facts should not be guessed |
# | Salary | Median of department + level | Pay depends on both; median resists outliers |
# | Engagement, Training, Absence | Median of department | Limited, flagged imputation |
# | Performance rating | Left missing | Inventing an appraisal would bias analysis |
# | Date of birth, age, dates | Left missing | Cannot be reconstructed reliably |

# %%
title_core = df["Job_Title"].str.replace(r"^(Junior |Senior |Lead |Head - )", "", regex=True)
lookup = df.dropna(subset=["Department"]).assign(t=title_core).groupby("t")["Department"].agg(lambda s: s.mode().iat[0])
gap = df["Department"].isna()
df.loc[gap, "Department"] = title_core[gap].map(lookup)
record("Missing", "Department", "Missing department", "Recovered from job title", gap.sum())

for c in ["Gender", "Location", "Education"]:
    record("Missing", c, "Value not available", "Labelled 'Not Specified'", df[c].isna().sum())
    df[c] = df[c].fillna("Not Specified")

def impute_median(column, groups, label):
    gap = df[column].isna()
    df[f"Flag_{column}_Imputed"] = gap
    fill = df.groupby(groups)[column].transform("median").fillna(df[column].median())
    df.loc[gap, column] = fill[gap].round()
    record("Missing", column, "Missing or invalidated value", f"Imputed with {label} median", gap.sum())

impute_median("Annual_Salary_INR", ["Department", "Job_Level"], "department + level")
for c in ["Engagement_Score", "Training_Hours", "Absence_Days"]:
    impute_median(c, ["Department"], "department")
record("Missing", "Performance_Rating", "Missing or invalid rating", "Left missing by design", df["Performance_Rating"].isna().sum())

for c in ["Age", "Job_Level", "Performance_Rating", "Annual_Salary_INR", "Engagement_Score", "Training_Hours", "Absence_Days"]:
    df[c] = df[c].round().astype("Int64")

# %% [markdown]
# ## 9. Validate the cleaned dataset

# %%
term = df["Employment_Status"] == "Terminated"
checks = {
 "Employee_ID is unique": df["Employee_ID"].is_unique,
 "Employee_ID matches EMP####": df["Employee_ID"].str.match(r"^EMP\d{4}$").all(),
 "No missing department or salary": df[["Department", "Annual_Salary_INR"]].notna().all().all(),
 "Salary is positive": (df["Annual_Salary_INR"] > 0).all(),
 "Age within 18-70 where known": df["Age"].dropna().between(18, 70).all(),
 "Rating within 1-5 where known": df["Performance_Rating"].dropna().between(1, 5).all(),
 "Engagement within 0-100": df["Engagement_Score"].between(0, 100).all(),
 "Absence days within 0-260": df["Absence_Days"].between(0, 260).all(),
 "No hire date after snapshot": not (df["Hire_Date"] > AS_OF).any(),
 "No exit before hire": not (df["Termination_Date"] < df["Hire_Date"]).any(),
 "Active staff have no exit date": df.loc[~term, "Termination_Date"].isna().all(),
 "Aged 18 or over at hire": not ((df["Hire_Date"] - df["Date_of_Birth"]).dt.days / 365.25 < 18).any(),
 "Job title agrees with department": (df["Job_Title"].str.replace(r"^(Junior |Senior |Lead |Head - )", "", regex=True).map(lookup) == df["Department"]).all(),
}
validation = pd.DataFrame({"Check": list(checks), "Result": ["PASS" if v else "FAIL" for v in checks.values()]})
print(validation.to_string(index=False))
assert all(checks.values())

# %% [markdown]
# ## 10. Key statistics

# %%
num = ["Age", "Tenure_Years", "Annual_Salary_INR", "Performance_Rating", "Engagement_Score", "Training_Hours", "Absence_Days"]
stats = df[num].astype(float).describe().T.round(2)
print(stats.to_string())
by_dept = df.groupby("Department").agg(
    Headcount=("Employee_ID", "count"),
    Attrition_Pct=("Employment_Status", lambda s: round((s == "Terminated").mean() * 100, 1)),
    Median_Salary=("Annual_Salary_INR", "median"),
    Avg_Rating=("Performance_Rating", "mean"),
    Avg_Engagement=("Engagement_Score", "mean")).round(2)
print(by_dept.to_string())

# %% [markdown]
# Imputation check: it should not materially shift averages.

# %%
effect = []
for c in ["Annual_Salary_INR", "Engagement_Score", "Training_Hours", "Absence_Days"]:
    obs = df.loc[~df[f"Flag_{c}_Imputed"], c].astype(float)
    effect.append((c, int(df[f"Flag_{c}_Imputed"].sum()), round(obs.mean(), 2), round(df[c].astype(float).mean(), 2)))
effect = pd.DataFrame(effect, columns=["Column", "Imputed", "Mean_observed_only", "Mean_after_imputation"])
print(effect.to_string(index=False))

# %% [markdown]
# ## 11. Export

# %%
cleaning_log = pd.DataFrame(log, columns=["Step", "Column", "Issue", "Action", "Records_Affected"])
cleaning_log = cleaning_log[cleaning_log["Records_Affected"] > 0]
missing = pd.DataFrame({"Column": raw.columns, "Missing_in_raw": missing_before[raw.columns].values,
                        "Missing_after_cleaning": df[raw.columns].isna().sum().values})
out = ROOT / "data"
df.to_csv(out / "hr_clean.csv", index=False, date_format="%Y-%m-%d")
cleaning_log.to_csv(out / "cleaning_log.csv", index=False)
missing.to_csv(out / "missing_summary.csv", index=False)
validation.to_csv(out / "validation_checks.csv", index=False)
stats.to_csv(out / "summary_statistics.csv")
by_dept.to_csv(out / "department_summary.csv")
effect.to_csv(out / "imputation_effect.csv", index=False)
print(f"Clean file: {df.shape[0]} rows x {df.shape[1]} columns")
print(cleaning_log.to_string(index=False))
