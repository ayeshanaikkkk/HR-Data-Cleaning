"""Score the cleaned data against the simulator's ground truth.
Only possible because the data is simulated; the cleaning script never reads the truth file."""
from pathlib import Path
import pandas as pd

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_csv(D / "hr_clean.csv").set_index("Employee_ID")
t = pd.read_csv(D / "hr_ground_truth.csv").set_index("Employee_ID")
assert set(c.index) == set(t.index), "Employee lists differ"
t = t.loc[c.index]
out = []
for col in t.columns:
    known = c[col].notna() & (c[col].astype(str) != "Not Specified")
    flag = f"Flag_{col}_Imputed"
    if flag in c:
        known &= ~c[flag]
    # Termination date is legitimately blank for current staff
    same = (c[col] == t[col]) | (c[col].isna() & t[col].isna())
    out.append((col, int(known.sum()), int((~same & known).sum())))
res = pd.DataFrame(out, columns=["Column", "Observed_values_compared", "Mismatches"])
res.to_csv(D / "accuracy_check.csv", index=False)
print(res.to_string(index=False))
