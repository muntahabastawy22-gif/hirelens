import re                      # regular expressions, for find-and-replace on patterns
from pathlib import Path       # clean file paths on both Windows and Linux (EC2)
import pdfplumber              # the library that reads text out of PDFs

MIN_CHARS = 100                # below this, we assume the PDF is a scanned image

# Some PDFs store "fi", "fl"... as ONE special character (a "ligature").
# Without this fix, "certified" can come out as "certi?ed" and the skill match fails.
LIGATURES = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}


class ScannedPDFError(Exception):
    """Our own error type, so the app can show a friendly message for scanned CVs."""
    pass


def read_pdf(path) -> str:
    """Return the raw text of every page, joined together."""
    pages = []
    with pdfplumber.open(path) as pdf:          # 'with' closes the file automatically afterwards
        for page in pdf.pages:                  # go through the PDF one page at a time
            text = page.extract_text() or ""    # extract_text() returns None for empty pages, so use ""
            pages.append(text)
    return "\n".join(pages)                     # put pages together, separated by a line break


def clean_text(text: str) -> str:
    """Fix the common mess that PDF extraction leaves behind."""
    for bad, good in LIGATURES.items():                 # replace each ligature with normal letters
        text = text.replace(bad, good)
    text = text.replace("\u00ef\u00bc\u200b", " - ")    # broken dash inside many Kaggle PDFs ("10/2014 ï¼ Current")
    text = text.replace("\u200b", "")                  # invisible "zero-width space" characters
    text = re.sub(r"[•●▪■◦\uf0b7]", "\n", text)        # bullet symbols -> line breaks (one item per line)
    text = re.sub(r"[ \t]+", " ", text)                 # many spaces/tabs -> one space
    text = re.sub(r"\n\s*\n+", "\n", text)              # several empty lines -> one line break
    return text.strip()                                 # remove spaces at the very start and end


def extract_text(path) -> str:
    """The one function the rest of the project calls: PDF in, clean text out.
    path = a file path, or an uploaded file from the app (it has a .name)."""
    text = clean_text(read_pdf(path))
    if len(text) < MIN_CHARS:                           # too little text = probably an image
        name = Path(getattr(path, "name", str(path))).name   # uploaded file -> its .name; path -> file name
        raise ScannedPDFError(f"{name}: too little text, probably a scanned PDF.")
    return text