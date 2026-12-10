from pathlib import Path                                      # to check if the saved vectors file exists
import numpy as np                                            # fast maths on vectors
import pandas as pd                                           # the final ranked table
from sklearn.feature_extraction.text import TfidfVectorizer   # turns texts into TF-IDF vectors
from sklearn.metrics.pairwise import cosine_similarity        # measures how close two vectors point
from sentence_transformers import SentenceTransformer         # the SBERT model
from src.parser import find, stated_years                     # reading skills and years from the job description

SBERT_MODEL = "all-MiniLM-L6-v2"                              # small, fast SBERT model: 384 numbers per text
CHUNK_WORDS = 150                                             # SBERT reads ~256 word-pieces (~180 words) max
VECTORS_FILE = "data/cv_vectors.npy"                          # saved SBERT vectors of the Kaggle corpus


def tfidf_scores(jd_text, cv_texts):
    """Baseline: how similar is each CV to the job description, by shared important WORDS (0 to 1)."""
    vectorizer = TfidfVectorizer(stop_words="english",       # ignore words like "the", "and", "with"
                                 sublinear_tf=True)          # a word used 20 times is not 20x more important
    vectors = vectorizer.fit_transform([jd_text] + cv_texts)  # learn the vocabulary, then make one vector per text
    return cosine_similarity(vectors[0], vectors[1:])[0]     # compare the JD (row 0) with every CV (rows 1..n)


def load_sbert():
    """Load the SBERT model (downloaded from Hugging Face the first time, then read from disk)."""
    return SentenceTransformer(SBERT_MODEL)


def embed_many(texts, model):
    """One SBERT vector per text: cut each text into chunks, embed all chunks, average them per text."""
    chunks, owners = [], []                                   # every chunk, and which text it came from
    for i, text in enumerate(texts):
        words = text.split()
        for start in range(0, max(len(words), 1), CHUNK_WORDS):   # 150-word pieces (at least one piece)
            chunks.append(" ".join(words[start:start + CHUNK_WORDS]))
            owners.append(i)
    vectors = model.encode(chunks, batch_size=64,             # 64 chunks at a time
                           normalize_embeddings=True,         # each chunk vector gets length 1
                           show_progress_bar=len(chunks) > 100)   # progress bar only for big jobs
    result = np.zeros((len(texts), vectors.shape[1]))         # one empty row per text
    for i, vector in zip(owners, vectors):
        result[i] += vector                                   # add each chunk's vector to its text's row
    return result / np.linalg.norm(result, axis=1, keepdims=True)   # length 1 again (= average direction)


def sbert_scores(jd_text, cv_vectors, model):
    """Main model: similarity in MEANING between the job description and each CV vector (about 0 to 1)."""
    jd_vector = embed_many([jd_text], model)[0]               # the JD's vector
    return cv_vectors @ jd_vector                             # dot product of length-1 vectors = cosine similarity


def corpus_vectors(cv_texts, model):
    """Kaggle CV vectors: read them from the saved file, or make them once and save them."""
    if Path(VECTORS_FILE).exists():
        vectors = np.load(VECTORS_FILE)
        if len(vectors) == len(cv_texts):                     # same number of CVs -> file is up to date
            return vectors
    vectors = embed_many(cv_texts, model)                     # the slow part, done only once
    np.save(VECTORS_FILE, vectors)
    return vectors


def skill_match(jd_skills, cv_skills):
    """Share of the job's skills that the CV has (0 to 1), plus which ones it has and which it misses."""
    jd_skills, cv_skills = set(jd_skills), set(cv_skills)    # sets: no repeats, fast "in" checks
    if not jd_skills:                                         # the JD names no known skill
        return {"score": 0.0, "matched": [], "missing": []}  # same 0 for every CV -> ranking unchanged
    matched = jd_skills & cv_skills                           # & = skills in BOTH lists
    return {"score": len(matched) / len(jd_skills),          # e.g. 3 of 4 skills -> 0.75
            "matched": sorted(matched),
            "missing": sorted(jd_skills - cv_skills)}         # - = skills the JD wants but the CV lacks


def experience_fit(cv_years, needed_years):
    """1.0 if the CV has the years the job asks for, less if not (e.g. 2 of 4 years -> 0.5). None = unknown."""
    if cv_years is None:                                      # CV gives no dates and no "N years" -> we can't tell
        return None                                           # the hybrid score will leave this part out
    if not needed_years:                                      # the job does not say how many years
        return 1.0                                            # same for every CV -> ranking unchanged
    return min(cv_years / needed_years, 1.0)                  # more years than needed still gives 1.0, not more


WEIGHTS = {"sbert": 0.6, "skills": 0.3, "experience": 0.1}  # how much each part counts (they add up to 1)


