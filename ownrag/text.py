"""Text processing for OwnRAG: cleaning, tokenisation, stemming, section detection, chunking.

Everything here is implemented from scratch (only `re` from the standard library).
"""
import re
import unicodedata

# ----------------------------------------------------------------------------- cleaning

_LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
              "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-",
              " ": " ", "−": "-", "�": " ", "•": " ", "●": " ", "∗": "*"}


def clean_text(text: str) -> str:
    """Normalise PDF-extracted text: ligatures, broken hyphenation, control chars, whitespace."""
    if not text:
        return ""
    for k, v in _LIGATURES.items():
        text = text.replace(k, v)
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # re-join words hyphenated across lines
    text = re.sub(r"[^\S\n]+", " ", text)                  # collapse spaces but keep newlines
    text = "".join(ch for ch in text if ch == "\n" or ch.isprintable())
    return text.strip()


# ----------------------------------------------------------------------------- tokenisation

STOPWORDS = set("""
a about above after again against all also am an and any are as at be because been before being below
between both but by can could did do does doing down during each either et al few for from further had has
have having he her here hers herself him himself his how however i if in into is it its itself just let me
more most my myself no nor not now of off on once only or other our ours ourselves out over own same she
should so some such than that the their theirs them themselves then there these they this those through to
too under until up us very via was we were what when where which while who whom why will with would you
your yours yourself yourselves e g ie eg etc fig figure table section sec use used using one two may might
paper propose proposed show shows shown thus therefore within without whether among across per
""".split())

_TOKEN_RE = re.compile(r"[a-z][a-z0-9]*(?:[-'][a-z0-9]+)*|\d+(?:\.\d+)?")


