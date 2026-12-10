import re                                                  # regular expressions, for email, phone and dates
from datetime import date                                  # today's date, for "to Current"
import pandas as pd                                        # to read skills.csv
import spacy                                               # the NLP library

SKILLS_FILE = "data/skills/skills.csv"                     # made by src/build_skills.py
NOT_PLURALS = {"excels"}                                   # "+s" forms that are normal verbs ("excels at sales")

# Degree levels, highest first. Each level lists the ways CVs write it (compared in lower case).
# Short forms that are also other words are left out: "MS" (= MS Office), "MA", "Associate" alone (= Sales Associate).
DEGREES = {
    "Doctorate": ["phd", "ph.d", "ph.d.", "doctorate", "doctoral degree", "doctor of philosophy",
                  "j.d.", "juris doctor"],                 # J.D. = law degree (after a Bachelor's)
    "Master": ["master of", "master's", "masters of", "masters in", "masters :", "masters degree",   # not bare
               "master :", "mba", "msc", "m.sc", "m.s.", "m.a."],    # "masters" (= "Vendor Masters" in SAP)
    "Bachelor": ["bachelor", "bachelors", "bachelor's", "b.s", "b.s.", "bsc", "b.sc", "b.a", "b.a.",
                 "bba", "b.b.a", "bs in", "ba in", "bs :", "ba :", "bfa", "b.f.a"],   # "BS : Electrical..."
    "Associate": ["associate of", "associate :", "associates :", "associate degree", "associates degree",
                  "associate's degree", "aas", "a.a.s", "a.a."],
    "High School": ["high school diploma", "ged", "secondary school"],
}

# Certifications and licences that appear in the corpus. Name -> ways it is written (lower case).
# Short forms that are also normal words are written out in full: "CIA", "ACE", "Lean", "EA".
CERTS = {
    "CPA": ["cpa", "certified public accountant"],
    "CFA": ["cfa", "chartered financial analyst"],
    "CFP": ["cfp", "certified financial planner"],
    "ACCA": ["acca", "association of chartered certified accountants"],   # UK/Africa accounting body
    "ICDL": ["icdl", "ecdl", "international computer driving licence", "international computer driving license",
             "international computer drivers license", "international computer drivers licence"],   # computer skills licence
    "Certified Internal Auditor": ["certified internal auditor"],
    "Certified Fraud Examiner": ["certified fraud examiner", "cfe"],
    "FINRA Series License": ["series 7", "series 63", "series 66"],
    "PMP": ["pmp", "project management professional"],
    "PRINCE2": ["prince2"],
    "Six Sigma": ["six sigma", "lean six sigma"],
    "Certified ScrumMaster": ["csm", "certified scrum master", "certified scrummaster"],
    "ITIL": ["itil"],
    "CompTIA": ["comptia", "a+ certification", "a+ certified",
                "security+", "security +", "network+", "network +"],   # bare "A+" left out (= a school grade)
    "OSHA Certification": ["osha 10", "osha 30", "osha 40", "osha certification", "osha certified",
                           "osha 10-hour", "osha 30-hour"],
    "HAZWOPER": ["hazwoper"],
    "CHST": ["chst", "construction health and safety technician"],
    "NCCER": ["nccer"],
    "Forklift Certification": ["forklift certified", "forklift certification", "certified forklift"],
    "Cisco Certified": ["ccna", "ccnp", "cisco certified"],
    "Microsoft Certified": ["mcse", "mcsa", "mcp", "microsoft certified"],
    "AWS Certified": ["aws certified"],
    "CISSP": ["cissp"],
    "CISA": ["cisa"],
    "PHR / SHRM": ["phr", "sphr", "shrm-cp", "shrm-scp", "professional in human resources"],
    "Registered Nurse": ["rn", "registered nurse"],
    "LPN": ["lpn", "licensed practical nurse"],
    "CNA": ["cna", "certified nursing assistant"],
    "EMT": ["emt"],
    "CPR / First Aid": ["cpr", "first aid", "aed"],
    "BLS / ACLS": ["bls", "basic life support", "acls", "advanced cardiac life support"],
    "ServSafe": ["servsafe", "serv-safe", "serv safe"],
    "Personal Trainer Certification": ["certified personal trainer", "nasm", "ace certified"],
    "CDL": ["cdl", "commercial driver's license", "commercial drivers license"],
    "FAA A&P": ["a&p", "airframe and powerplant", "faa certified"],
    "Notary Public": ["notary public"],
    "Teaching Certification": ["teaching certification", "teaching certificate", "teaching license",
                               "educator certification"],
}


