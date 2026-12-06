"""Turn 02_clean_hr_data.py into a notebook, running each cell and saving its printed output."""
import contextlib, io, json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
src = (ROOT / "scripts" / "02_clean_hr_data.py").read_text()
cells, ns, n = [], {}, 0
for block in src.split("# %%")[1:]:
    head, _, body = block.partition("\n")
    body = body.strip("\n")
    if "[markdown]" in head:
        text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines())
        cells.append({"cell_type": "markdown", "metadata": {}, "source": text.splitlines(True)})
    else:
        n += 1
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(body, ns)
        o = buf.getvalue()
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": n, "source": body.splitlines(True),
                      "outputs": [{"output_type": "stream", "name": "stdout", "text": o.splitlines(True)}] if o else []})
nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 4,
      "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                   "language_info": {"name": "python"}}}
(ROOT / "HR_Data_Cleaning.ipynb").write_text(json.dumps(nb, indent=1))
print("Notebook written:", len(cells), "cells")
