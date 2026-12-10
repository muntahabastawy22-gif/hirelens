from pathlib import Path                                # clean file paths on Windows and Linux
import pandas as pd                                     # tables (DataFrames) and CSV saving
from tqdm import tqdm                                   # progress bar, so we can see it working
from src.pdf_reader import extract_text, ScannedPDFError

rows, failed = [], []                                   # successful CVs, and files we couldn't read
pdf_paths = sorted(Path("data/resumes").rglob("*.pdf")) # every PDF in every category folder, same order every run

for pdf_path in tqdm(pdf_paths, desc="Reading PDFs"):   # tqdm wraps the list and draws the progress bar
    try:
        rows.append({
            "id": pdf_path.stem,                        # file name without ".pdf" = the CV's ID
            "category": pdf_path.parent.name,           # folder name = job category (our label for Step 6)
            "text": extract_text(pdf_path),
        })
    except ScannedPDFError:
        failed.append(pdf_path.name)                    # scanned: skip it, but remember it
    except Exception as e:
        failed.append(f"{pdf_path.name} ({e})")         # any other problem (e.g. corrupted file)

df = pd.DataFrame(rows)
df.to_csv("data/corpus.csv", index=False)               # save so later steps don't re-read the PDFs

print(f"{len(df)} CVs extracted, {len(failed)} failed: {failed}")  # also show WHICH files failed
print(df["category"].value_counts())                    # how many CVs per category
print("\n--- Sample CV text ---\n", df.iloc[0]["text"][:600])  # first 600 characters of one CV