def z_scores(values):
    """How far each value is above or below the average, measured in standard deviations.
    SBERT scores are close together (0.63-0.69); z-scores spread them out so they can compete with skills."""
    spread = values.std()                                     # standard deviation = typical distance from average
    if spread == 0:                                           # one CV, or all identical: no differences to show
        return np.zeros_like(values)
    return (values - values.mean()) / spread                  # e.g. 0.69 -> +2.5, 0.66 -> +2.1, 0.30 -> -1.0


def hybrid_score(sbert, skills, experience, weights=WEIGHTS):
    """Final score = weighted average of the parts we KNOW. Unknown experience is left out."""
    parts = {"sbert": sbert, "skills": skills, "experience": experience}
    known = {name: value for name, value in parts.items() if value is not None}   # drop unknown parts
    total_weight = sum(weights[name] for name in known)                        # 1.0, or 0.9 without experience
    return sum(weights[name] * value for name, value in known.items()) / total_weight


def rank_cvs(jd_text, cv_facts, cv_vectors, model, nlp, weights=WEIGHTS, scale_sbert=True):
    """Score every CV against one job description. Returns a table, best match first.
    cv_facts: one parse_cv() result per CV.  cv_vectors: their SBERT vectors, in the same order.
    scale_sbert: use z-scores of SBERT in the final score (chosen in Step 6; False = raw cosine)."""
    jd_skills = find(nlp(jd_text), "SKILL")                   # skills the job asks for
    needed = stated_years(jd_text)                            # years the job asks for (or None)
    semantic = sbert_scores(jd_text, cv_vectors, model)       # one SBERT score per CV (cosine)
    semantic_for_score = z_scores(semantic) if scale_sbert else semantic   # compared among THESE candidates
    rows = []
    for facts, sbert, sbert_scaled in zip(cv_facts, semantic, semantic_for_score):   # one CV at a time
        skills = skill_match(jd_skills, facts["skills"])
        fit = experience_fit(facts["years_experience"], needed)
        rows.append({"name": facts["name"],
                     "score": hybrid_score(sbert_scaled, skills["score"], fit, weights),   # the final score
                     "sbert": sbert,                           # the raw cosine, easier to read
                     "skills": skills["score"],
                     "experience_fit": fit,
                     "years": facts["years_experience"],
                     "highest_degree": facts["highest_degree"],
                     "matched_skills": skills["matched"],      # shown to the recruiter
                     "missing_skills": skills["missing"]})     # shown to the recruiter
    return pd.DataFrame(rows).sort_values("score", ascending=False)   # index = position in the input list


if __name__ == "__main__":                                   # only runs when we start this file directly
    # Usage:  python -m src.ranker JOB.txt              -> rank the Kaggle CVs
    #         python -m src.ranker JOB.txt CV_FOLDER    -> rank your own PDF CVs
    import sys
    from datetime import date
    from src.parser import build_nlp, parse_cv               # the parser from Step 2
    from src.pdf_reader import extract_text, ScannedPDFError  # PDF -> text from Step 1

    jd_file = sys.argv[1] if len(sys.argv) > 1 else "data/jds/ACCOUNTANT.txt"   # 1st word after the command
    cv_folder = sys.argv[2] if len(sys.argv) > 2 else None   # 2nd word (optional)
    jd = Path(jd_file).read_text(encoding="utf-8")
    model, nlp = load_sbert(), build_nlp()

    if cv_folder:                                             # YOUR OWN CVs: every PDF in the folder
        files, texts = [], []
        for pdf in sorted(Path(cv_folder).glob("*.pdf")):
            try:
                texts.append(extract_text(pdf))
                files.append(pdf.name)
            except ScannedPDFError as error:                  # scanned PDF: skip it, say why
                print("Skipped:", error)
        facts = [parse_cv(text, nlp) for text in texts]       # "Current" = today
        ranked = rank_cvs(jd, facts, embed_many(texts, model), model, nlp)
        ranked.insert(0, "cv", [files[i] for i in ranked.index])   # show the file name
    else:                                                     # KAGGLE CVs: SBERT picks 50, hybrid re-ranks them
        corpus = pd.read_csv("data/corpus.csv")
        cv_vectors = corpus_vectors(corpus["text"].tolist(), model)   # read from the saved file
        corpus["sbert"] = sbert_scores(jd, cv_vectors, model)
        top50 = corpus.nlargest(50, "sbert")                  # parsing all 2,483 would take ~4 minutes
        facts = [parse_cv(text, nlp, today=date(2018, 6, 1)) for text in top50["text"]]   # Kaggle CVs: ~2018
        ranked = rank_cvs(jd, facts, cv_vectors[top50.index], model, nlp)
        ranked.insert(0, "cv", top50["category"].to_numpy()[ranked.index])   # show the true category

    print("Job skills:", find(nlp(jd), "SKILL"), "| years needed:", stated_years(jd))
    columns = ["cv", "score", "sbert", "skills", "years", "highest_degree", "missing_skills"]
    print(ranked.head(10)[columns].round(2).to_string(index=False))   # the 10 best matches
