"""Simulate a realistic, deliberately messy HR dataset (all records are fictitious).

Run from the project folder:  python scripts/01_generate_raw_data.py
A fixed random seed makes the output identical on every run (same library versions).
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED, N = 42, 1000
rng = np.random.default_rng(SEED)
ROOT = Path(__file__).resolve().parents[1]
AS_OF = pd.Timestamp("2026-11-30")          # snapshot date of the simulated extract

male = "Aarav Vivaan Aditya Arjun Rohan Karan Rahul Nikhil Siddharth Manish Imran Joseph".split()
female = "Ananya Diya Isha Kavya Meera Neha Pooja Priya Riya Sneha Fatima Maria".split()
last = ("Sharma Verma Gupta Iyer Nair Reddy Patel Shah Mehta Singh Kaur Das Bose "
        "Khan Fernandes Joshi Kulkarni Rao Menon Chatterjee").split()
depts = {"Engineering": ["Software Engineer", 1.20], "Sales": ["Sales Executive", 1.00],
         "Marketing": ["Marketing Specialist", 0.95], "Finance": ["Financial Analyst", 1.05],
         "Human Resources": ["HR Specialist", 0.90], "Operations": ["Operations Analyst", 0.85],
         "Customer Support": ["Support Associate", 0.70]}
prefix = {1: "Junior ", 2: "", 3: "Senior ", 4: "Lead ", 5: "Head - "}
base = {1: 450000, 2: 750000, 3: 1200000, 4: 1900000, 5: 3200000}

rows = []
for i in range(N):
    dept = rng.choice(list(depts), p=[.30, .18, .09, .09, .07, .14, .13])
    level = int(rng.choice([1, 2, 3, 4, 5], p=[.25, .35, .24, .12, .04]))
    age = int(np.clip(rng.normal(25 + 4 * level, 5), 22, 59))
    dob = AS_OF - pd.Timedelta(days=int(age * 365.25 + rng.integers(0, 360)))
    max_tenure = min((age - 21) * 365, 15 * 365)
    hire = AS_OF - pd.Timedelta(days=int(rng.integers(60, max(max_tenure, 61))))
    left = rng.random() < 0.16
    term = hire + pd.Timedelta(days=int(rng.integers(30, (AS_OF - hire).days))) if left else pd.NaT
    rating = int(rng.choice([1, 2, 3, 4, 5], p=[.04, .12, .46, .28, .10]))
    gender = rng.choice(["Male", "Female", "Non-binary"], p=[.55, .43, .02])
    names = {"Male": male, "Female": female}.get(gender, male + female)
    rows.append({
        "Employee_ID": f"EMP{1001 + i}",
        "Full_Name": f"{rng.choice(names)} {rng.choice(last)}",
        "Gender": gender,
        "Date_of_Birth": dob, "Age": age,
        "Department": dept, "Job_Title": prefix[level] + depts[dept][0], "Job_Level": level,
        "Location": rng.choice(["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"]),
        "Education": rng.choice(["Diploma", "Bachelor's", "Master's", "Doctorate"], p=[.10, .60, .27, .03]),
        "Hire_Date": hire, "Termination_Date": term,
        "Employment_Status": "Terminated" if left else "Active",
        "Annual_Salary_INR": int(round(base[level] * depts[dept][1] * rng.lognormal(0, .12), -3)),
        "Performance_Rating": rating,
        "Engagement_Score": int(np.clip(round(rng.normal(55 + 5 * rating, 10)), 0, 100)),
        "Training_Hours": int(np.clip(round(rng.normal(32, 12)), 0, 80)),
        "Absence_Days": int(np.clip(rng.poisson(8 - rating), 0, 30)),
    })
truth = pd.DataFrame(rows)
raw = truth.astype(object).copy()

def pick(frac, pool=None):
    """Random row positions covering `frac` of the table."""
    pool = np.arange(N) if pool is None else np.asarray(pool)
    return rng.choice(pool, size=max(1, int(round(frac * N))), replace=False)

# 1. Mixed date formats (slash dates are always day-first)
for col in ["Date_of_Birth", "Hire_Date", "Termination_Date"]:
    fmts = rng.choice(["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"], size=N, p=[.6, .25, .15])
    raw[col] = [d.strftime(f) if pd.notna(d) else "" for d, f in zip(truth[col], fmts)]

# 2. Inconsistent category labels, casing and stray spaces
variants = {
    "Gender": {"Male": ["M", "male", "MALE "], "Female": ["F", "female", " Female"],
               "Non-binary": ["non binary", "NB"]},
    "Department": {"Engineering": ["engineering", "Engg", " ENGINEERING"], "Sales": ["sales ", "SALES"],
                   "Marketing": ["Mktg", "marketing"], "Finance": ["Fin", "FINANCE "],
                   "Human Resources": ["HR", "Human Resource"], "Operations": ["Ops", "operations"],
                   "Customer Support": ["Cust Support", "customer support"]},
    "Location": {"Bengaluru": ["Bangalore", "bengaluru "], "Mumbai": ["Bombay", "MUMBAI"],
                 "Delhi": ["New Delhi", "delhi"], "Hyderabad": ["Hyd", "hyderabad"],
                 "Pune": ["PUNE", " Pune"], "Chennai": ["Madras", "chennai"]},
    "Education": {"Diploma": ["diploma"], "Bachelor's": ["Bachelors", "Bachelor", "UG"],
                  "Master's": ["Masters", "master's", "PG"], "Doctorate": ["PhD"]},
    "Employment_Status": {"Active": ["active", "ACTIVE "], "Terminated": ["terminated", "Exited"]},
}
for col, mapping in variants.items():
    for i in pick(.18):
        raw.at[i, col] = str(rng.choice(mapping[truth.at[i, col]]))
for i in pick(.08):
    raw.at[i, "Full_Name"] = "  " + raw.at[i, "Full_Name"].upper() + " "

# 3. Salary stored as text in several styles
for i in pick(.20):
    s = truth.at[i, "Annual_Salary_INR"]
    raw.at[i, "Annual_Salary_INR"] = str(rng.choice([f"{s:,}", f"INR {s}", f"{s / 1e5:.2f} LPA"]))

# 4. Impossible or implausible values
bad = rng.permutation(N)
for i in bad[0:6]:   raw.at[i, "Annual_Salary_INR"] = truth.at[i, "Annual_Salary_INR"] * 100
for i in bad[6:10]:  raw.at[i, "Annual_Salary_INR"] = -truth.at[i, "Annual_Salary_INR"]
for i in bad[10:22]: raw.at[i, "Performance_Rating"] = int(rng.choice([0, 7, 9]))
for i in bad[22:40]: raw.at[i, "Performance_Rating"] = ["One", "Two", "Three", "Four", "Five"][truth.at[i, "Performance_Rating"] - 1]
for i in bad[40:55]: raw.at[i, "Age"] = int(rng.choice([-1, 0, 5, 150, 199]))
for i in bad[55:65]: raw.at[i, "Engagement_Score"] = int(rng.choice([-10, 120, 999]))
for i in bad[65:73]: raw.at[i, "Absence_Days"] = int(rng.choice([-3, 400]))
for i in bad[73:78]: raw.at[i, "Hire_Date"] = "2031-05-14"          # future hire date
leavers = [i for i in bad[78:] if truth.at[i, "Employment_Status"] == "Terminated"]
for i in leavers[0:5]:   # exit recorded before joining
    raw.at[i, "Termination_Date"] = (truth.at[i, "Hire_Date"] - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
for i in leavers[5:15]:  # status never updated after exit
    raw.at[i, "Employment_Status"] = "Active"

# 5. Missing values, written in the inconsistent ways real exports use
tokens = ["", "N/A", "NA", "null", "-", "?"]
for col, frac in {"Gender": .03, "Date_of_Birth": .015, "Age": .04, "Education": .04, "Location": .02,
                  "Department": .015, "Annual_Salary_INR": .04, "Performance_Rating": .05,
                  "Engagement_Score": .06, "Training_Hours": .05, "Absence_Days": .03}.items():
    for i in pick(frac):
        raw.at[i, col] = str(rng.choice(tokens))

# 6. Duplicates: 25 exact copies, plus 15 re-keyed copies that differ only in formatting
exact = raw.iloc[pick(.025)].copy()
near = raw.iloc[pick(.015, np.setdiff1d(np.arange(N), exact.index))].copy()
near["Employee_ID"] = " " + near["Employee_ID"].str.lower()
near["Full_Name"] = near["Full_Name"].str.upper()
raw = pd.concat([raw, exact, near]).sample(frac=1, random_state=SEED).reset_index(drop=True)

raw.to_csv(ROOT / "data" / "hr_raw.csv", index=False)
truth.to_csv(ROOT / "data" / "hr_ground_truth.csv", index=False, date_format="%Y-%m-%d")
print(f"Raw file: {raw.shape[0]} rows x {raw.shape[1]} columns ({N} real employees)")
