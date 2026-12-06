# Week 1: HR Data Collection and Preparation

All data is **simulated**; no real employees are represented.

| File | Purpose |
|---|---|
| HR_Data_Week1_Report.docx / .pdf | Methodology report |
| HR_Data_Cleaning.ipynb | Commented cleaning notebook with saved outputs |
| HR_Data_Week1.xlsx | Clean and raw data, formulas, logs, summary, validation, data dictionary |
| data/hr_raw.csv | Messy input |
| data/hr_clean.csv | **Cleaned dataset** |
| data/hr_ground_truth.csv | Error-free simulator output, used only for the accuracy check |
| data/ (other CSVs) | Logs and summaries |
| scripts/ | 01 generate, 02 clean, 03 accuracy check, 04 notebook, 05 Excel, 06 PDF report, 07 Word report |

## Reproduce
    sh run_all.sh

Requires Python 3 with pandas, numpy, openpyxl, reportlab and python-docx.
Developed with Python 3.13, pandas 3.0.5, numpy 2.5.3, openpyxl 3.1.5, reportlab 5.0.1.
Open the workbook in Excel to see formula results (a rebuild leaves them for Excel to calculate).
