"""Save ranked jobs and HR's decisions in a SQLite database, so HR can reopen them and review past candidates.

SQLite comes with Python (import sqlite3): no install, no server. The whole database is ONE file: data/hirelens.db.
Two tables:
    jobs        one row per job       (title, description, date, skills the job asks for ...)
    candidates  one row per CV in a job (scores, facts from the CV, stage, emails sent, CV text)
"""
import sqlite3                                                # the database (built into Python)
import re                                                     # makes the job title safe for an id
from contextlib import closing                                # closes the connection when we are done
from datetime import datetime                                 # the time stamp in the job id
from pathlib import Path                                      # file paths
import pandas as pd                                           # tables

DB = Path("data/hirelens.db")                                 # the database file
SEP = "; "                                                    # how a list is stored in one text cell: "Excel; SQL"
EMAIL_KIND = {"invite": "Invitation", "reject": "Rejection"}  # readable names for emails sent

# The tables. "IF NOT EXISTS" = only created the first time, so running it again is safe.
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id       TEXT PRIMARY KEY,     -- e.g. 2026-12-07_104233_accountant (unique, sorts by date)
    title        TEXT NOT NULL,
    description  TEXT NOT NULL,
    date_ranked  TEXT NOT NULL,        -- '07 Dec 2026'
    years_needed REAL,                 -- NULL = the job states no years
    job_skills   TEXT,                 -- 'Excel; QuickBooks'
    single_cv    INTEGER NOT NULL,     -- 1 = only one CV was uploaded (Match instead of Fit)
    score_label  TEXT NOT NULL         -- 'Fit' or 'Match'
);
CREATE TABLE IF NOT EXISTS candidates (
    job_id           TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,   -- which job (deleted with it)
    position         INTEGER NOT NULL, -- order of upload (the app's index)
    rank             INTEGER NOT NULL, -- 1 = best in this job
    candidate        TEXT NOT NULL,    -- name found in the CV, else the file name
    cv_file          TEXT NOT NULL,
    name             TEXT,             -- NULL = no name found
    email            TEXT,
    phone            TEXT,
    fit              REAL NOT NULL,    -- Fit (or Match) 0-100 shown in the app
    score            REAL NOT NULL,    -- hybrid score used for the order
    sbert            REAL NOT NULL,    -- meaning similarity (cosine)
    skills_score     REAL NOT NULL,    -- share of job skills found (0-1)
    experience_fit   REAL,             -- NULL = years unknown
    years_experience REAL,
    highest_degree   TEXT,
    degrees          TEXT,
    certifications   TEXT,
    cv_skills        TEXT,             -- every skill found in the CV
    matched_skills   TEXT,
    missing_skills   TEXT,
    stage            TEXT NOT NULL,    -- Shortlisted / Interview / On hold / Rejected / Not selected
    emailed          TEXT,             -- 'invite; reject' = real emails already sent
    cv_text          TEXT NOT NULL,    -- the full CV text (for "Full CV text" and evidence lines)
    notes            TEXT,             -- HR's own notes about this candidate (added 09 Dec 2026)
    PRIMARY KEY (job_id, position)     -- one row per CV per job
);
"""


def connect():
    """Open the database (the file is created the first time) and make sure the tables exist."""
    DB.parent.mkdir(parents=True, exist_ok=True)              # the data/ folder
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")                   # SQLite only obeys REFERENCES/CASCADE when this is on
    con.executescript(SCHEMA)                                 # create the tables if they are missing
    columns = [row[1] for row in con.execute("PRAGMA table_info(candidates)")]   # columns the file has now
    if "notes" not in columns:                                # a database made before notes existed:
        con.execute("ALTER TABLE candidates ADD COLUMN notes TEXT")   # add the column, keep every old row
    return con


def join(items):
    """['Excel', 'SQL'] -> 'Excel; SQL' (one text cell)."""
    return SEP.join(items)


def split(text):
    """'Excel; SQL' -> ['Excel', 'SQL'];  '' or NULL -> []."""
    return text.split(SEP) if text else []


def number(value):
    """numpy number or NaN -> plain Python float or None (SQLite cannot store numpy types)."""
    return None if value is None or pd.isna(value) else float(value)


def whole(value):
    """SQLite gives 2.0 back for 2: show it as 2 again ("Needs 2 years", not "Needs 2.0 years")."""
    return int(value) if value is not None and float(value).is_integer() else value


def make_job_id(title):
    """'Accountant (sample)' -> '2026-12-07_104233_accountant-sample' (date first, so ids sort by time)."""
    safe = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "job"   # only a-z, 0-9 and "-"
    return datetime.now().strftime("%Y-%m-%d_%H%M%S") + "_" + safe


def save_job(job, stage, sent):
    """Write one job + HR's decisions. Called again after every change: old rows out, current rows in."""
    rows = []
    for i in job["ranked"].index:                             # i = upload position of one CV
        r, f = job["ranked"].loc[i], job["facts"][i]          # scores (r) and facts from the CV (f)
        rows.append((job["id"], int(i), int(r["rank"]), r["candidate"], job["names"][i],
                     f["name"], f["email"], f["phone"],
                     float(r["fit"]), float(r["score"]), float(r["sbert"]), float(r["skills"]),
                     number(r["experience_fit"]), number(f["years_experience"]), f["highest_degree"],
                     join(f["degrees"]), join(f["certifications"]), join(f["skills"]),
                     join(r["matched_skills"]), join(r["missing_skills"]),
                     stage[i], join(kind for pos, kind in sorted(sent) if pos == i),   # emails sent to this CV
                     job["texts"][i], job.get("notes", {}).get(i, "")))   # HR's notes ("" = none yet)
    with closing(connect()) as con, con:                      # 1st "with": close at the end; 2nd: one transaction
        con.execute("DELETE FROM jobs WHERE job_id = ?", (job["id"],))   # CASCADE removes its candidates too
        con.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (job["id"], job["title"], job["jd"], job["date"], number(job["needed"]),
                     join(job["jd_skills"]), int(job["single"]), job["score_label"]))
        con.executemany(f"INSERT INTO candidates VALUES ({', '.join('?' * 24)})", rows)   # 24 columns