def build_nlp():
    """Load spaCy's English model and teach it our skills and degrees with an EntityRuler."""
    nlp = spacy.load("en_core_web_sm")                     # ready-made English model (finds PERSON, ORG, DATE...)
    ruler = nlp.add_pipe("entity_ruler", before="ner",     # our rules run BEFORE spaCy's own NER, so they win
                         config={"phrase_matcher_attr": "LOWER"})  # compare in lower case: "PYTHON" = "python"

    skills = pd.read_csv(SKILLS_FILE)
    patterns = [{"label": "SKILL", "pattern": form, "id": skill}    # id = canonical name
                for skill, alias in zip(skills["skill"], skills["alias"])
                for form in {alias, alias + "s"}                    # also the plural: "reconciliations"
                if form.lower() not in NOT_PLURALS]                 # ...but not verbs like "excels"
    # For degrees and certs we also add the UPPER-CASE form: spaCy cuts "b.s." into 2 pieces ("b.s" + ".")
    # but keeps "B.S." as 1 piece, like in real CVs. With both forms, "B.S.", "M.S.", "Ph.D.", "J.D." match.
    patterns += [{"label": "DEGREE", "pattern": variant, "id": level}   # same idea for degrees; id = level
                 for level, forms in DEGREES.items() for form in forms
                 for variant in {form, form.upper()}]
    patterns += [{"label": "CERT", "pattern": variant, "id": cert}      # and for certifications; id = cert name
                 for cert, forms in CERTS.items() for form in forms
                 for variant in {form, form.upper()}]
    ruler.add_patterns(patterns)
    return nlp


def find(doc, label):
    """Return the sorted canonical names of all entities with this label (e.g. "SKILL", "DEGREE")."""
    return sorted({ent.ent_id_ for ent in doc.ents if ent.label_ == label})   # set = no repeats


UNFINISHED_BEFORE = ("toward", "towards", "pursuing", "currently enrolled", "working on", "candidate for",
                     "away for completion", "away from completion",  # "one quarter away for completion of..."
                     "studying for", "preparing for")                 # "preparing for the CPA exam"
UNFINISHED_AFTER = ("expected", "anticipated", "in progress", "ongoing", "pursuing",
                    "candidate", "pending")                          # "CPA Candidate", "License Pending"
DEGREE_ONLY_AFTER = ("current",)       # "Bachelor of Science, Current" = still studying, but "CPR - Current" = still valid
NOT_A_DEGREE_BEFORE = ("mini",)                           # "Mini MBA" = a short course, not a Master's


def earned(doc, label):
    """Like find(doc, label), but skips degrees/certificates not finished yet ("toward a Bachelor's", "CPA Candidate")."""
    after_words = UNFINISHED_AFTER + (DEGREE_ONLY_AFTER if label == "DEGREE" else ())
    result = set()
    for ent in doc.ents:
        if ent.label_ != label:
            continue
        before = doc[max(0, ent.start - 4):ent.start].text.lower()   # the 4 words just before it
        after = doc[ent.end:ent.end + 8].text.lower()                 # the 8 words just after it
        if any(w in before for w in UNFINISHED_BEFORE) or any(w in after for w in after_words):
            continue                                       # not finished -> don't count it
        if ent.start > 0 and doc[ent.start - 1].lower_ in NOT_A_DEGREE_BEFORE:
            continue                                       # the word just before shows it is not a degree
        result.add(ent.ent_id_)
    return sorted(result)


def highest_degree(degrees):
    """Return the highest level in the list, using the order of DEGREES (Doctorate first), or None."""
    for level in DEGREES:                                  # dicts keep their order: Doctorate, Master, Bachelor...
        if level in degrees:
            return level
    return None


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")       # name @ domain . ending  (e.g. a.b@gmail.com)
PHONE_RE = re.compile(r"\+?\(?\d[\d ().-]{7,}\d")          # optional +, then digits with space ( ) . - between
HEADING_WORDS = {"curriculum", "vitae", "resume", "cv", "summary", "profile", "objective",      # words that appear in
                 "focus", "highlights", "skill", "skills", "experience", "work", "history",     # CV titles and
                 "education", "qualifications", "certifications", "accomplishments", "interests"}  # section headings


