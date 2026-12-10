import json                                                   # read the saved parser results
from pathlib import Path                                      # file paths
import pandas as pd                                           # tables

FACTS_FILE = "data/cv_facts.json"                             # parse_cv() results, made by src.evaluate
CHECK_FILE = "results/manual_check.csv"                       # the checklist you fill in by hand
SAMPLE_SIZE = 20                                              # how many CVs to check by hand
SEED = 42                                                     # fixed "random" choice -> same 20 CVs every time


def make_checklist(corpus, facts):
    """Pick 20 CVs (each from a different category) and list what the parser found in each."""
    corpus = corpus.assign(row=range(len(corpus)))            # remember each CV's position (= its place in facts)
    categories = corpus["category"].drop_duplicates().sample(SAMPLE_SIZE, random_state=SEED)   # 20 of 24 categories
    picked = (corpus[corpus["category"].isin(categories)]
              .groupby("category").sample(1, random_state=SEED))   # one random CV from each of them
    rows = []
    for _, cv in picked.iterrows():
        found = facts[cv["row"]]                              # what parse_cv() found in this CV
        rows.append({"id": cv["id"], "category": cv["category"],
                     "pdf": f"data/resumes/{cv['category']}/{cv['id']}.pdf",   # open this to check
                     "skills_found": "; ".join(found["skills"]),
                     "highest_degree": found["highest_degree"],
                     "certifications": "; ".join(found["certifications"]),
                     "years_found": found["years_experience"],
                     # --- empty columns: YOU fill these in after reading the PDF ---
                     "wrong_skills": "",                      # skills found that are NOT really in the CV
                     "missed_skills": "",                     # clear skills in the CV that were not found
                     "degree_ok": "",                         # y / n
                     "certs_ok": "",                          # y / n
                     "years_ok": ""})                         # y if within 1 year of your own count, else n
    return pd.DataFrame(rows)


if __name__ == "__main__":                                   # only runs when we start this file directly
    if Path(CHECK_FILE).exists():                             # never overwrite answers you already typed
        print(CHECK_FILE, "already exists - delete it first if you want a new one.")
    else:
        corpus = pd.read_csv("data/corpus.csv")
        facts = json.loads(Path(FACTS_FILE).read_text(encoding="utf-8"))
        checklist = make_checklist(corpus, facts)
        checklist.to_csv(CHECK_FILE, index=False, encoding="utf-8-sig")   # utf-8-sig: Excel opens it correctly
        print(f"Saved {len(checklist)} CVs to {CHECK_FILE}")
        print(checklist[["id", "category", "highest_degree", "years_found"]].to_string(index=False))
