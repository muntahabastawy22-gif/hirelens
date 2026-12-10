"""One-page shortlist report as a PDF, for the hiring manager. Written by hand: no extra package.

A PDF file is mostly plain text: a few numbered "objects" (catalog, page, fonts) and one "content stream"
with drawing commands such as  "BT /F1 10 Tf 40 700 Td (Amina Uwase) Tj ET"  = write this text at x=40, y=700.
x and y are in points (1/72 inch), measured from the BOTTOM-LEFT corner. A4 = 595 x 842 points.
We only use the 2 fonts every PDF reader already has (Helvetica and Helvetica-Bold), so nothing is embedded.
"""
from datetime import date                                     # "generated on" date

W, H = 595, 842                                               # A4 page size in points
NAVY, BLUE, TEXT, GREY, LIGHT = "#0B1A3A", "#4F8BFF", "#1B1F24", "#5B6573", "#EEF2F8"
STAGE_COLOURS = {"Shortlisted": "#4A90C8", "Interview": "#1F4E79", "On hold": "#E0A100",
                 "Rejected": "#5B6573", "Not selected": "#B8C2CE"}   # same colours as the app


def esc(text):
    """Make text safe inside a PDF string: only Windows-1252 letters, and \\ ( ) escaped."""
    text = str(text).encode("cp1252", "replace").decode("cp1252")   # letters the 2 fonts can't draw -> "?"
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def rgb(colour):
    """'#4F8BFF' -> '0.310 0.545 1.000' (PDF colours are 0..1)."""
    return " ".join(f"{int(colour[k:k + 2], 16) / 255:.3f}" for k in (1, 3, 5))


def clip(text, width, size):
    """Cut text that would not fit in `width` points (Helvetica letters are about half the font size wide)."""
    room = int(width / (size * 0.5))                          # about how many letters fit
    text = str(text)
    return text if len(text) <= room else text[:room - 3].rstrip() + "..."


def wrap(text, width, size, max_lines=2):
    """Split text into lines that fit `width` points; at most max_lines (the last one cut with ...)."""
    room, lines, line = int(width / (size * 0.5)), [], ""
    for word in str(text).split():
        if len(line) + len(word) + 1 > room and line:         # this word does not fit: start a new line
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    if len(lines) > max_lines:                                # too long: keep max_lines, cut the last one
        lines = lines[:max_lines - 1] + [clip(" ".join(lines[max_lines - 1:]), width, size)]
    return lines


class Page:
    """Collects drawing commands for ONE page, then turns them into PDF bytes."""

    def __init__(self):
        self.ops = []                                         # the content stream, one command per line

    def rect(self, x, y, w, h, colour):
        self.ops.append(f"{rgb(colour)} rg {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f")   # filled rectangle

    def line(self, x1, y1, x2, y2, colour="#D5DCE6"):
        self.ops.append(f"{rgb(colour)} RG 0.6 w {x1:.1f} {y1:.1f} m {x2:.1f} {y2:.1f} l S")   # thin line

    def text(self, x, y, words, size=10, bold=False, colour=TEXT):
        font = "F2" if bold else "F1"                         # F1 = Helvetica, F2 = Helvetica-Bold
        self.ops.append(f"BT {rgb(colour)} rg /{font} {size} Tf {x:.1f} {y:.1f} Td ({esc(words)}) Tj ET")

    def pdf(self):
        """The finished file: header, 6 objects, the table of where each object starts (xref), trailer."""
        stream = "\n".join(self.ops).encode("cp1252", "replace")
        objects = [b"<< /Type /Catalog /Pages 2 0 R >>",                                  # 1: the document
                   b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",                          # 2: list of pages
                   (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] "              # 3: our one page
                    "/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>").encode(),
                   b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",       # 4
                   b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",  # 5
                   f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"]          # 6
        out, starts = bytearray(b"%PDF-1.4\n"), []
        for number, body in enumerate(objects, start=1):
            starts.append(len(out))                           # byte position of this object (for the xref)
            out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        out += "".join(f"{s:010d} 00000 n \n" for s in starts).encode()   # each line exactly 20 bytes
        out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