def extract_contact(text, nlp):
    """Return the name, email and phone at the top of a CV (None if not found)."""
    lines = text.split("\n")
    header = "\n".join(lines[:10])                         # contact details are at the top of a CV
    email = EMAIL_RE.search(text)                          # an email is never ambiguous, so search everywhere
    phone = None
    for match in PHONE_RE.finditer(header):                # numbers lower down are dates, money, etc.
        digits = re.sub(r"\D", "", match.group())          # keep only the digits
        if 9 <= len(digits) <= 15:                         # real phones have 9-15 digits; "2010 - 2015" has 8
            phone = match.group().strip()
            break
    candidates = [line.strip() for line in lines[:5] if looks_like_name(line)]   # top lines shaped like a name
    name = None
    for line in candidates:
        if any(ent.label_ == "PERSON" for ent in nlp(line.title()).ents):   # .title(): "MUGISHA" -> "Mugisha"
            name = line                                    # best case: spaCy agrees it is a person
            break
    top = [l.strip() for l in lines[:2] if l.strip().lower() not in {"curriculum vitae", "resume", "cv"}]
    if name is None and candidates and top and candidates[0] == top[0]:
        name = candidates[0]                               # backup: spaCy doesn't know the name, but it is the first line
    return {"name": name, "email": email.group() if email else None, "phone": phone}


def looks_like_name(line):
    """True if a line has the SHAPE of a name: 1-4 words, letters (plus - ' .), not a heading or ALL-CAPS title."""
    words = line.split()
    if not 1 <= len(words) <= 4:
        return False
    if not (words[0][0].isupper() and words[-1][0].isupper()):
        return False                                       # names start and end with a capital ("Abdullah bin Khalid")
    if not all(w.replace("-", "").replace("'", "").replace(".", "").isalpha() for w in words):
        return False                                       # allows Al-Rashid, O'Brien, "J." ; rejects digits, @, |
    if line.isupper() or any(w.lower() in HEADING_WORDS for w in words):
        return False                                       # "HR GENERALIST" (job title), "Career Focus" (heading)
    return True


# Section headings, chosen from the most common heading lines in the corpus. Section -> heading lines (lower case).
SECTIONS = {
    "summary": ["summary", "professional summary", "executive summary", "profile", "professional profile",
                "executive profile", "career overview", "professional overview", "career focus",
                "objective", "career objective"],
    "skills": ["skills", "highlights", "skill highlights", "technical skills", "computer skills",
               "summary of skills", "core qualifications", "qualifications", "core strengths", "areas of expertise"],
    "experience": ["experience", "professional experience", "work experience", "work history",
                   "relevant experience", "employment history", "career history"],
    "education": ["education", "education and training", "educational background", "academic background",
                  "academic qualifications"],
    "certifications": ["certifications", "certificates", "licenses", "licenses and certifications",
                       "certifications and licenses"],
    "other": ["accomplishments", "core accomplishments", "additional information", "languages", "interests",
              "affiliations", "professional affiliations", "personal information", "activities and honors",
              "publications", "presentations", "references", "hobbies"],
}
HEADING_TO_SECTION = {h: s for s, headings in SECTIONS.items() for h in headings}   # "work history" -> "experience"


def split_sections(text):
    """Cut a CV into sections. Returns {"header": ..., "experience": ..., "education": ...}."""
    sections = {"header": ""}                              # text before the first heading = name, title, contact
    current = "header"
    for line in text.split("\n"):
        key = line.strip().rstrip(":").strip().lower()     # "Work History:" -> "work history"
        if key in HEADING_TO_SECTION:                      # the WHOLE line is a known heading
            current = HEADING_TO_SECTION[key]              # from now on, lines go into this section
            sections.setdefault(current, "")               # create it the first time we see it
        else:
            sections[current] += line + "\n"               # normal line: add it to the current section
    return {name: body.strip() for name, body in sections.items()}


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun",
                                      "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}   # "jan" -> 1 ... "dec" -> 12
ONE_DATE = r"(?:\d{1,2}/\d{4}|[A-Za-z]{3,9}\.?\s+\d{4}|\d{4})"   # 04/2016 | April 2016 | Apr. 2016 | 2016
DATE_RANGE_RE = re.compile(rf"({ONE_DATE})\s*(?:to|-|–|—)\s*({ONE_DATE}|present|current|now|today)", re.I)


