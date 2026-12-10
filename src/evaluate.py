import json                                                   # save the parsed facts as text
from datetime import date                                     # what "Current" means for Kaggle CVs
from pathlib import Path                                      # file paths and file times
import numpy as np                                            # maths (log2, sorting)
import pandas as pd                                           # tables
from tqdm import tqdm                                         # progress bar
from src.parser import build_nlp, parse_cv                    # Step 2
from src.ranker import load_sbert, corpus_vectors, tfidf_scores, sbert_scores, rank_cvs   # Steps 3-5

FACTS_FILE = "data/cv_facts.json"                             # saved parse_cv() results of the Kaggle corpus
KAGGLE_TODAY = date(2018, 6, 1)                               # Kaggle CVs were written ~2018 ("Current" = mid-2018)
FACTS_DEPEND_ON = ["src/parser.py", "data/skills/skills.csv"] # if these change, the saved facts are out of date
RESULTS_FILE = "results/evaluation.csv"                       # every score, for the report


def is_outdated(saved_file, sources):
    """True if any source file was changed AFTER the saved file was made."""
    saved_time = Path(saved_file).stat().st_mtime             # when the saved file was last written
    return any(Path(source).stat().st_mtime > saved_time for source in sources)


def corpus_facts(cv_texts, nlp):
    """Parsed facts for every Kaggle CV: read them from the saved file, or parse once (~4 min) and save."""
    if Path(FACTS_FILE).exists() and not is_outdated(FACTS_FILE, FACTS_DEPEND_ON):
        facts = json.loads(Path(FACTS_FILE).read_text(encoding="utf-8"))
        if len(facts) == len(cv_texts):                       # same number of CVs -> up to date
            return facts
    facts = [parse_cv(text, nlp, today=KAGGLE_TODAY) for text in tqdm(cv_texts, desc="Parsing CVs")]
    Path(FACTS_FILE).write_text(json.dumps(facts), encoding="utf-8")   # one list of dictionaries
    return facts


def precision_at_k(relevant, k):
    """Share of the top k CVs that are correct. relevant = True/False for each CV, best-ranked first."""
    return float(np.mean(relevant[:k]))                       # e.g. 7 correct of 10 -> 0.7


def ndcg_at_k(relevant, k):
    """Like precision, but a correct CV at rank 1 counts more than one at rank 10 (1 = perfect order)."""
    gains = 1 / np.log2(np.arange(2, k + 2))                  # value of each position: 1, 0.63, 0.5, ... 0.29
    dcg = float(np.sum(gains * np.array(relevant[:k])))       # what our ranking earned
    ideal = float(np.sum(gains[:min(k, int(np.sum(relevant)))]))   # best possible: all correct CVs on top
    return dcg / ideal if ideal > 0 else 0.0


def evaluate(jd_files, corpus, facts, vectors, model, nlp):
    """Rank all CVs for every job description with 3 methods. One row per (job, method)."""
    texts = corpus["text"].tolist()
    categories = corpus["category"].to_numpy()                # the true label of every CV
    rows = []
    for jd_file in tqdm(jd_files, desc="Job descriptions"):
        jd = jd_file.read_text(encoding="utf-8")
        target = jd_file.stem                                 # file name = category, e.g. "ACCOUNTANT"
        orders = {                                            # CV positions, best match first, per method
            "TF-IDF": np.argsort(-tfidf_scores(jd, texts)),   # argsort of minus = sort high to low
            "SBERT": np.argsort(-sbert_scores(jd, vectors, model)),
            "Hybrid": rank_cvs(jd, facts, vectors, model, nlp).index.to_numpy(),   # 0.6/0.3/0.1 + z-score
        }
        for method, order in orders.items():
            relevant = categories[order] == target           # True where the CV is from the right category
            rows.append({"category": target, "method": method,
                         "P@5": precision_at_k(relevant, 5),
                         "P@10": precision_at_k(relevant, 10),
                         "nDCG@10": ndcg_at_k(relevant, 10)})
    return pd.DataFrame(rows)


WEIGHTINGS = [(1.0, 0.0, 0.0), (0.9, 0.1, 0.0), (0.8, 0.15, 0.05), (0.6, 0.3, 0.1)]   # (sbert, skills, experience)
WEIGHTINGS_FILE = "results/weightings.csv"                    # the comparison table, for the report


def compare_weightings(jd_files, corpus, facts, vectors, model, nlp):
    """Hybrid score with several weightings, with raw SBERT and with z-scored SBERT. One row per setting."""
    categories = corpus["category"].to_numpy()
    rows = []
    for sbert_w, skills_w, exp_w in WEIGHTINGS:
        weights = {"sbert": sbert_w, "skills": skills_w, "experience": exp_w}
        for scale in (False, True):                           # raw cosine, then z-scores
            p10, ndcg = [], []                                # one value per job description
            for jd_file in jd_files:
                order = rank_cvs(jd_file.read_text(encoding="utf-8"), facts, vectors, model, nlp,
                                 weights=weights, scale_sbert=scale).index.to_numpy()
                relevant = categories[order] == jd_file.stem
                p10.append(precision_at_k(relevant, 10))
                ndcg.append(ndcg_at_k(relevant, 10))
            rows.append({"weights": f"{sbert_w}/{skills_w}/{exp_w}",
                         "sbert_scale": "z-score" if scale else "raw",
                         "P@10": np.mean(p10), "nDCG@10": np.mean(ndcg)})   # average over the 24 jobs
    return pd.DataFrame(rows)


if __name__ == "__main__":                                   # only runs when we start this file directly
    corpus = pd.read_csv("data/corpus.csv")
    texts = corpus["text"].tolist()
    nlp, model = build_nlp(), load_sbert()
    facts = corpus_facts(texts, nlp)                          # saved file, ~1 second
    vectors = corpus_vectors(texts, model)                    # saved file, ~1 second

    jd_files = sorted(Path("data/jds").glob("*.txt"))         # the 24 job descriptions
    results = evaluate(jd_files, corpus, facts, vectors, model, nlp)
    Path(RESULTS_FILE).parent.mkdir(exist_ok=True)            # make the results/ folder if needed
    results.to_csv(RESULTS_FILE, index=False)

    print("\nAverage over", len(jd_files), "job descriptions:")
    print(results.groupby("method")[["P@5", "P@10", "nDCG@10"]].mean().round(3)
                 .loc[["TF-IDF", "SBERT", "Hybrid"]].to_string())   # fixed order: baseline first
    print("\nP@10 per category:")
    print(results.pivot(index="category", columns="method", values="P@10")
                 [["TF-IDF", "SBERT", "Hybrid"]].round(1).to_string())

    weightings = compare_weightings(jd_files, corpus, facts, vectors, model, nlp)   # ~8 more runs
    weightings.to_csv(WEIGHTINGS_FILE, index=False)
    print("\nHybrid weightings (sbert/skills/experience):")
    print(weightings.round(3).to_string(index=False))