def shortlist_pdf(title, meta, skills, counts, rows, note=""):
    """Build the one-page report.
    title  = job title;  meta = short line under it;  skills = the job's skills;  counts = {stage: number}
    rows   = candidates to list, best first: dicts with rank, name, fit, skills, experience, degree, stage,
             missing, notes.  note = small line at the bottom."""
    p = Page()
    p.rect(0, H - 86, W, 86, NAVY)                            # dark header band
    p.rect(0, H - 90, W, 4, BLUE)                             # thin blue line under it
    p.text(40, H - 40, "HireLens", 18, True, "#FFFFFF")
    p.text(40, H - 60, "Shortlist report", 10, False, "#9FB4D6")
    p.text(W - 175, H - 40, f"Generated {date.today():%d %b %Y}", 9, False, "#9FB4D6")

    y = H - 125
    p.text(40, y, clip(title, 515, 18), 18, True)             # the job
    p.text(40, y - 18, clip(meta, 515, 9), 9, False, GREY)
    y -= 38
    for k, line in enumerate(wrap("Job skills: " + (", ".join(skills) or "none from our list"), 515, 9)):
        p.text(40, y - 12 * k, line, 9)

    y -= 64                                                   # 5 pipeline boxes (room for 2 skill lines)
    for k, (stage, colour) in enumerate(STAGE_COLOURS.items()):
        x = 40 + k * 104
        p.rect(x, y, 96, 36, LIGHT)
        p.rect(x, y + 33, 96, 3, colour)                      # coloured top edge, like the app's tiles
        p.text(x + 8, y + 14, str(counts.get(stage, 0)), 14, True)
        p.text(x + 30, y + 16, stage, 8, False, GREY)

    y -= 34
    p.text(40, y, f"Shortlisted and interview candidates ({len(rows)})", 11, True)
    y -= 22
    columns = [("#", 40), ("Candidate", 60), ("Fit", 228), ("Skills", 272), ("Experience", 316),
               ("Degree", 402), ("Stage", 478)]               # (heading, x position)
    p.rect(36, y - 6, 523, 20, LIGHT)                         # table heading band
    for head, x in columns:
        p.text(x, y, head, 8, True, GREY)
    y -= 24

    shown = 0
    for r in rows:
        extra = [f"Missing: {', '.join(r['missing'])}" if r["missing"] else "Has every job skill"]
        if r["notes"]:
            extra += [f"HR note: {line}" for line in wrap(r["notes"], 480, 7.5, 2)]   # at most 2 note lines
        if y - 12 * len(extra) < 70:                          # no room left on the page
            break
        p.text(40, y, str(r["rank"]), 9.5, True)
        p.text(60, y, clip(r["name"], 160, 9.5), 9.5, True)
        p.text(228, y, f"{r['fit']:.0f}", 9.5)
        p.rect(250, y + 1, 16, 3, "#E3E8EF")                  # tiny Fit bar: grey track ...
        p.rect(250, y + 1, 16 * r["fit"] / 100, 3, BLUE)      # ... filled to the Fit value
        p.text(272, y, r["skills"], 9.5)
        p.text(316, y, clip(r["experience"], 82, 9.5), 9.5)
        p.text(402, y, clip(r["degree"], 72, 9.5), 9.5)
        p.rect(476, y - 3, 80, 14, STAGE_COLOURS.get(r["stage"], GREY))   # stage as a coloured label
        p.text(481, y + 1, r["stage"], 8, True, "#FFFFFF" if r["stage"] != "Not selected" else TEXT)
        for k, line in enumerate(extra):
            p.text(60, y - 12 - 11 * k, clip(line, 480, 7.5), 7.5, False, GREY)
        y -= 26 + 11 * len(extra)
        p.line(40, y + 14, 555, y + 14)                         # line between candidates
        shown += 1
    if shown < len(rows):
        p.text(60, y, f"+ {len(rows) - shown} more candidate(s): see the app.", 8, False, GREY)

    p.line(40, 48, 555, 48)                                   # footer
    for k, line in enumerate(wrap(note, 515, 7.5, 2)):
        p.text(40, 36 - 10 * k, line, 7.5, False, GREY)
    return p.pdf()


if __name__ == "__main__":
    # Self-test: a fake 2-candidate report -> results/test_report.pdf (open it to check the layout).
    from pathlib import Path
    rows = [{"rank": 1, "name": "Amina Uwase", "fit": 100, "skills": "8/9", "experience": "7 years 2 months",
             "degree": "Bachelor", "stage": "Interview", "missing": ["QuickBooks"],
             "notes": "Strong phone call. Ask about IFRS 16 and her ACCA papers (2 left)."},
            {"rank": 2, "name": "Jean Claude Niyonzima", "fit": 81, "skills": "6/9", "experience": "4 years",
             "degree": "Bachelor", "stage": "Shortlisted", "missing": ["Auditing", "Xero", "PAYE"], "notes": ""}]
    data = shortlist_pdf("Accountant (Kigali)", "10 CVs  |  Ranked 09 Dec 2026  |  Needs 3 years",
                         ["Accounting", "Auditing", "Excel", "PAYE", "QuickBooks", "Xero"],
                         {"Shortlisted": 1, "Interview": 1, "Not selected": 8}, rows,
                         "Fit = 100 for the best CV in this batch. The ranking is a guide: HR made every decision.")
    Path("results").mkdir(exist_ok=True)
    Path("results/test_report.pdf").write_bytes(data)
    print("Wrote results/test_report.pdf,", len(data), "bytes")
