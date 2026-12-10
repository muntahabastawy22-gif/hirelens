import html                                                   # makes CV text safe to show inside HTML
import io                                                     # a PDF from inside a ZIP, kept in memory
import zipfile                                                # read a ZIP of CVs (built into Python)
from datetime import date, datetime, time, timedelta          # today's date, interview slots
from pathlib import Path                                      # the sample-CV folder
import pandas as pd                                          # tables
import streamlit as st                                        # turns this Python file into a web page
from src.pdf_reader import extract_text, ScannedPDFError      # Step 1: PDF -> clean text
from src.parser import build_nlp, parse_cv, find, stated_years   # Step 2: facts from text
from src.ranker import load_sbert, embed_many, rank_cvs, hybrid_score   # Steps 3-5: vectors, scores, ranking
from src import emailer                                       # Step 7: email texts, .ics file, Gmail sending
from src import history                                       # SQLite database: save jobs, reopen them, CSV export
from src.ai_check import ai_signals                           # AI-writing signals (information only, not in the score)
from src.report import shortlist_pdf                          # one-page PDF shortlist report (no extra package)

APP_NAME = "HireLens"                                         # the product name (change it here only)
TAGLINE = "AI-assisted CV screening for HR teams"             # the short line under the name

st.set_page_config(page_title=APP_NAME, page_icon=":material/work:", layout="wide",
                   initial_sidebar_state="collapsed")

