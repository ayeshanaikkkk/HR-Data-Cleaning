#!/bin/sh
# Rebuilds the data, notebook and workbook from scratch. Run from this folder.
set -e
python3 scripts/01_generate_raw_data.py
python3 scripts/02_clean_hr_data.py
python3 scripts/03_accuracy_check.py
python3 scripts/04_build_notebook.py
python3 scripts/05_build_excel.py
python3 scripts/06_build_report.py
python3 scripts/07_build_word_report.py
