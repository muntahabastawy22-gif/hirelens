import pandas as pd                                        # to read O*NET and save the final table

CUSTOM_FILE = "data/skills/custom_skills.txt"              # our own list (piece 1)
ONET_FILE = "data/skills/Technology Skills.txt"            # O*NET 30.0 download
OUT_FILE = "data/skills/skills.csv"                        # the final merged list

# Company names O*NET puts in front of a tool ("Microsoft Visio"). CVs often write only "Visio".
VENDORS = ["Microsoft", "Adobe", "Amazon", "Apache", "Apple", "Atlassian", "Autodesk", "Google",
           "IBM", "Intuit", "Oracle", "Cisco", "Dassault Systemes", "The MathWorks", "Trimble"]
SKIP_SKILLS = {"go", "chef", "swift", "ruby", "r", "c"}    # normal words or single letters (we have longer names)
BAD_ALIASES = {"access", "teams", "project", "edge", "word", "windows",   # normal words left over
               "dynamics", "docs", "sheets", "database", "safari",        # after removing the vendor
               "workspace", "analytics", "cloud", "spark", "hive",        # found in the manual check:
               "ci", "ide", "mq"}                                         # "workspaces", "spark interest"...

rows = []                                                  # one row per (skill, alias) pair
seen = set()                                               # every name already used, in lower case


def add_skill(skill, aliases, source):
    """Save one skill with all its names, unless one of the names is already taken."""
    aliases = list(dict.fromkeys(aliases))                 # remove repeated names, keep the order
    if any(a.lower() in seen for a in aliases):            # already known -> our custom version wins
        return
    for alias in aliases:
        rows.append({"skill": skill, "alias": alias, "source": source})
        seen.add(alias.lower())


# 1) Our own list: "Canonical | alias | alias"
for line in open(CUSTOM_FILE, encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"):                   # skip empty lines and comments
        continue
    names = [n.strip() for n in line.split("|")]           # split the line at every "|"
    add_skill(names[0], names, "custom")                   # first name = canonical

# 2) O*NET: keep only the "Hot Technology" rows
onet = pd.read_csv(ONET_FILE, sep="\t")                    # sep="\t" because columns are split by tabs
hot = onet.loc[onet["Hot Technology"] == "Y", "Example"].unique()   # each tool name once

for name in sorted(hot):
    name = name.removesuffix(" software")                  # "Alteryx software" -> "Alteryx"
    if name.lower() in SKIP_SKILLS:
        continue
    aliases = [name]
    for vendor in VENDORS:                                 # "Microsoft Visio" -> also "Visio"
        if name.startswith(vendor + " "):
            aliases.append(name[len(vendor) + 1:])
    last = name.split()[-1]                                # "Structured query language SQL" -> "SQL"
    if " " in name and last.isupper() and last.isalpha() and len(last) > 1:   # "SQL" yes; "3D", "EC2" no
        aliases.append(last)
    aliases = [a for a in aliases if a.lower() not in BAD_ALIASES]
    add_skill(name, aliases, "onet")

# 3) Save and show a short summary
df = pd.DataFrame(rows)
df.to_csv(OUT_FILE, index=False)
print(f"{df['skill'].nunique()} skills, {len(df)} names in total")
print(df.drop_duplicates("skill")["source"].value_counts())   # how many skills came from each list
print(df[df["source"] == "onet"].head(10))                 # a few O*NET rows to look at