# The look of the app (CSS). Streamlit draws the widgets; this block only changes colours, shadows, shapes and motion.
# Design: dark navy "glass" dashboard. Accent = blue -> violet -> cyan gradient; green/red ONLY for skills;
# amber/fuchsia ONLY for AI-writing signals. No animations: a work tool used all day should stay calm.
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
:root {--bg:#060B1A; --card:rgba(16,27,54,0.72); --line:rgba(130,165,255,0.14); --text:#E6EDF7; --muted:#8FA3C0;
       --blue:#4F8BFF; --violet:#8B5CF6; --cyan:#22D3EE;
       --grad:linear-gradient(120deg, #3B82F6 0%, #8B5CF6 55%, #22D3EE 100%);}
html, body, .stApp, [class*="st-"] {font-family:'Inter', sans-serif;}                /* one modern font everywhere */
[data-testid="stIconMaterial"], [data-testid="stExpanderIcon"], [data-testid="stAlertDynamicIcon"],
[data-testid="stToastDynamicIcon"]
    {font-family:'Material Symbols Rounded' !important;}     /* ...but icons keep the icon font (buttons, warnings, pop-ups) */                             /* ...but keep the icon font */
h1, h2, h3, .brand b, .welcome, .kpi .n, .stat .n {font-family:'Space Grotesk', 'Inter', sans-serif !important;}

/* --- page: deep navy with slow moving colour glows (aurora) and a faint grid --- */
.stApp {background:
    radial-gradient(ellipse 60% 45% at 12% 0%, rgba(59,130,246,0.22), transparent 70%),
    radial-gradient(ellipse 50% 40% at 92% 8%, rgba(139,92,246,0.20), transparent 70%),
    radial-gradient(ellipse 60% 50% at 50% 110%, rgba(34,211,238,0.10), transparent 70%),
    var(--bg) !important; background-attachment:fixed !important;}
.stApp::before {content:""; position:fixed; inset:0; pointer-events:none; z-index:0; opacity:0.5;
    background-image:linear-gradient(rgba(130,165,255,0.05) 1px, transparent 1px),
                     linear-gradient(90deg, rgba(130,165,255,0.05) 1px, transparent 1px);
    background-size:44px 44px; mask-image:radial-gradient(ellipse at 50% 0%, #000 30%, transparent 75%);}
header[data-testid="stHeader"] {display:none;}               /* hide Streamlit's empty top toolbar */
.block-container {padding-top:1rem; max-width:1400px; position:relative; z-index:1;}
.stApp, .stMarkdown, p, label, span, li {color:var(--text);}

/* --- top bar: glass strip with a glowing logo --- */
.st-key-appbar {background:rgba(12,21,44,0.65); backdrop-filter:blur(14px); border:1px solid var(--line);
                border-radius:18px; padding:10px 20px; min-height:66px; box-shadow:0 10px 40px rgba(0,0,0,0.35);}
.brand {display:flex; align-items:center; gap:14px;}
.logo {width:42px; height:42px; border-radius:13px; background:var(--grad); color:#FFFFFF; font-weight:800;
       display:flex; align-items:center; justify-content:center; box-shadow:0 0 24px rgba(139,92,246,0.55);}
.brand b {font-size:1.25rem; letter-spacing:-0.01em; color:#FFFFFF;}
.brand small {display:block; color:var(--muted); font-size:0.8rem;}
.st-key-newjob button {background:rgba(255,255,255,0.06); border:1px solid rgba(130,165,255,0.35); color:#FFFFFF; border-radius:12px;}
.st-key-newjob button:hover {background:rgba(79,139,255,0.18); border-color:var(--blue); color:#FFFFFF;}

/* --- hero (screen 1) and job hero (screen 2) --- */
.hero {position:relative; overflow:hidden; border-radius:26px; padding:44px 44px 36px; margin:18px 0 20px;
       background:linear-gradient(135deg, rgba(30,58,138,0.55), rgba(76,29,149,0.40) 60%, rgba(8,47,73,0.45));
       border:1px solid rgba(130,165,255,0.22); box-shadow:0 30px 80px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.08);}
.hero > * {position:relative;}
.eyebrow {display:inline-block; font-size:0.75rem; font-weight:700; letter-spacing:0.14em; text-transform:uppercase;
          color:var(--cyan); padding:5px 12px; border:1px solid rgba(34,211,238,0.35); border-radius:999px;
          background:rgba(34,211,238,0.08); margin-bottom:14px;}
.hero h1 {font-size:2.9rem; font-weight:700; margin:0 0 10px; letter-spacing:-0.03em; padding:0; line-height:1.08; color:#FFFFFF;}
.gradtext {background:linear-gradient(90deg, #60A5FA, #C084FC, #22D3EE, #60A5FA); background-size:200% auto;
           -webkit-background-clip:text; background-clip:text; color:transparent;}
.hero p {color:#C9D6EA; font-size:1.05rem; margin:0; max-width:760px; line-height:1.6;}
.hero .badges {margin-top:20px;}
.hbadge {display:inline-block; padding:7px 14px; margin:0 8px 8px 0; border-radius:999px; font-size:0.82rem;
         background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.14); color:#E6EDF7; backdrop-filter:blur(6px);}
.hbadge::before {content:"●"; color:var(--cyan); margin-right:7px; font-size:0.6rem; vertical-align:2px;}
.stats {display:flex; gap:34px; flex-wrap:wrap; margin-top:26px; padding-top:20px; border-top:1px solid rgba(255,255,255,0.10);}
.stat .n {font-size:1.9rem; font-weight:700; line-height:1;} .stat .t {font-size:0.78rem; color:var(--muted); margin-top:4px;}
.jobhero {padding:28px 34px;}
.jobhero h1 {font-size:2.1rem;}
.jobhero .skills .chip {background:rgba(255,255,255,0.07); color:#E6EDF7; border:1px solid rgba(255,255,255,0.16);}

/* --- glass cards --- */
.welcome {font-size:1.35rem; font-weight:700; margin:30px 0 12px; color:#FFFFFF; letter-spacing:-0.01em;}
.step {background:var(--card); border-radius:18px; padding:20px; margin-bottom:14px; height:100%; position:relative;
       border:1px solid var(--line); backdrop-filter:blur(12px); transition:transform .2s, border-color .2s, box-shadow .2s;}
.step:hover {transform:translateY(-4px); border-color:rgba(139,92,246,0.55); box-shadow:0 14px 40px rgba(139,92,246,0.18);}
.step b {color:#FFFFFF;}
.num {display:inline-flex; width:32px; height:32px; border-radius:10px; color:#FFFFFF; font-weight:700;
      background:var(--grad); align-items:center; justify-content:center; margin-right:10px; box-shadow:0 0 16px rgba(79,139,255,0.45);}
[data-testid="stVerticalBlockBorderWrapper"] {background:var(--card); border-radius:20px !important; backdrop-filter:blur(14px);
       border:1px solid var(--line) !important; box-shadow:0 20px 50px rgba(0,0,0,0.30);}       /* every bordered container */

/* --- KPI tiles (pipeline) --- */
.kpis {display:grid; grid-template-columns:repeat(5, 1fr); gap:14px; margin:4px 0 18px;}
.kpi {background:var(--card); border-radius:18px; padding:16px 18px; border:1px solid var(--line); position:relative;
      overflow:hidden; backdrop-filter:blur(12px);}
.kpi::before {content:""; position:absolute; left:0; right:0; top:0; height:3px; background:var(--c); box-shadow:0 0 18px var(--c);}
.kpi::after {content:""; position:absolute; right:-30px; bottom:-30px; width:90px; height:90px; border-radius:50%;
             background:var(--c); opacity:0.10; filter:blur(6px);}
.kpi .n {font-size:2rem; font-weight:700; color:#FFFFFF; line-height:1.1;}
.kpi .t {font-size:0.76rem; color:var(--muted); text-transform:uppercase; letter-spacing:0.08em;}
@media (max-width: 900px) {.kpis {grid-template-columns:repeat(2, 1fr);}}

/* --- top 3 --- */
.podium {display:grid; grid-template-columns:repeat(3, 1fr); gap:14px; margin:0 0 20px;}
.pcard {background:var(--card); border-radius:18px; padding:16px 18px; border:1px solid var(--line); display:flex;
        align-items:center; gap:14px; backdrop-filter:blur(12px); position:relative; overflow:hidden;
        transition:transform .2s, border-color .2s;}
.pcard:hover {transform:translateY(-3px); border-color:rgba(34,211,238,0.5);}
.pcard.first {border-color:rgba(139,92,246,0.55); box-shadow:0 0 40px rgba(139,92,246,0.20);}
.pcard .who {flex:1; min-width:0;} .pcard .who b {display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; color:#FFFFFF;}
.place {font-size:0.72rem; font-weight:700; text-transform:uppercase; letter-spacing:0.1em;
        background:var(--grad); -webkit-background-clip:text; background-clip:text; color:transparent;}
@media (max-width: 900px) {.podium {grid-template-columns:1fr;}}

/* --- avatar + glowing score ring --- */
.avatar {width:46px; height:46px; border-radius:50%; flex:none; display:flex; align-items:center; justify-content:center;
         color:#FFFFFF; font-weight:700; background:var(--grad); box-shadow:0 0 0 3px rgba(6,11,26,0.9), 0 0 0 4px rgba(130,165,255,0.35);}
.avatar.big {width:68px; height:68px; font-size:1.35rem;}
.ring {--p:0; width:60px; height:60px; border-radius:50%; flex:none; display:grid; place-items:center;
       background:conic-gradient(#22D3EE 0%, #8B5CF6 calc(var(--p) * 1%), rgba(255,255,255,0.08) 0);
       filter:drop-shadow(0 0 10px rgba(139,92,246,0.45));}
.ring.big {width:100px; height:100px;}
.ring span {width:78%; height:78%; border-radius:50%; background:#0B1430; display:grid; place-items:center;
            font-weight:700; color:#FFFFFF; font-size:1rem; font-family:'Space Grotesk', sans-serif;}
.ring.big span {font-size:1.7rem;}
.ringlabel {font-size:0.7rem; color:var(--muted); text-align:center; margin-top:6px; text-transform:uppercase; letter-spacing:0.07em;}
.phead {display:flex; align-items:center; gap:18px; flex-wrap:wrap;}           /* ring drops below on narrow screens */
.phead .who {flex:1; min-width:160px;} .phead h3 {margin:0 0 4px; padding:0; font-size:1.55rem; font-weight:700; color:#FFFFFF;}

/* --- chips, quotes, facts --- */
.pill {display:inline-block; padding:5px 13px; margin:6px 6px 0 0; border-radius:999px; background:rgba(255,255,255,0.07);
       color:#E6EDF7; font-size:0.8rem; border:1px solid rgba(255,255,255,0.16);}
.chip {display:inline-block; padding:4px 12px; margin:3px 5px 3px 0; border-radius:999px; font-size:0.8rem; font-weight:500;}
.ok {background:rgba(34,197,94,0.14); color:#4ADE80; border:1px solid rgba(74,222,128,0.30);}
.miss {background:rgba(239,68,68,0.13); color:#F87171; border:1px solid rgba(248,113,113,0.30);}
.other {background:rgba(148,163,184,0.10); color:#CBD5E1; border:1px solid rgba(148,163,184,0.22);}
.quote {border-left:3px solid var(--cyan); background:rgba(34,211,238,0.06); padding:9px 14px; margin:6px 0;
        font-size:0.88rem; border-radius:0 12px 12px 0; color:#D6E2F2;}
.quote mark {background:rgba(34,197,94,0.20); color:#86EFAC; padding:0 4px; border-radius:4px;}
.muted {color:var(--muted); font-size:0.88rem;}
.why {background:linear-gradient(90deg, rgba(59,130,246,0.14), rgba(139,92,246,0.10)); border:1px solid rgba(130,165,255,0.22);
      border-radius:16px; padding:14px 18px; font-size:0.93rem; margin:14px 0 16px; color:#DCE6F5;}
.why b {color:#FFFFFF;}
.label {font-size:0.72rem; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:0.1em; margin:16px 0 8px;}
.barrow {display:flex; align-items:center; gap:10px; font-size:0.85rem; margin:9px 0;}
.barrow .name {width:170px; color:#CBD5E1;} .barrow .val {width:64px; text-align:right; color:#FFFFFF; font-weight:600;}
.track {flex:1; height:9px; background:rgba(255,255,255,0.07); border-radius:999px; overflow:hidden;}
.fill {height:9px; border-radius:999px; background:var(--grad); box-shadow:0 0 12px rgba(79,139,255,0.6);}
.fact {display:flex; justify-content:space-between; gap:8px; font-size:0.85rem; padding:7px 0;
       border-bottom:1px solid rgba(255,255,255,0.06); flex-wrap:wrap; overflow-wrap:anywhere;}
.tag {font-size:0.68rem; padding:2px 8px; border-radius:999px; white-space:nowrap;}
.mail {border:1px solid var(--line); border-radius:14px; padding:16px 20px; font-size:0.9rem; background:rgba(11,20,48,0.8); color:#DCE6F5;}
.stagebadge {padding:4px 12px; border-radius:999px; font-size:0.76rem; font-weight:600;}
.s-shortlisted {background:rgba(96,165,250,0.15); color:#93C5FD; border:1px solid rgba(96,165,250,0.35);}
.s-interview {background:var(--grad); color:#FFFFFF;}
.s-on {background:rgba(251,191,36,0.14); color:#FCD34D; border:1px solid rgba(251,191,36,0.35);}
.s-rejected {background:rgba(100,116,139,0.30); color:#E2E8F0;}   /* green/red = skills only */
.s-not {background:rgba(51,65,85,0.45); color:#94A3B8;}
.found {background:rgba(79,139,255,0.15); color:#93C5FD;}  .notfound {background:rgba(148,163,184,0.10); color:#7C8BA1;}

/* --- AI-writing signals (amber / fuchsia: never green or red, those mean skills) --- */
.aibox {border-radius:16px; padding:14px 18px; margin:12px 0 4px; border:1px solid rgba(217,70,239,0.22);
        background:linear-gradient(135deg, rgba(217,70,239,0.07), rgba(16,27,54,0.4));}
.aibox b {color:#FFFFFF;}
.ailevel {padding:3px 12px; border-radius:999px; font-size:0.76rem; font-weight:700;}
.ai-low {background:rgba(148,163,184,0.14); color:#CBD5E1;} .ai-some {background:rgba(251,191,36,0.15); color:#FCD34D;}
.ai-many {background:rgba(217,70,239,0.18); color:#F0ABFC;}
.aiphrase {display:inline-block; padding:2px 10px; margin:4px 4px 0 0; border-radius:999px; font-size:0.76rem;
           background:rgba(217,70,239,0.12); color:#F0ABFC; border:1px solid rgba(217,70,239,0.28);}

/* --- insights tab --- */
.igrid {display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; margin:6px 0 18px;}
@media (max-width: 900px) {.igrid {grid-template-columns:repeat(2, 1fr);}}
.icard {background:var(--card); border:1px solid var(--line); border-radius:18px; padding:16px 18px;}
.icard .n {font-size:1.8rem; font-weight:700; font-family:'Space Grotesk', sans-serif; line-height:1.1;}
.icard .t {font-size:0.74rem; color:var(--muted); text-transform:uppercase; letter-spacing:0.08em;}
.hist {display:flex; align-items:flex-end; gap:10px; height:170px; padding:10px 4px 0; border-bottom:1px solid rgba(255,255,255,0.08);}
.hcol {flex:1; display:flex; flex-direction:column; align-items:center; justify-content:flex-end; height:100%; gap:6px;}
.hbar {width:100%; max-width:64px; border-radius:10px 10px 4px 4px; background:var(--grad); box-shadow:0 0 18px rgba(139,92,246,0.35);
       min-height:3px; transform-origin:bottom;}
.hcol .c {font-size:0.8rem; font-weight:700; color:#FFFFFF;}
.hlabels {display:flex; gap:10px; padding:6px 4px 0;} .hlabels span {flex:1; text-align:center; font-size:0.72rem; color:var(--muted);}
.rare {font-size:0.66rem; padding:1px 7px; border-radius:999px; background:rgba(251,191,36,0.14); color:#FCD34D; margin-left:6px;}

/* --- widgets: buttons, inputs, tabs, tables --- */
.stButton button, .stDownloadButton button {border-radius:12px; font-weight:600; transition:transform .15s, box-shadow .15s, border-color .15s;
       border:1px solid rgba(130,165,255,0.25); background:rgba(255,255,255,0.04); color:#E6EDF7;}
.stButton button:hover, .stDownloadButton button:hover {transform:translateY(-1px); border-color:var(--blue);
       box-shadow:0 8px 24px rgba(79,139,255,0.25); color:#FFFFFF;}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {background:var(--grad); background-size:150% auto; border:none; color:#FFFFFF;
       box-shadow:0 8px 26px rgba(99,102,241,0.40);}
.stButton button[kind="primary"]:hover {background-position:right center; box-shadow:0 10px 34px rgba(139,92,246,0.55);}
.stButton button:disabled {opacity:0.45; box-shadow:none; transform:none;}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, [data-baseweb="base-input"]
       {border-radius:12px !important; background:rgba(6,11,26,0.55) !important;}
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within {box-shadow:0 0 0 3px rgba(79,139,255,0.25);}
[data-testid="stFileUploaderDropzone"] {background:rgba(79,139,255,0.06); border:1.5px dashed rgba(130,165,255,0.45);
       border-radius:16px;}
[data-testid="stFileUploaderDropzone"]:hover {border-color:var(--cyan); background:rgba(34,211,238,0.07);}
.stTabs [data-baseweb="tab-list"] {gap:6px; background:rgba(12,21,44,0.65); padding:6px; border-radius:16px;
       border:1px solid var(--line); backdrop-filter:blur(12px);}
.stTabs [data-baseweb="tab"] {border-radius:11px; padding:7px 20px; height:auto; color:var(--muted);}
.stTabs [aria-selected="true"] {background:var(--grad); color:#FFFFFF; box-shadow:0 4px 18px rgba(99,102,241,0.45);}
.stTabs [aria-selected="true"] p {color:#FFFFFF; font-weight:600;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none;}
[data-testid="stDataFrame"] {border-radius:16px; overflow:hidden; border:1px solid var(--line);}
[data-testid="stExpander"] details {border-radius:14px; border:1px solid var(--line); background:rgba(12,21,44,0.5);}
[data-testid="stMetric"] {background:var(--card); border-radius:14px; padding:10px 14px;}
hr {border-color:rgba(255,255,255,0.08) !important;}
.footer {text-align:center; color:#5E6F8C; font-size:0.78rem; margin:40px 0 10px; letter-spacing:0.04em;}
.footer b {background:var(--grad); -webkit-background-clip:text; background-clip:text; color:transparent;}
</style>""", unsafe_allow_html=True)

DEMO = Path("data/demo")                                      # 10 fictional Rwandan CVs + 2 Kigali jobs (pitch demo)


def demo_options():
    """Menu label -> (job title, job file, CV folder), for every ready-made demo that exists on this computer."""
    options = {}
    count = len(list(DEMO.glob("*.pdf")))                     # every demo CV is used for every demo job
    for job_file in sorted(DEMO.glob("job_*.txt")):           # job_accountant_kigali.txt -> "Accountant Kigali"
        name = (job_file.stem.removeprefix("job_").removesuffix("_kigali").replace("_", " ").title()
                .replace("It ", "IT ").replace("Hr ", "HR "))
        options[f"{name}: {count} demo CVs"] = (f"{name} (demo)", job_file, DEMO)
    return options
STAGES = ["Shortlisted", "Interview", "On hold", "Rejected", "Not selected"]   # where a candidate can be


@st.cache_resource                                            # load the 2 models ONCE, not on every click
def load_models():
    return build_nlp(), load_sbert()


def app_bar(new_job=False):
    """The blue band at the top of both screens: logo, name, tagline (and "New job" on the review screen)."""
    initials = "".join(c for c in APP_NAME if c.isupper())[:2]   # "HireLens" -> "HL"
    with st.container(key="appbar"):                          # key -> CSS class "st-key-appbar" = blue band
        brand, button = st.columns([3, 1], vertical_alignment="center")   # wider button column: no cut-off text
        brand.markdown(f'<div class="brand"><div class="logo">{initials}</div>'
                       f'<div><b>{APP_NAME}</b><small>{TAGLINE}</small></div></div>', unsafe_allow_html=True)
        if new_job and button.button("New job", icon=":material/add:", key="newjob", width="stretch"):
            st.session_state.clear()                          # forget everything, back to screen 1
            st.rerun()


def shown(job, i):
    """The name to show: the real one, or "Candidate #3" when blind screening is on (judge skills, not names)."""
    if st.session_state.get("blind"):
        return f"Candidate #{int(job['ranked'].at[i, 'rank'])}"
    return job["ranked"].at[i, "candidate"]


def chips(items, kind):
    """Skills as small coloured labels. kind = ok (green), miss (red) or other (grey)."""
    return " ".join(f'<span class="chip {kind}">{html.escape(s)}</span>' for s in items) or '<span class="muted">—</span>'


def evidence(text, skills, nlp, limit=5):
    """The CV lines that prove each matched skill, as HTML with the skill words highlighted."""
    lines = {}                                                # line start -> list of (word start, word end)
    for ent in nlp(text).ents:                                # every skill the parser found in this CV
        if ent.label_ == "SKILL" and ent.ent_id_ in skills:
            start = text.rfind("\n", 0, ent.start_char) + 1   # beginning of the line with this skill
            lines.setdefault(start, []).append((ent.start_char, ent.end_char))
    result = []
    for start, spans in list(lines.items())[:limit]:          # at most 5 lines
        end = text.find("\n", start)                          # end of the line
        end = len(text) if end == -1 else end
        pieces, pos = [], start                               # build the line piece by piece
        for s, e in spans:
            pieces.append(html.escape(text[pos:s]))           # normal text before the skill
            pieces.append(f"<mark>{html.escape(text[s:e])}</mark>")   # the skill, highlighted
            pos = e
        pieces.append(html.escape(text[pos:end]))             # the rest of the line
        result.append("".join(pieces).strip())
    return result


# Single CV check: with ONE CV there is nothing to compare with, so Fit (best-in-batch) and the
# z-score don't work. Instead the SBERT similarity goes on a FIXED scale taken from the evaluation
# (2,483 CVs x 24 jobs): 0.24 = median of NON-matching CVs, 0.55 = top quarter of matching CVs.
MEANING_LOW, MEANING_HIGH = 0.24, 0.55


def meaning_scaled(sbert):
    """Raw SBERT similarity -> 0..1 on the fixed scale (0.24 or less -> 0, 0.55 or more -> 1)."""
    return min(max((sbert - MEANING_LOW) / (MEANING_HIGH - MEANING_LOW), 0.0), 1.0)


def match_score(row):
    """0-100 for ONE CV: the ranker's own hybrid_score (same weights 0.6/0.3/0.1, unknown experience
    left out), only with the meaning part on the fixed scale instead of the z-score."""
    experience = None if pd.isna(row["experience_fit"]) else row["experience_fit"]   # NaN -> unknown
    return round(100 * hybrid_score(meaning_scaled(row["sbert"]), row["skills"], experience))


def verdict(match):
    """Match number -> words HR can act on."""
    return "Strong match" if match >= 70 else "Possible match" if match >= 40 else "Weak match"


def duration(years):
    """Years as HR would say them: 0.25 -> "3 months", 1.08 -> "1 year 1 month", 12.33 -> "12 years 4 months"."""
    total = round(years * 12)                                 # back to whole months
    y, m = divmod(total, 12)                                  # 16 months -> 1 year and 4 months
    parts = []
    if y:
        parts.append(f"{y} year" + ("s" if y > 1 else ""))    # "1 year", "2 years"
    if m:
        parts.append(f"{m} month" + ("s" if m > 1 else ""))   # "1 month", "3 months"
    return " ".join(parts) or "less than 1 month"            # 0 months -> say so, not ""


def why_sentence(row, f, job):
    """One plain sentence that explains the rank, built only from facts the parser found."""
    total, skills = len(job["jd_skills"]), len(row["matched_skills"])
    parts = [f"has {skills} of {total} job skills" if total else "the job lists no skills from our list"]
    years = f["years_experience"]
    needs = f" (needs {job['needed']})" if job["needed"] else ""
    parts.append("experience unknown" if years is None else f"{duration(years)} of experience{needs}")
    parts.append(f"{f['highest_degree']} degree" if f["highest_degree"] else "no degree found")
    start = (f"Single CV check, {verdict(row['fit']).lower()}: " if job.get("single")   # no other CVs
             else f"Ranked #{row['rank']} of {len(job['ranked'])}: ")
    sentence = start + ", ".join(parts) + "."
    if row["missing_skills"]:                                 # say what is missing, so HR can ask about it
        sentence += " Missing: " + ", ".join(row["missing_skills"]) + "."
    return html.escape(sentence)


def bar(name, value):
    """One labelled bar for the score breakdown. value = 0..100, or None when unknown."""
    width = 0 if value is None else value
    shown = "unknown" if value is None else f"{value:.0f}%"
    return (f'<div class="barrow"><span class="name">{name}</span><div class="track">'
            f'<div class="fill" style="width:{width:.0f}%"></div></div><span class="val">{shown}</span></div>')


def fact(label, value):
    """One row of the fact sheet: label, value, and whether the parser found it in the CV."""
    found = bool(value)                                       # empty list / None / "" = not found
    tag = '<span class="tag found">found in CV</span>' if found else '<span class="tag notfound">not found</span>'
    return (f'<div class="fact"><span class="muted">{label}</span>'
            f'<span>{html.escape(str(value)) if found else "—"} {tag}</span></div>')


def initials(name):
    """'Amina Uwase' -> 'AU';  'accountant_12338274' -> 'AC' (for the round avatar)."""
    words = [w for w in name.replace("_", " ").split() if w[0].isalpha()]
    return ("".join(w[0] for w in words[:2]) if len(words) > 1 else (words[0][:2] if words else "?")).upper()


def ring(value, label="", big=False):
    """A round score ring (CSS conic-gradient) filled to value %, with the number in the middle."""
    size = " big" if big else ""
    return (f'<div><div class="ring{size}" style="--p:{value:.0f}"><span>{value:.0f}</span></div>'
            + (f'<div class="ringlabel">{label}</div>' if label else "") + "</div>")


def kpi_tiles(counts):
    """The hiring pipeline as 5 coloured tiles (number + stage name)."""
    colours = {"Shortlisted": "#4A90C8", "Interview": "#1F4E79", "On hold": "#E0A100",
               "Rejected": "#5B6573", "Not selected": "#B8C2CE"}   # same colours as the stage badges
    return '<div class="kpis">' + "".join(
        f'<div class="kpi" style="--c:{colours[s]}"><div class="n">{int(counts.get(s, 0))}</div>'
        f'<div class="t">{s}</div></div>' for s in STAGES) + "</div>"


def ai_for(job, i):
    """AI-writing signals of one CV, worked out once and kept in the job (a fast regex, no model)."""
    saved = job.setdefault("ai", {})
    if i not in saved:
        saved[i] = ai_signals(job["texts"][i])
    return saved[i]


def ai_box(result):
    """The AI-writing signals card in the profile: level, the phrases found, and a clear warning."""
    level = result["level"]
    found = "".join(f'<span class="aiphrase">{html.escape(p)}</span>' for p in result["phrases"])
    notes = ("<br>" + html.escape("; ".join(result["notes"]).capitalize() + ".")) if result["notes"] else ""
    return (f'<div class="aibox"><b>AI-writing signals</b> &nbsp;<span class="ailevel ai-{level.lower()}">{level}</span>'
            f'<div class="muted" style="margin-top:6px">{len(result["phrases"])} phrase(s) often produced by AI tools'
            f'{notes}</div>{found}'
            '<div class="muted" style="margin-top:8px;font-size:0.78rem">Information only: it does not change the '
            'score. People use these words too, and using AI to polish a CV is not cheating.</div></div>')


def unzip(files, limit=300):
    """Uploads -> PDFs. A .zip upload is opened and every PDF inside it is used (folders inside are fine)."""
    pdfs = []
    for file in files:
        if not str(file.name).lower().endswith(".zip"):
            pdfs.append(file)                                 # a normal PDF: use as it is
            continue
        with zipfile.ZipFile(file) as archive:
            for member in archive.namelist():
                base = Path(member).name
                if member.lower().endswith(".pdf") and not member.startswith("__MACOSX") and not base.startswith("."):
                    pdf = io.BytesIO(archive.read(member))   # the PDF's bytes, in memory (nothing saved to disk)
                    pdf.name = base                           # extract_text uses .name in messages
                    pdfs.append(pdf)
    if len(pdfs) > limit:                                     # protect the server from a huge upload
        st.warning(f"Only the first {limit} of {len(pdfs)} CVs are used.")
    return pdfs[:limit]


def read_uploads(files):
    """PDF uploads -> (file names, texts). Scanned or broken PDFs are skipped with a warning."""
    names, texts, skipped = [], [], []
    for file in unzip(files):                                 # a ZIP becomes the PDFs inside it
        try:
            texts.append(extract_text(file))
            names.append(file.name)
        except ScannedPDFError as error:                      # image-only PDF
            skipped.append(f"Skipped {error}")
        except Exception:                                     # broken or password-protected PDF
            skipped.append(f"Skipped {file.name}: the PDF couldn't be opened.")
    st.session_state.skipped = skipped                        # shown on the review screen (the page reloads)
    for message in skipped:
        st.warning(message)
    return names, texts


def rank_job(title, jd_text, files, keep):
    """Read, parse and rank the CVs; keep the top `keep` as Shortlisted. Saves everything in the session."""
    nlp, model = load_models()
    names, texts = read_uploads(files)
    if not texts:
        st.error("None of the PDFs could be read. Upload text PDFs, not scans.")
        return False
    facts = [parse_cv(text, nlp) for text in texts]           # skills, degree, years... per CV
    ranked = rank_cvs(jd_text, facts, embed_many(texts, model), model, nlp)   # best first; index = upload position
    low, high = ranked["score"].min(), ranked["score"].max()
    single = len(ranked) == 1                                 # only one CV: nothing to compare with
    if single:
        ranked["fit"] = [match_score(row) for _, row in ranked.iterrows()]          # fixed-scale Match 0-100
    else:
        ranked["fit"] = ((ranked["score"] - low) / ((high - low) or 1) * 100).round()   # 100 = best CV in batch
    ranked["rank"] = range(1, len(ranked) + 1)
    ranked["candidate"] = [facts[i]["name"] or names[i].removesuffix(".pdf") for i in ranked.index]
    st.session_state.job = {"id": history.make_job_id(title),   # the saved file's name, e.g. 2026-12-07_104233_accountant
                            "title": title, "jd": jd_text, "ranked": ranked, "facts": facts,
                            "names": names, "texts": texts, "date": date.today().strftime("%d %b %Y"),
                            "jd_skills": find(nlp(jd_text), "SKILL"), "needed": stated_years(jd_text),
                            "single": single,                 # True -> show "Match" instead of "Fit"
                            "score_label": "Match" if single else "Fit"}
    st.session_state.stage = {i: ("Shortlisted" if r <= keep else "Not selected")   # the app's suggestion;
                              for i, r in zip(ranked.index, ranked["rank"])}       # HR can change every one
    st.session_state.selected = ranked.index[0]               # open the best candidate first
    save_current()                                            # write the new job to the database straight away
    return True


def save_current():
    """Save the open job + HR's decisions in the database. Runs after ranking, every stage change and every send."""
    history.save_job(st.session_state.job, st.session_state.stage,
                     st.session_state.get("sent", set()))     # real emails sent (empty until the first send)


# ---------------- Screen 1: new job ----------------
def setup_screen():
    app_bar()                                                 # top bar, no "New job" button here
    jobs = history.list_jobs()                                # saved jobs -> live numbers in the banner
    stats = [(len(jobs), "jobs screened"),
             (int(jobs["CVs"].sum()) if len(jobs) else 0, "CVs analysed"),
             (int(jobs["Shortlisted"].sum() + jobs["Interview"].sum()) if len(jobs) else 0, "candidates shortlisted"),
             (int(jobs["Interview"].sum()) if len(jobs) else 0, "invited to interview")]
    st.markdown('<div class="hero"><span class="eyebrow">Hiring assistant</span>'
                '<h1>Find the right candidate,<br><span class="gradtext">not just the right keywords.</span></h1>'
                '<p>Paste a job, upload the CVs, and HireLens ranks every candidate by meaning, skills and '
                'experience, and shows the evidence behind every rank. You stay in charge of every decision.</p>'
                '<div class="badges"><span class="hbadge">Understands meaning, not just keywords</span>'
                '<span class="hbadge">Finds skills, degrees and certificates</span>'
                '<span class="hbadge">Flags AI-style writing</span><span class="hbadge">You make every decision</span></div>'
                '<div class="stats">' + "".join(f'<div class="stat"><div class="n gradtext">{n}</div>'
                                                f'<div class="t">{t}</div></div>' for n, t in stats)
                + '</div></div>', unsafe_allow_html=True)    # the big welcome banner with live numbers
    steps = [("Paste the job", "Job title and the full job description."),          # (heading, one line)
             ("Upload CVs", "Text PDFs. Scanned CVs are skipped with a warning."),
             ("Review and decide", "See why each candidate ranks where they do.")]
    for col, (n, (head, text)) in zip(st.columns(3), enumerate(steps, start=1)):    # one card per column
        col.markdown(f'<div class="step"><span class="num">{n}</span><b>{head}</b>'
                     f'<div class="muted">{text}</div></div>', unsafe_allow_html=True)
    with st.container(border=True):
        left, right = st.columns([3, 2], gap="large")
        with left:
            title = st.text_input("Job title", placeholder="Accountant")
            jd_text = st.text_area("Job description", height=220, placeholder="Paste the full job description")
            jd_file = st.file_uploader("Or upload the job description (.txt or .pdf)", type=["txt", "pdf"],
                                       help="Used instead of the text box when you upload a file.")
            if jd_file:                                       # a file wins over the text box
                jd_text = (jd_file.read().decode("utf-8", errors="replace") if jd_file.name.endswith(".txt")
                           else extract_text(jd_file))        # PDF job ad -> text with the same reader as CVs
                st.caption(f"Using {jd_file.name} ({len(jd_text.split())} words).")
        with right:
            files = st.file_uploader("Candidate CVs (PDF, or a ZIP of PDFs)", type=["pdf", "zip"],
                                     accept_multiple_files=True)
            keep = st.number_input("Shortlist the top", min_value=1, max_value=50, value=3,
                                   help="The app suggests this many; you can move anyone later.")
            if st.button("Rank candidates", type="primary", icon=":material/sort:", width="stretch"):
                if not (title.strip() and jd_text.strip() and files):
                    st.error("Add a job title, a job description and at least one CV.")
                else:
                    with st.spinner("Reading and ranking the CVs…"):
                        done = rank_job(title.strip(), jd_text, files, keep)
                    if done:
                        st.rerun()                            # show the review screen
            demos = demo_options()                            # ready-made jobs + CV folders, no copy-paste needed
            if demos:
                st.markdown('<div class="label">Or try a ready-made demo</div>', unsafe_allow_html=True)
                pick = st.selectbox("Demo", list(demos), label_visibility="collapsed")
                if st.button("Run demo", icon=":material/science:", width="stretch"):
                    title_, job_file, folder = demos[pick]
                    pdfs = sorted(folder.glob("*.pdf"))
                    with st.spinner(f"Ranking {len(pdfs)} demo CVs…"):
                        rank_job(title_, job_file.read_text(encoding="utf-8"), pdfs, 3)
                    st.rerun()
    past_section()                                            # saved jobs + candidate search (from the database)


# ---------------- Screen 1, bottom: past jobs and candidate history (from the database) ----------------
def csv_bytes(table):
    """Table -> CSV file contents. utf-8-sig so Excel shows names like 'Yılmaz' correctly."""
    return table.drop(columns=["position"]).to_csv(index=False).encode("utf-8-sig")


def open_job(job_id, position=None):
    """Load a saved job from the database into the session, so the review screen shows it exactly as HR left it."""
    job, stage, sent = history.load_job(job_id)
    st.session_state.job, st.session_state.stage, st.session_state.sent = job, stage, sent
    st.session_state.selected = position if position in stage else job["ranked"].index[0]   # that candidate, or the best
    st.rerun()                                                # show the review screen


def past_section():
    """Two tabs under the form: 'Past jobs' (reopen a job) and 'Candidate history' (search every past candidate)."""
    jobs = history.list_jobs()                                # one row per saved job, newest first
    if jobs.empty:                                            # first time: nothing saved yet, show nothing
        return
    everyone = history.all_candidates()                       # one row per candidate of every job
    key = everyone["email"].fillna(everyone["candidate"])     # same person = same email (or same name if no email)
    everyone["applied"] = key.map(key.value_counts())         # in how many jobs this person appears (ALL dates)

    st.markdown('<div class="welcome">Past jobs and candidates</div>', unsafe_allow_html=True)
    # Search by date: the job id starts with the ranking date (2026-12-07_104233_...), so no new column is needed.
    jobs["day"] = pd.to_datetime(jobs["job_id"].str[:10]).dt.date
    everyone["day"] = pd.to_datetime(everyone["job_id"].str[:10]).dt.date
    first, last = jobs["day"].min(), max(jobs["day"].max(), date.today())   # oldest saved job ... today
    period = st.date_input("Ranked between", value=(first, last), min_value=first, max_value=last,
                           format="DD/MM/YYYY", key="period",
                           help="Pick a start and an end date. Pick the same day twice for one day.")
    start, end = (period[0], period[-1]) if period else (first, last)   # while HR has picked only one date so far
    jobs = jobs[(jobs["day"] >= start) & (jobs["day"] <= end)]           # keep jobs ranked in the period
    everyone = everyone[(everyone["day"] >= start) & (everyone["day"] <= end)]   # and their candidates
    everyone = everyone.drop(columns=["day"])                 # not needed in the tables or the CSV
    jobs_tab, people_tab = st.tabs(["Past jobs", "Candidate history"])
    with jobs_tab:
        event = st.dataframe(jobs, hide_index=True, width="stretch", key="pastjobs",
                             on_select="rerun", selection_mode="single-row",   # click a row to choose a job
                             column_order=["Job", "Ranked", "CVs", "Shortlisted", "Interview", "Rejected"])
        rows = [r for r in event.selection.rows if r < len(jobs)]   # [] until HR clicks a row (ignore stale clicks)
        left, right = st.columns(2)
        if left.button("Open job", type="primary", icon=":material/folder_open:", disabled=not rows, width="stretch"):
            open_job(jobs["job_id"].iloc[rows[0]])
        right.download_button("Download these candidates (CSV)", csv_bytes(everyone.drop(columns=["applied"])),
                              file_name=f"hirelens_all_candidates_{date.today():%Y-%m-%d}.csv", mime="text/csv",
                              icon=":material/download:", width="stretch")
        st.caption("Click a job, then Open job. Saved on this computer or server only; it contains personal data.")
    with people_tab:
        query = st.text_input("Search candidates", placeholder="Name, email, phone, skill or job title")
        found = everyone
        if query.strip():                                     # keep rows where the words appear anywhere
            text = (everyone[["candidate", "email", "phone", "job_title", "all_skills"]]
                    .fillna("").agg(" ".join, axis=1).str.lower())   # one lower-case text per candidate
            found = everyone[text.str.contains(query.strip().lower(), regex=False)]
        view = found.rename(columns={"candidate": "Candidate", "job_title": "Job", "date_ranked": "Ranked",
                                     "fit": "Fit", "stage": "Stage", "emailed": "Emails sent",
                                     "email": "Email", "applied": "Jobs applied"})
        event = st.dataframe(view, hide_index=True, width="stretch", key="history",
                             on_select="rerun", selection_mode="single-row",
                             column_order=["Candidate", "Job", "Ranked", "Fit", "Stage", "Emails sent",
                                           "Email", "Jobs applied"],
                             column_config={"Fit": st.column_config.ProgressColumn(min_value=0, max_value=100,
                                                                                   format="%d", width=110)})
        rows = [r for r in event.selection.rows if r < len(found)]
        st.caption(f"{len(found)} of {len(everyone)} candidates in this period. Click a row to open that candidate in their job.")
        if st.button("Open this candidate", icon=":material/person_search:", disabled=not rows):
            pick = found.iloc[rows[0]]                        # the clicked candidate
            open_job(pick["job_id"], int(pick["position"]))   # open their job with their profile showing


# ---------------- Screen 2: review candidates ----------------
def candidate_table(job):
    """Left side: the ranked list with filters. Returns the candidate HR clicked (or the last one)."""
    ranked, facts = job["ranked"], job["facts"]
    with st.expander("Filters", icon=":material/filter_list:"):
        stages = st.multiselect("Stage", STAGES, default=STAGES)
        min_years = st.slider("Minimum years of experience", 0, 20, 0)
        must = st.multiselect("Must have these skills", job["jd_skills"])
    keep = [i for i in ranked.index
            if st.session_state.stage[i] in stages
            and (facts[i]["years_experience"] or 0) >= min_years
            and set(must) <= set(facts[i]["skills"])]
    view = pd.DataFrame({
        "#": ranked.loc[keep, "rank"],
        "Candidate": [shown(job, i) for i in keep],          # "Candidate #n" in blind screening
        "Fit": ranked.loc[keep, "fit"],
        "Stage": [st.session_state.stage[i] for i in keep],
        "AI signals": [ai_for(job, i)["level"] for i in keep],   # Low / Some / Many (information only)
    }, index=keep)                                            # few columns = no sideways scrolling
    event = st.dataframe(view, hide_index=True, width="stretch", height=min(560, 38 + 35 * len(view)),
                         on_select="rerun", selection_mode="single-row", key="table",
                         column_config={
                             "#": st.column_config.NumberColumn(width=40),
                             "Candidate": st.column_config.TextColumn(width="medium"),
                             "Fit": st.column_config.ProgressColumn(job.get("score_label", "Fit"), min_value=0, max_value=100, format="%d",
                                                                    width=110),
                             "Stage": st.column_config.TextColumn(width=110),
                             "AI signals": st.column_config.TextColumn("AI", width=60,
                                                                       help="AI-writing signals: information only"),
                         })
    st.caption(f"{len(view)} of {len(ranked)} candidates shown. Click a row to open the profile.")
    if event.selection.rows:                                  # HR clicked a row
        st.session_state.selected = view.index[event.selection.rows[0]]
    return st.session_state.selected


def set_stage(i, stage):
    """Runs when HR clicks Invite / Shortlist / Hold / Reject: change the stage and SAY so in a pop-up."""
    st.session_state.stage[i] = stage
    save_current()                                            # HR's decision is kept even after closing the app
    name = shown(st.session_state.job, i)
    extra = " Send the invitation from the Decisions tab." if stage == "Interview" else ""   # Invite != email
    st.toast(f"{name} moved to {stage}.{extra}", icon=":material/check_circle:")   # small message, bottom right


def hidden_fact(label):
    """A fact-sheet row in blind screening: the value is hidden on purpose (not 'not found')."""
    return (f'<div class="fact"><span class="muted">{label}</span>'
            f'<span>— <span class="tag notfound">hidden</span></span></div>')


def save_note(i, key):
    """Runs when HR leaves the notes box: keep the note in the job and in the database."""
    text = st.session_state[key].strip()
    notes = st.session_state.job.setdefault("notes", {})      # {candidate position: note}
    if text:
        notes[i] = text
    else:
        notes.pop(i, None)                                    # empty box = no note
    save_current()
    st.toast(f"Note saved for {shown(st.session_state.job, i)}.", icon=":material/edit_note:")


def bulk_move(ids, stage):
    """Move many candidates at once (e.g. everyone 'Not selected' -> 'Rejected')."""
    for i in ids:
        st.session_state.stage[i] = stage
    save_current()
    st.toast(f"{len(ids)} candidate(s) moved to {stage}.", icon=":material/done_all:")


def bulk_actions(job):
    """Under the table: pick a group by stage and move all of them in one click."""
    with st.expander("Update many candidates at once", icon=":material/group:"):
        left, right = st.columns(2)
        source = left.selectbox("All candidates who are", STAGES, index=STAGES.index("Not selected"), key="bulk_from")
        target = right.selectbox("Change their status to", STAGES, index=STAGES.index("Rejected"), key="bulk_to")
        ids = [i for i in job["ranked"].index if st.session_state.stage[i] == source]
        st.button(f"Change {len(ids)} candidate(s) to {target}", icon=":material/arrow_forward:", width="stretch",
                  disabled=not ids or source == target, on_click=bulk_move, args=(ids, target))
        st.caption("No email is sent. Rejection emails go out from the Decisions tab.")


def report_pdf(job):
    """The one-page PDF for the hiring manager: the job, the pipeline, and every Shortlisted / Interview
    candidate with score, skills, experience, degree, missing skills and HR's notes."""
    ranked, facts, stage = job["ranked"], job["facts"], st.session_state.stage
    label = job.get("score_label", "Fit")
    rows = [{"rank": int(r["rank"]), "name": shown(job, i), "fit": float(r["fit"]),
             "skills": f"{len(r['matched_skills'])}/{len(job['jd_skills'])}",
             "experience": "unknown" if facts[i]["years_experience"] is None else duration(facts[i]["years_experience"]),
             "degree": facts[i]["highest_degree"] or "-", "stage": stage[i], "missing": r["missing_skills"],
             "notes": job.get("notes", {}).get(i, "")}
            for i, r in ranked.iterrows() if stage[i] in ("Interview", "Shortlisted")]   # already best first
    meta = (f"{len(ranked)} CVs  |  Ranked {job['date']}  |  "
            + (f"Needs {job['needed']} years" if job["needed"] else "No years stated"))
    note = (f"{label}: " + ("0-100 on a fixed scale (one CV only)." if job.get("single")
                            else "100 = the best CV in this batch.")
            + " The ranking is a guide from HireLens; HR made every decision. AI-writing signals are not part of "
              "any score." + (" Blind screening was on: names are hidden." if st.session_state.get("blind") else ""))
    return shortlist_pdf(job["title"], meta, job["jd_skills"], pd.Series(stage).value_counts().to_dict(), rows, note)


def profile(job, i):
    """Right side: everything HR needs to decide about ONE candidate, with the proof from the CV."""
    row, f = job["ranked"].loc[i], job["facts"][i]
    nlp, _ = load_models()
    with st.container(border=True):
        stage = st.session_state.stage[i]
        if job.get("single"):                                 # one CV: absolute Match + verdict
            score = ring(row["fit"], f"Match · {verdict(row['fit'])}", big=True)   # fixed scale, 70+ strong
        else:
            score = ring(row["fit"], "Fit in this batch", big=True)   # 100 = best CV for this job in this batch
        blind = st.session_state.get("blind")
        badge = f"#{int(row['rank'])}" if blind else initials(row["candidate"])   # no initials in blind mode
        file_name = "CV file hidden" if blind else job["names"][i]
        st.markdown(f'<div class="phead"><div class="avatar big">{badge}</div>'
                    f'<div class="who"><h3>{html.escape(shown(job, i))}</h3>'
                    f'<span class="muted">{html.escape(file_name)}</span> &nbsp;'
                    f'<span class="stagebadge s-{stage.split()[0].lower()}">{stage}</span></div>{score}</div>',
                    unsafe_allow_html=True)                   # avatar, name, file, stage badge, score ring

        st.markdown(f'<div class="why"><b>Why this rank</b><br>{why_sentence(row, f, job)}</div>',
                    unsafe_allow_html=True)

        left, right = st.columns(2, gap="large")
        fit = row["experience_fit"]                           # None when the CV has no usable dates
        left.markdown('<div class="label">What the score is based on</div>'
                      + bar("Fits the job description", (meaning_scaled(row["sbert"]) if job.get("single")   # fixed scale
                                              else row["sbert"]) * 100)  # SBERT similarity
                      + bar("Has the job's skills", row["skills"] * 100)          # share of the job's skills
                      + bar("Has the years needed", None if pd.isna(fit) else fit * 100)   # years vs needed
                      + '<div class="muted" style="font-size:0.78rem">Fitting the job description counts most '
                        '(60%), then skills (30%), then experience (10%).</div>',
                      unsafe_allow_html=True)
        years = None if f["years_experience"] is None else duration(f["years_experience"])
        right.markdown('<div class="label">Facts found in the CV</div>'
                       + ("".join(hidden_fact(label) for label in ("Name", "Email", "Phone")) if blind
                          else fact("Name", f["name"]) + fact("Email", f["email"]) + fact("Phone", f["phone"]))
                       + fact("Degree", f["highest_degree"])
                       + fact("Certifications", ", ".join(f["certifications"]))
                       + fact("Experience", years),
                       unsafe_allow_html=True)

        st.markdown('<div class="label">Matched skills</div>' + chips(row["matched_skills"], "ok")
                    + '<div class="label">Missing skills</div>' + chips(row["missing_skills"], "miss"),
                    unsafe_allow_html=True)

        saved = job.setdefault("evidence", {})                # evidence lines already worked out, per candidate
        if i not in saved:                                    # first time this profile opens: run spaCy once
            saved[i] = evidence(job["texts"][i], row["matched_skills"], nlp)
        proof = saved[i]                                      # every later click reuses it (saves ~0.18 s)
        if proof:
            st.markdown('<div class="label">Evidence from the CV</div>'
                        + "".join(f'<div class="quote">{line}</div>' for line in proof),   # already HTML-safe
                        unsafe_allow_html=True)

        other = [s for s in f["skills"] if s not in job["jd_skills"]]   # skills the job did not ask for
        st.markdown('<div class="label">Other skills</div>' + chips(other, "other"), unsafe_allow_html=True)
        st.markdown(ai_box(ai_for(job, i)), unsafe_allow_html=True)   # AI-writing signals (information only)

        st.divider()
        b1, b2 = st.columns(2)                                # HR's decision buttons, 2 rows of 2
        b3, b4 = st.columns(2)                                # (4 in one row got squeezed to "I..", "S..")
        b1.button("Invite", type="primary", help="Move to Interview: an invitation email can be sent", icon=":material/event:", width="stretch",
                  on_click=set_stage, args=(i, "Interview"))
        b2.button("Shortlist", icon=":material/star:", width="stretch", on_click=set_stage, args=(i, "Shortlisted"))
        b3.button("Hold", icon=":material/pause:", width="stretch", on_click=set_stage, args=(i, "On hold"))
        b4.button("Reject", icon=":material/close:", width="stretch", on_click=set_stage, args=(i, "Rejected"))
        key = f"note_{job['id']}_{i}"                         # one note box per candidate per job
        st.text_area("Your notes", value=job.get("notes", {}).get(i, ""), key=key, height=90,
                     placeholder="e.g. Good phone call. Ask about IFRS and the ACCA papers.",
                     on_change=save_note, args=(i, key),     # saved when HR clicks outside the box
                     help="Saved in the database and printed in the PDF shortlist report.")

    if blind:                                                 # the CV text contains the name and contacts
        st.caption("Full CV text is hidden in blind screening.")
    else:
        with st.expander("Full CV text", icon=":material/description:"):
            st.text(job["texts"][i])


def slot_text(start, minutes):
    """One interview slot as text, e.g. "Mon 07 Dec 2026, 10:00-10:45"."""
    end = start + timedelta(minutes=minutes)                  # when the interview finishes
    return f"{start:%a %d %b %Y}, {start:%H:%M}-{end:%H:%M}"


@st.fragment                                                  # clicks/typing in this tab redraw ONLY this tab
def decisions_tab(job):
    """Tab 2: HR chooses who gets an interview invitation and who gets a rejection, and sets the
    interview details. NOTHING is sent here: emails are written and sent in the next piece."""
    ranked, facts, stage = job["ranked"], job["facts"], st.session_state.stage
    st.markdown('<p class="muted">Tick who to invite. Everyone else goes to the rejection list, except '
                'candidates "On hold" (they get no email yet). No email is sent from this tab.</p>',
                unsafe_allow_html=True)
    table = pd.DataFrame({                                    # one row per candidate, best first
        "#": ranked["rank"],
        "Candidate": ranked["candidate"],
        "Fit": ranked["fit"],
        "Stage": [stage[i] for i in ranked.index],
        "Email": [facts[i]["email"] or "not found" for i in ranked.index],   # needed to send anything
        "Invite": [stage[i] in ("Shortlisted", "Interview") for i in ranked.index],   # app's suggestion
    }, index=ranked.index)
    edited = st.data_editor(table, key="decisions", hide_index=True, width="stretch",
                            disabled=["#", "Candidate", "Fit", "Stage", "Email"],   # only "Invite" can change
                            column_config={
                                "#": st.column_config.NumberColumn(width=40),
                                "Fit": st.column_config.ProgressColumn(job.get("score_label", "Fit"), min_value=0, max_value=100,
                                                                       format="%d", width=110),
                                "Invite": st.column_config.CheckboxColumn(help="Ticked = interview invitation"),
                            })
    invite = [i for i in edited.index if edited.at[i, "Invite"]]                     # ticked
    hold = [i for i in edited.index if not edited.at[i, "Invite"] and stage[i] == "On hold"]
    reject = [i for i in edited.index if not edited.at[i, "Invite"] and stage[i] != "On hold"]

    names = lambda ids: [ranked.at[i, "candidate"] for i in ids]                     # row ids -> names
    a, b, c = st.columns(3)                                   # the three lists, side by side
    a.markdown(f'<div class="label">Invite to interview ({len(invite)})</div>' + chips(names(invite), "ok"),
               unsafe_allow_html=True)
    b.markdown(f'<div class="label">Send rejection ({len(reject)})</div>' + chips(names(reject), "miss"),
               unsafe_allow_html=True)
    c.markdown(f'<div class="label">On hold, no email yet ({len(hold)})</div>' + chips(names(hold), "other"),
               unsafe_allow_html=True)

    with st.container(border=True):                           # details that go into the invitation
        st.markdown('<div class="label">Interview details</div>', unsafe_allow_html=True)
        left, middle, right = st.columns(3)
        minutes = left.selectbox("Length", [30, 45, 60, 90], index=1, key="length",
                                 format_func=lambda m: f"{m} minutes")
        mode = middle.radio("Format", ["In person", "Online"], horizontal=True, key="mode")
        place = right.text_input("Address" if mode == "In person" else "Meeting link", key="place",
                                 placeholder="KG 7 Ave, Kigali" if mode == "In person" else "https://meet...")
        hr_name = left.text_input("Your name (signs the emails)", key="hr_name")
        count = middle.radio("Time slots to offer", [1, 2, 3], horizontal=True, key="slot_count",
                             help="The candidate replies with the slot that suits them.")
        workdays = [d for d in (date.today() + timedelta(days=n) for n in range(1, 10))
                    if d.weekday() < 5]                       # next Mon-Fri days, used as default dates
        slots = []                                            # the chosen interview start times
        for k in range(count):                                # one row (date + time) per slot
            day_col, time_col = st.columns(2)
            day = day_col.date_input(f"Slot {k + 1}: date", value=workdays[k],
                                     key=f"day{k}", format="DD/MM/YYYY")
            start = time_col.time_input(f"Slot {k + 1}: time", value=time(10, 0), step=900, key=f"time{k}")
            slots.append(datetime.combine(day, start))       # date + time -> one moment

    problems = []                                             # everything that must be fixed before sending
    if not invite:
        problems.append("No one is ticked for an interview.")
    if not place.strip():
        problems.append("Add the interview address or meeting link.")
    if not hr_name.strip():
        problems.append("Add your name, so the emails are signed.")
    if any(s < datetime.now() for s in slots):
        problems.append("A time slot is in the past.")
    if len(set(slots)) < len(slots):
        problems.append("Two time slots are the same.")

    st.session_state.plan = {"invite": invite, "reject": reject, "minutes": minutes, "mode": mode,
                             "place": place.strip(), "hr_name": hr_name.strip(), "slots": sorted(slots),
                             "ready": not problems}           # kept for the email step (piece 3)
    st.markdown('<div class="label">Slots offered</div>'
                + "".join(f'<span class="pill">{slot_text(s, minutes)}</span>' for s in sorted(slots)),
                unsafe_allow_html=True)
    for problem in problems:
        st.warning(problem, icon=":material/info:")
    if not problems:
        st.success(f"Ready: {len(invite)} invitation(s) and {len(reject)} rejection(s).", icon=":material/check:")
        emails_section(job)                                   # write, preview and send (only when ready)


def email_login():
    """Gmail address + app password from .streamlit/secrets.toml (never written in the code)."""
    try:
        return st.secrets["email"]["address"], st.secrets["email"]["app_password"]
    except Exception:                                         # no secrets file, or keys missing
        return None, None


def write_email(job, plan, i, kind):
    """(subject, body) for candidate i, from the templates HR can edit. kind = "invite" or "reject"."""
    place_word = "Address" if plan["mode"] == "In person" else "Meeting link"
    values = {"name": job["facts"][i]["name"] or "Candidate",          # "Dear Candidate" if no name found
              "job_title": job["title"], "hr_name": plan["hr_name"],
              "slots": "\n".join(f"  - {slot_text(s, plan['minutes'])}" for s in plan["slots"]),
              "details": f"Length: {plan['minutes']} minutes\n{place_word}: {plan['place']}"}
    return (emailer.fill(st.session_state[f"{kind}_subject"], values),
            emailer.fill(st.session_state[f"{kind}_body"], values))


def send_emails(job, plan, todo, test, sender, password):
    """Runs when HR clicks Send. In Test mode every email goes to HR's own inbox and stages don't change."""
    messages = []
    for i, kind, address in todo:
        subject, body = write_email(job, plan, i, kind)
        if test:                                              # show who it WOULD have gone to
            subject = f"[TEST for {address or 'no email found'}] {subject}"
        ics = (emailer.make_ics(plan["slots"][0], plan["minutes"], f"Interview: {job['title']}", plan["place"])
               if kind == "invite" else None)                 # calendar file only for invitations
        messages.append(((i, kind), emailer.build_message(sender, sender if test else address, subject, body, ics)))
    st.session_state.email_error = None
    try:
        log = emailer.send_all(messages, sender, password)
    except Exception as error:                                # wrong app password, no internet...
        st.session_state.email_error = f"Could not send through Gmail: {error}"
        return
    st.session_state.email_log = [{"Candidate": job["ranked"].at[i, "candidate"],
                                   "Email": "Invitation" if kind == "invite" else "Rejection",
                                   "Sent to": sender if test else address,
                                   "Result": "sent" if ok else f"failed: {error}"}
                                  for ((i, kind), ok, error), (_, _, address) in zip(log, todo)]
    if not test:                                              # real emails: move the candidates on
        for (i, kind), ok, _ in log:
            if ok:
                st.session_state.stage[i] = "Interview" if kind == "invite" else "Rejected"
                st.session_state.sent.add((i, kind))          # never email the same person twice
                st.session_state.stages_changed = True        # the counts at the top must be redrawn
    save_current()                                            # keep the new stages + who was emailed + the log
    st.session_state.confirm_send = False                     # untick the confirmation box again


def emails_section(job):
    """Edit templates, see who has no email address, preview each email, then send after confirming."""
    plan, facts = st.session_state.plan, job["facts"]
    sender, password = email_login()
    st.markdown('<div class="label">Emails</div>', unsafe_allow_html=True)
    test = st.toggle("Test mode: every email goes to my own inbox, not to the candidates", value=True,
                     key="test_mode")
    with st.expander("Edit the email templates", icon=":material/edit:"):
        st.caption("Filled in per candidate: {name} {job_title} {slots} {details} {hr_name}")
        for kind, word in (("invite", "Invitation"), ("reject", "Rejection")):
            st.text_input(f"{word} subject", value=emailer.SUBJECTS[kind], key=f"{kind}_subject")
            st.text_area(f"{word} text", value=emailer.BODIES[kind], height=250, key=f"{kind}_body")

    sent = st.session_state.setdefault("sent", set())         # (candidate, kind) already emailed for real
    todo, manual = [], []                                     # emails to send / people to contact by phone
    for kind, ids in (("invite", plan["invite"]), ("reject", plan["reject"])):
        for i in ids:
            if (i, kind) in sent:
                continue
            if facts[i]["email"] or test:                     # Test mode: send even without an address
                todo.append((i, kind, facts[i]["email"]))
            else:
                manual.append(job["ranked"].at[i, "candidate"])
    if manual:
        st.markdown('<div class="label">Contact manually (no email address in the CV)</div>'
                    + chips(manual, "other"), unsafe_allow_html=True)

    if todo:
        pick = st.selectbox("Preview the email for", range(len(todo)), key="preview",
                            format_func=lambda n: f"{job['ranked'].at[todo[n][0], 'candidate']} "
                                                  f"({'invitation' if todo[n][1] == 'invite' else 'rejection'})")
        i, kind, address = todo[min(pick, len(todo) - 1)]
        subject, body = write_email(job, plan, i, kind)
        to = (sender or "your Gmail (not set up yet)") if test else address
        st.markdown(f'<div class="mail"><b>To:</b> {html.escape(to)}<br><b>Subject:</b> {html.escape(subject)}'
                    f'<hr style="margin:8px 0">{html.escape(body).replace(chr(10), "<br>")}'   # chr(10) = new line
                    + ('<br><br><span class="tag found">attached: interview.ics</span>' if kind == "invite" else "")
                    + '</div>', unsafe_allow_html=True)
        if not sender:
            st.info("Sending is off: add your Gmail address and app password to .streamlit/secrets.toml "
                    "(copy .streamlit/secrets.example.toml).", icon=":material/key:")
        where = "to my own inbox (test)" if test else "REAL emails to the candidates"
        confirm = st.checkbox(f"I have read the emails. Send {len(todo)} email(s) {where}.", key="confirm_send")
        st.button(f"Send {len(todo)} email(s)", type="primary", icon=":material/send:",
                  disabled=not (confirm and sender), on_click=send_emails,
                  args=(job, plan, todo, test, sender, password))
    else:
        st.info("No emails left to send.", icon=":material/done_all:")
    if st.session_state.pop("stages_changed", False):         # real emails moved people to Interview/Rejected:
        st.rerun(scope="app")                                 # redraw the WHOLE page once, so the counts update
    if st.session_state.get("email_error"):
        st.error(st.session_state.email_error)
    if st.session_state.get("email_log"):
        st.dataframe(pd.DataFrame(st.session_state.email_log), hide_index=True, width="stretch")


def insights_tab(job):
    """Tab 2: the whole candidate pool at a glance (no new model: only counts of facts we already have)."""
    ranked, facts = job["ranked"], job["facts"]
    n = len(ranked)
    years = [facts[i]["years_experience"] for i in ranked.index if facts[i]["years_experience"] is not None]
    degree = sum(1 for i in ranked.index if facts[i]["highest_degree"])            # CVs with any degree
    ai = pd.Series([ai_for(job, i)["level"] for i in ranked.index]).value_counts()   # Low / Some / Many
    tiles = [(f"{ranked['fit'].mean():.0f}", f"average {job.get('score_label', 'Fit').lower()}"),
             (duration(pd.Series(years).median()) if years else "unknown", "median experience"),
             (f"{degree} of {n}", "have a degree"),
             (f"{ranked['skills'].mean() * 100:.0f}%", "of job skills, on average")]
    st.markdown('<div class="igrid">' + "".join(
        f'<div class="icard"><div class="n gradtext">{v}</div>'
        f'<div class="t">{t}</div></div>' for k, (v, t) in enumerate(tiles)) + "</div>", unsafe_allow_html=True)

    left, right = st.columns(2, gap="large")
    with left, st.container(border=True):                     # how the scores are spread (5 bands of 20)
        bands = pd.cut(ranked["fit"], [-1, 20, 40, 60, 80, 100], labels=["0-20", "21-40", "41-60", "61-80", "81-100"])
        counts = bands.value_counts().sort_index()
        top = max(counts.max(), 1)                            # tallest bar = 100% height
        st.markdown(f'<div class="label">{job.get("score_label", "Fit")} distribution</div><div class="hist">'
                    + "".join(f'<div class="hcol"><span class="c">{c}</span><div class="hbar" '
                              f'style="height:{c / top * 100:.0f}%"></div></div>'
                              for k, c in enumerate(counts))
                    + '</div><div class="hlabels">' + "".join(f"<span>{b}</span>" for b in counts.index) + "</div>",
                    unsafe_allow_html=True)
        st.markdown('<div class="label">AI-writing signals in this pool</div>'
                    + bar("Low", ai.get("Low", 0) / n * 100) + bar("Some", ai.get("Some", 0) / n * 100)
                    + bar("Many", ai.get("Many", 0) / n * 100)
                    + '<div class="muted" style="font-size:0.78rem">Information only: not part of any score.</div>',
                    unsafe_allow_html=True)
    with right, st.container(border=True):                    # which job skills the pool really has
        rows = sorted(((s, sum(s in facts[i]["skills"] for i in ranked.index)) for s in job["jd_skills"]),
                      key=lambda pair: -pair[1])              # most common skill first
        if rows:
            st.markdown('<div class="label">Skill coverage: how many candidates have each job skill</div>'
                        + "".join(bar(html.escape(s) + ('<span class="rare">rare</span>' if c <= n * 0.2 else ""),
                                      c / n * 100) for s, c in rows)
                        + '<div class="muted" style="font-size:0.78rem">"Rare" = 1 in 5 candidates or fewer: '
                          'a hard-to-find skill, worth asking about in the interview.</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<div class="muted">The job description lists no skills from our skill list.</div>',
                        unsafe_allow_html=True)


def review_screen():
    job = st.session_state.job
    app_bar(new_job=True)                                     # blue band with the "New job" button
    pills = [f"{len(job['ranked'])} CVs", f"Ranked {job['date']}",                  # small facts about the job
             f"Needs {job['needed']} years" if job["needed"] else "No years stated"]
    st.markdown(f'<div class="hero jobhero">'
                f'<span class="eyebrow">Open position</span><h1>{html.escape(job["title"])}</h1>'
                + "".join(f'<span class="pill">{p}</span>' for p in pills)
                + '<div class="label" style="color:rgba(255,255,255,0.8)">Job skills</div><div class="skills">'
                + chips(job["jd_skills"], "other") + '</div></div>',
                unsafe_allow_html=True)                       # the job as a blue hero card

    st.toggle("Blind screening: hide names, contact details and the CV file, so you judge skills first",
              key="blind", help="Names come back when you switch it off. The Decisions tab always shows names, "
                                "because the emails need them.")
    for message in st.session_state.pop("skipped", []):       # scanned/broken PDFs, shown once after ranking
        st.warning(message, icon=":material/warning:")
    counts = pd.Series(st.session_state.stage).value_counts()
    st.markdown(kpi_tiles(counts), unsafe_allow_html=True)    # the hiring pipeline as 5 tiles

    ranked = job["ranked"]                                    # the top 3 as cards (2+ CVs only)
    if len(ranked) > 1:
        label = job.get("score_label", "Fit")
        cards = "".join(
            f'<div class="pcard{" first" if r["rank"] == 1 else ""}">'
            f'<div class="avatar">{"#" + str(int(r["rank"])) if st.session_state.get("blind") else initials(r["candidate"])}</div><div class="who">'
            f'<span class="place">{["", "Top match", "Runner-up", "Third"][int(r["rank"])]}</span>'
            f'<b>{html.escape(shown(job, i))}</b>'
            f'<span class="muted">{len(r["matched_skills"])} of {len(job["jd_skills"])} job skills</span></div>'
            f'{ring(r["fit"], label)}</div>' for i, r in ranked.head(3).iterrows())
        st.markdown(f'<div class="podium">{cards}</div>', unsafe_allow_html=True)

    candidates_tab, insight_tab, decision_tab = st.tabs(["Candidates", "Insights", "Decisions"])   # review, understand, decide
    with insight_tab:
        insights_tab(job)
    with candidates_tab:
        left, right = st.columns([5, 7], gap="large")
        with left:
            selected = candidate_table(job)
            bulk_actions(job)                                 # move a whole group in one click
            d1, d2 = st.columns(2)
            d1.download_button("Shortlist report (PDF)", report_pdf(job), file_name=f"shortlist_{job['id']}.pdf",
                               mime="application/pdf", icon=":material/picture_as_pdf:", width="stretch",
                               type="primary")
            d2.download_button("Candidates (CSV)", csv_bytes(history.all_candidates(job["id"])),
                               file_name=f"hirelens_{job['id']}.csv", mime="text/csv",   # this job only
                               icon=":material/download:", width="stretch")
        with right:
            profile(job, selected)
    with decision_tab:
        decisions_tab(job)


if "job" in st.session_state:
    review_screen()
else:
    setup_screen()
st.markdown(f'<div class="footer"><b>{APP_NAME}</b> · AI-assisted CV screening · every decision stays with HR</div>',
            unsafe_allow_html=True)