def stem(word: str) -> str:
    """A light suffix-stripping stemmer (a compact subset of Porter's rules).

    Maps e.g. 'retrieval'/'retrieving'/'retrieved' -> 'retriev', 'models' -> 'model',
    'studies' -> 'studi', 'adaptation' -> 'adapt'.
    """
    w = word
    if len(w) <= 3:
        return w
    for suf, rep in (("ational", "ate"), ("ization", "ize"), ("fulness", "ful"), ("iveness", "ive"),
                     ("ousness", "ous")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)] + rep
            break
    if w.endswith("sses"):
        w = w[:-2]
    elif w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "i"
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        w = w[:-1]
    for suf in ("ation", "ition", "ments", "ment", "ness", "ings", "ing", "ally", "edly", "ed", "al",
                "ly", "er", "ive", "ize", "ise", "able", "ible"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    if w.endswith("e") and len(w) > 4:
        w = w[:-1]
    return w


def tokenize(text: str, stemming: bool = True) -> list:
    """Lower-case, split into word tokens, drop stopwords, optionally stem."""
    toks = _TOKEN_RE.findall(text.lower())
    out = []
    for t in toks:
        t = t.strip("'")
        if len(t) < 2 or t in STOPWORDS:
            continue
        if "-" in t:                       # 'fine-tuning' -> 'finetun' + 'fine' + 'tun'
            parts = [x for x in t.split("-") if len(x) > 1 and x not in STOPWORDS]
            out.append(stem(t.replace("-", "")) if stemming else t.replace("-", ""))
            out.extend(stem(x) if stemming else x for x in parts)
            continue
        out.append(stem(t) if stemming else t)
    return out


# ----------------------------------------------------------------------------- sections

CANONICAL_SECTIONS = [
    ("Abstract", r"abstract"),
    ("Introduction", r"introduction|overview"),
    ("Related Work", r"related work|background|preliminar|prior work|literature"),
    ("Method", r"method|approach|problem statement|model|architecture|framework|our |proposed|formulation|algorithm|design"),
    ("Experiments", r"experiment|setup|implementation detail|training detail|dataset|benchmark|evaluation"),
    ("Results", r"result|analysis|ablation|discussion|findings|comparison|performance"),
    ("Limitations", r"limitation|broader impact|ethic|societal|risk"),
    ("Conclusion", r"conclusion|future work|summary"),
]

_HEADING_RE = re.compile(
    r"^(?:(?P<num>\d{1,2}(?:\.\d{1,2}){0,2}|[IVX]{1,4})\.?\s+)?(?P<title>[A-Z][A-Za-z&\-:,' ]{2,60})$")
_SMALLCAPS_RE = re.compile(r"\b([A-Z]) ([A-Z]{2,})")
_REFERENCES_RE = re.compile(r"^(?:\d{1,2}\.?\s+)?(references|bibliography|reference)\s*$", re.I)


def canonical_section(heading: str) -> str:
    h = heading.lower()
    for name, pat in CANONICAL_SECTIONS:
        if re.search(pat, h):
            return name
    return "Body"


def detect_heading(line: str):
    """Return the heading text if `line` looks like a section heading, else None.

    Accepts numbered headings ('3.1 Low-Rank Adaptation') and known un-numbered ones ('Abstract').
    """
    line = _SMALLCAPS_RE.sub(r"\1\2", line.strip())     # 'I NTRODUCTION' -> 'INTRODUCTION'
    if not line or len(line) > 70 or line.endswith((".", ",", ";")):
        return None
    m = _HEADING_RE.match(line)
    if not m:
        return None
    title = m.group("title").strip()
    words = title.split()
    if not 1 <= len(words) <= 9:
        return None
    if m.group("num"):
        # numbered: most words should be capitalised or short connectors
        caps = sum(w[0].isupper() for w in words if len(w) > 3)
        long_words = sum(len(w) > 3 for w in words) or 1
        return title if caps / long_words >= 0.5 else None
    return title if canonical_section(title) != "Body" and len(words) <= 4 else None


def is_references_heading(line: str) -> bool:
    return bool(_REFERENCES_RE.match(line.strip()))


# ----------------------------------------------------------------------------- chunking

_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")


def split_sentences(paragraph: str) -> list:
    paragraph = re.sub(r"\s+", " ", paragraph).strip()
    if not paragraph:
        return []
    return [s.strip() for s in _SENT_RE.split(paragraph) if s.strip()]


def chunk_document(pages: list, target_words: int = 170, overlap_words: int = 35, max_words: int = 260):
    """Sentence-aware chunking with overlap that keeps page and section provenance.

    `pages` is a list of page texts (already cleaned; index 0 = page 1). Text after a
    'References' heading is dropped. Returns a list of dicts:
        {text, page_start, page_end, section, heading}
    Chunks never span a section boundary, so each chunk has one well-defined section.
    """
    units = []  # (sentence, page_no, section, heading)
    section, heading = "Abstract", "Abstract"
    stop = False
    for p_idx, page in enumerate(pages):
        if stop:
            break
        buf = []
        for raw_line in page.split("\n"):
            line = raw_line.strip()
            if is_references_heading(line):
                stop = True
                break
            h = detect_heading(line)
            if h:
                for s in split_sentences(" ".join(buf)):
                    units.append((s, p_idx + 1, section, heading))
                buf = []
                is_sub = bool(re.match(r"^\d{1,2}\.\d", line.strip()))
                canon = canonical_section(h)
                if not (is_sub and canon == "Body"):   # generic sub-heading keeps parent section
                    section = canon
                heading = h
                continue
            buf.append(line)
        for s in split_sentences(" ".join(buf)):
            units.append((s, p_idx + 1, section, heading))

    chunks, cur = [], []

    def flush():
        if not cur:
            return
        text = " ".join(u[0] for u in cur)
        if len(text.split()) >= 25:            # skip tiny fragments (captions, page numbers)
            chunks.append({"text": text, "page_start": cur[0][1], "page_end": cur[-1][1],
                           "section": cur[0][2], "heading": cur[0][3]})

    words = 0
    for u in units:
        n = len(u[0].split())
        if n > max_words:                       # pathological sentence (table dump) -> hard split
            toks = u[0].split()
            for i in range(0, len(toks), target_words):
                piece = (" ".join(toks[i:i + target_words]), u[1], u[2], u[3])
                flush(); cur, words = [piece], len(piece[0].split()); flush(); cur, words = [], 0
            continue
        if cur and (u[2] != cur[-1][2] or words + n > target_words):
            flush()
            if u[2] != cur[-1][2]:
                cur, words = [], 0
            else:                               # carry trailing sentences as overlap
                carry, cw = [], 0
                for prev in reversed(cur):
                    pw = len(prev[0].split())
                    if cw + pw > overlap_words:
                        break
                    carry.insert(0, prev); cw += pw
                cur, words = carry, cw
        cur.append(u); words += n
    flush()
    return chunks