def load_job(job_id):
    """Read a saved job back -> (job, stage, sent) in exactly the shapes the app uses."""
    with closing(connect()) as con:
        con.row_factory = sqlite3.Row                         # rows can be read by column name: row["title"]
        j = con.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        cands = con.execute("SELECT * FROM candidates WHERE job_id = ? ORDER BY position", (job_id,)).fetchall()
    ranked = pd.DataFrame([{"name": c["name"], "score": c["score"], "sbert": c["sbert"], "skills": c["skills_score"],
                            "experience_fit": c["experience_fit"], "years": c["years_experience"],
                            "highest_degree": c["highest_degree"], "matched_skills": split(c["matched_skills"]),
                            "missing_skills": split(c["missing_skills"]), "fit": c["fit"], "rank": c["rank"],
                            "candidate": c["candidate"]} for c in cands],
                          index=[c["position"] for c in cands]).sort_values("rank")   # best first, like the app
    job = {"id": j["job_id"], "title": j["title"], "jd": j["description"], "date": j["date_ranked"],
           "needed": whole(j["years_needed"]), "jd_skills": split(j["job_skills"]),
           "single": bool(j["single_cv"]), "score_label": j["score_label"], "ranked": ranked,
           "facts": [{"name": c["name"], "email": c["email"], "phone": c["phone"], "skills": split(c["cv_skills"]),
                      "degrees": split(c["degrees"]), "highest_degree": c["highest_degree"],
                      "certifications": split(c["certifications"]), "years_experience": c["years_experience"]}
                     for c in cands],                         # list in upload order, like the app
           "names": [c["cv_file"] for c in cands], "texts": [c["cv_text"] for c in cands],
           "notes": {c["position"]: c["notes"] for c in cands if c["notes"]}}   # only candidates with notes
    stage = {c["position"]: c["stage"] for c in cands}
    sent = {(c["position"], kind) for c in cands for kind in split(c["emailed"])}
    return job, stage, sent


def list_jobs():
    """All saved jobs, newest first, with how many candidates are at each stage (for 'Past jobs')."""
    query = """SELECT j.job_id, j.title AS Job, j.date_ranked AS Ranked, COUNT(*) AS CVs,
                      SUM(c.stage = 'Shortlisted') AS Shortlisted, SUM(c.stage = 'Interview') AS Interview,
                      SUM(c.stage = 'Rejected') AS Rejected
               FROM jobs j JOIN candidates c ON c.job_id = j.job_id
               GROUP BY j.job_id ORDER BY j.job_id DESC"""
    with closing(connect()) as con:
        return pd.read_sql_query(query, con)                  # SQL result -> pandas table