def to_month_number(text, is_end, today):
    """Turn "04/2016", "April 2016" or "2016" into one number: year * 12 + month (easy to subtract)."""
    if text.lower() in ("present", "current", "now", "today"):
        return today.year * 12 + today.month
    year = int(re.search(r"\d{4}", text).group())          # the 4-digit year
    if "/" in text:                                        # 04/2016 -> month 4
        month = int(text.split("/")[0])
    elif text[:3].lower() in MONTHS:                       # April 2016 -> month 4
        month = MONTHS[text[:3].lower()]
    else:                                                  # only a year: start in January, end in December
        month = 12 if is_end else 1
    return year * 12 + month


def years_of_experience(experience_text, today=None):
    """Total years worked. Overlapping jobs are counted only once (we collect the months in a set)."""
    today = today or date.today()                          # what "Current" means (Kaggle CVs are from ~2018)
    months_worked = set()                                  # a set keeps each month only once
    for start_text, end_text in DATE_RANGE_RE.findall(experience_text):
        start = to_month_number(start_text, False, today)
        end = to_month_number(end_text, True, today)
        if 1950 * 12 <= start <= end <= start + 50 * 12:   # skip impossible ranges (end before start, > 50 years)
            months_worked.update(range(start, end + 1))    # every month of this job, first and last included
    if not months_worked:
        return None                                        # no usable dates -> we don't know (NOT zero)
    return round(len(months_worked) / 12, 2)               # months -> years, 2 decimals (keeps whole months exact)


NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10}
STATED_YEARS_RE = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\b"   # 3 | three
                             r"\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?"        # optional "+", "-5", "–5", "to 5+"
                             r"[\])]?\s*(?:years?|yrs?)", re.I)                          # "[1-3+] years" | year | yrs


def stated_years(text, need_experience_word=False):
    """Years written as words: "3+ years", "3-5 years", "over 20 years experience". Returns a number or None.
    Job descriptions: any "N years" is accepted. CVs: need_experience_word=True, so "5 year budget" is ignored."""
    matches = list(STATED_YEARS_RE.finditer(text))          # every "N years" in the text
    after = [text[m.end():m.end() + 40].split(".")[0].lower() for m in matches]   # rest of the SAME sentence
    near_experience = [m for m, rest in zip(matches, after) if "experience" in rest]
    candidates = near_experience if need_experience_word else (near_experience or matches)
    if not candidates:
        return None                                         # the text does not say
    number = candidates[0].group(1).lower()                 # prefer "3 years OF EXPERIENCE" over "for 20 years"
    return int(number) if number.isdigit() else NUMBER_WORDS[number]   # "3" -> 3, "three" -> 3


def parse_cv(text, nlp, today=None):
    """Run every extractor on one CV and return all the facts in one dictionary."""
    sections = split_sections(text)                        # cut the CV into parts
    doc = nlp(text)                                        # run spaCy ONCE on the whole CV
    degrees = earned(doc, "DEGREE")                        # finished degrees only
    years = years_of_experience(sections.get("experience", ""), today)   # 1) count dated jobs
    if years is None:
        years = stated_years(text, need_experience_word=True)   # 2) "over 20 years experience" written in the CV
    return {                                               # 3) still None = unknown
        **extract_contact(text, nlp),                      # name, email, phone  (** = copy its keys in here)
        "skills": find(doc, "SKILL"),
        "degrees": degrees,
        "highest_degree": highest_degree(degrees),
        "certifications": earned(doc, "CERT"),             # skips "Pursuing CPA", "CPA Candidate"
        "years_experience": years,
    }


if __name__ == "__main__":                                 # only runs when we start this file directly
    import json                                            # to print the result neatly
    nlp = build_nlp()

    cv = ("CURRICULUM VITAE\nMuntaha Ahmed\nData Analyst, Kigali\nmuntaha.a@gmail.com | +250 788 123 456\n"
          "Summary\nAnalyst skilled in Python, SQL and Power BI.\n"
          "Work History:\nData Analyst, Bank of Kigali 01/2021 to 12/2022\n"
          "Part-time Tutor 06/2022 to 05/2023\n"           # overlaps the job above in 2022
          "Education\nBachelor of Science : Statistics, 2019\nMBA, 2024\n"
          "Certifications\nPMP, CPR/First Aid")
    print(json.dumps(parse_cv(cv, nlp), indent=2))         # indent=2: one field per line

    kaggle_cv = pd.read_csv("data/corpus.csv").iloc[0]["text"]   # also try one real CV from the corpus
    print(json.dumps(parse_cv(kaggle_cv, nlp, today=date(2018, 6, 1)), indent=2))   # Kaggle CVs are from ~2018
