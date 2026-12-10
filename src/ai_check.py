"""AI-writing signals: does this CV contain phrases that AI tools (like ChatGPT) typically produce?

IMPORTANT (say this in the report): this is NOT a proof. No tool can tell for sure if a text was written by AI,
and people also use these words. So the result is only INFORMATION for HR: it never changes the score or the rank.
We show the exact phrases found, so HR can judge for themselves.
"""
import re                                                     # to find phrases and split sentences
import statistics                                             # mean and standard deviation of sentence lengths

# Phrases that AI writing tools use much more often than people. Chosen by hand; all lower case.
AI_PHRASES = [
    "proven track record", "results-driven", "results driven", "highly motivated", "dynamic and",
    "passionate about", "leverage", "leveraging", "leveraged", "spearheaded", "spearheading", "seamless",
    "seamlessly", "cutting-edge", "cutting edge", "fast-paced environment", "fast-paced", "adept at",
    "foster", "fostering", "synergy", "robust", "meticulous", "meticulously", "delve", "tapestry",
    "showcasing", "a testament to", "navigating", "ever-evolving", "holistic", "streamline", "streamlined",
    "harness", "harnessing", "elevate", "pivotal", "commitment to excellence", "eager to contribute",
    "thrive in", "drive impactful", "impactful", "innovative solutions", "stakeholder engagement",
    "strong work ethic", "go above and beyond", "keen eye for detail", "unwavering", "multifaceted",
    "in today's", "furthermore", "moreover", "additionally", "invaluable", "empower", "empowering",
]
PHRASE_RE = re.compile(r"\b(" + "|".join(re.escape(p) for p in sorted(AI_PHRASES, key=len, reverse=True)) + r")\b",
                       re.I)                                  # longest first, so "leveraging" wins over "leverage"


def sentence_lengths(text):
    """Number of words in each sentence (sentences end with . ! or ? or a new line)."""
    parts = re.split(r"[.!?\n]+", text)                       # cut the text into sentences / lines
    return [len(p.split()) for p in parts if len(p.split()) >= 5]   # ignore very short lines (headings, dates)


def ai_signals(text):
    """Look for AI-style writing. Returns {"level": "Low"/"Some"/"Many", "phrases": [...], "notes": [...]}."""
    found = sorted({m.group(0).lower() for m in PHRASE_RE.finditer(text)})   # each phrase counted once
    notes = []                                                # extra style signals, in plain English
    points = len(found)                                       # 1 point per different AI-style phrase
    if text.count("—") >= 3:                                  # long dashes are typical of AI text
        points += 1
        notes.append(f"{text.count('—')} long dashes (—)")
    lengths = sentence_lengths(text)
    if len(lengths) >= 6:                                     # enough sentences to judge the rhythm
        spread = statistics.pstdev(lengths) / statistics.mean(lengths)   # 0 = all sentences the same length
        if spread < 0.25:                                     # very even sentence lengths: typical of AI
            points += 1
            notes.append("sentences are all about the same length")
    level = "Low" if points <= 2 else "Some" if points <= 5 else "Many"
    return {"level": level, "phrases": found, "notes": notes}


if __name__ == "__main__":
    human = ("Accountant with 3 years of experience. I record daily sales in Xero and run payroll for 45 staff. "
             "Before that I worked at an NGO where I kept the cash book.")
    ai = ("Results-driven and highly motivated accountant with a proven track record of leveraging cutting-edge "
          "financial tools to streamline reporting. Adept at fostering seamless collaboration in fast-paced "
          "environments — passionate about delivering impactful, innovative solutions. Eager to contribute a "
          "keen eye for detail and an unwavering commitment to excellence.")
    for name, text in [("Human-style text", human), ("AI-style text", ai)]:
        result = ai_signals(text)
        print(f"{name}: {result['level']} -> {result['phrases']} {result['notes']}")