def all_candidates(job_id=None):
    """Every candidate of every job (or of one job), ready for a table or a CSV file."""
    query = """SELECT j.title AS job_title, j.date_ranked, c.rank, c.candidate, c.email, c.phone,
                      ROUND(c.fit) AS fit, ROUND(c.sbert * 100) AS meaning_pct,
                      ROUND(c.skills_score * 100) AS skill_match_pct, c.matched_skills, c.missing_skills,
                      c.years_experience, c.highest_degree, c.certifications, c.stage, c.emailed,
                      c.cv_skills AS all_skills, c.notes, c.cv_file, j.job_id, c.position
               FROM candidates c JOIN jobs j ON j.job_id = c.job_id"""
    where, params = (" WHERE c.job_id = ?", (job_id,)) if job_id else ("", ())   # one job or all
    with closing(connect()) as con:
        table = pd.read_sql_query(query + where + " ORDER BY j.job_id DESC, c.rank", con, params=params)
    table["emailed"] = table["emailed"].map(lambda s: join(EMAIL_KIND[k] for k in split(s)))   # invite -> Invitation
    return table


def delete_job(job_id):
    """Remove a job and (through CASCADE) all its candidates, e.g. when a candidate asks to be forgotten."""
    with closing(connect()) as con, con:
        con.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))


if __name__ == "__main__":
    # Self-test with a tiny FAKE job (2 CVs): save -> load -> compare -> list -> table -> delete.
    ranked = pd.DataFrame({"name": ["Amina Uwase", None], "score": [0.9, 0.2], "sbert": [0.61, 0.40],
                           "skills": [0.75, 0.25], "experience_fit": [1.0, None], "years": [3.25, None],
                           "highest_degree": ["Bachelor", None],
                           "matched_skills": [["Excel", "QuickBooks", "PAYE"], ["Excel"]],
                           "missing_skills": [["Xero"], ["QuickBooks", "PAYE", "Xero"]],
                           "fit": [100.0, 0.0], "rank": [1, 2], "candidate": ["Amina Uwase", "elif"]},
                          index=[1, 0])                       # index = upload position, best first (like the app)
    facts = [{"name": None, "email": None, "phone": None, "skills": ["Excel"], "degrees": [],
              "highest_degree": None, "certifications": [], "years_experience": None},
             {"name": "Amina Uwase", "email": "amina@example.com", "phone": "+250 700 000 000",
              "skills": ["Excel", "QuickBooks", "PAYE"], "degrees": ["Bachelor"], "highest_degree": "Bachelor",
              "certifications": ["ACCA"], "years_experience": 3.25}]
    job = {"id": make_job_id("Test job (delete me)"), "title": "Test job (delete me)", "jd": "Accountant ...",
           "ranked": ranked, "facts": facts, "names": ["elif.pdf", "amina.pdf"], "texts": ["cv 0", "cv 1"],
           "date": "07 Dec 2026", "jd_skills": ["Excel", "QuickBooks", "PAYE", "Xero"], "needed": 2,
           "single": False, "score_label": "Fit"}
    stage = {1: "Interview", 0: "Rejected"}                   # HR's decisions
    sent = {(1, "invite"), (0, "reject")}                     # real emails already sent

    save_job(job, stage, sent)
    stage[0] = "On hold"                                      # HR changes their mind ...
    save_job(job, stage, sent)                                # ... and it is saved again (no duplicate rows)
    job2, stage2, sent2 = load_job(job["id"])
    same = (stage2 == stage and sent2 == sent and job2["facts"] == facts and job2["texts"] == job["texts"]
            and job2["ranked"].index.tolist() == ranked.index.tolist()
            and job2["ranked"]["matched_skills"].tolist() == ranked["matched_skills"].tolist())
    print("Database:", DB)
    print("save/load OK" if same else "save/load DIFFERENT - check the code")
    print(list_jobs().head(3).to_string(index=False))
    print(all_candidates(job["id"]).T.to_string())            # .T = one candidate per column, easier to read
    delete_job(job["id"])                                     # remove ONLY the test job
    print("Test job deleted:", job["id"] not in list_jobs()["job_id"].tolist())
