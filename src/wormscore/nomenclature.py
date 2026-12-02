"""Genotype names with the genetic parts in italics, as the WormBase / CGC nomenclature has them (Horvitz
et al. 1979, Mol Gen Genet 175:129; WormBase nomenclature guide). The same rules as wsGeno in
static/terms.js, which shows the names in the app; tests/test_nomenclature.py checks that both agree.

Italic: gene names (flp-17, unc-86, lin-15B, mec-7p and Pmec-7 for a promoter, Cbr-unc-119 for another
species, sequence names such as F25B3.3) with their alleles (unc-86(e1416), egl-1(n1084)/+), transgenes and
rearrangements (otIs123, kyEx45, ieSi38, nT1, mIn1, with any [contents]), fusions to a reporter, which are
italic as a whole (flp-17::GFP, mec-7p::gfp), and species (C. elegans). Roman: stages (L1 larvae), protein
names (FLP-17), strain names (N2), "wild type" and every other word. Statistical symbols such as p are
italic too, but they are written where the test is reported, not here.
"""
import html
import re

# flp-17, lin-15B, mec-7p and Pmec-7 (promoter), Cbr-unc-119 (another species)
GENE = re.compile(r"(?:[A-Z][a-z]{2}-)?P?([a-z]{3,4})-\d+(?:\.\d+)?[A-Za-z]?", re.A)
SEQ = re.compile(r"(?=[^.]*\d)[A-Z][A-Z0-9]{2,}\.\d+[a-z]?", re.A)    # F25B3.3, ZK470.5
# transgenes otIs123, kyEx45, ieSi38; rearrangements mIn1, sDf1, mnDp1, nT1, qC1
TG = re.compile(r"[a-z]{1,4}(?:Is|Ex|Si|In|Df|Dp|T|C)\d+", re.A)
# words that look like a gene name but are not a gene class: "day-1 adults", "rep-2", "line-3"
NOT_GENES = {"day", "days", "rep", "line", "week", "hour"}
SPECIES = (r"(?:C\.|Caenorhabditis) (?:elegans|briggsae|remanei|brenneri|japonica|inopinata|tropicalis)"
           r"|(?:E\.|Escherichia) coli")
EL = r"[A-Za-z0-9+][\w.\-'+]*(?:\([^()\s]*\))?"                      # one element, with its allele
# an element, then more joined by :: (a fusion) or / (the other chromosome), then any [contents]
TOKEN = re.compile(rf"(^|[^A-Za-z0-9_.\-:/+])({SPECIES}|{EL}(?:(?:::|/){EL})*(?:\[[^\[\]]*\])?)", re.A)
SPECIES_ONLY = re.compile(SPECIES, re.A)


def _gene_like(el):
    base = re.sub(r"\([^()]*\)$", "", el)
    m = GENE.fullmatch(base)
    return bool(m and m.group(1) not in NOT_GENES or SEQ.fullmatch(base))


def _genetic(tok):
    if SPECIES_ONLY.fullmatch(tok):
        return True
    body = re.sub(r"\[[^\[\]]*\]$", "", tok)
    return bool(TG.fullmatch(body)) or any(_gene_like(el) for el in re.split(r"::|/", body))


def parts(text):
    """[(text, italic)] in order; joined, the texts give back the name unchanged."""
    s, out, last, pos = str(text or ""), [], 0, 0

    def add(t, italic):
        if not t:
            return
        if out and out[-1][1] == italic:
            out[-1] = (out[-1][0] + t, italic)
        else:
            out.append((t, italic))
    while (m := TOKEN.search(s, pos)):
        pos = m.end()
        start, tok = m.start() + len(m.group(1)), m.group(2)
        tail = re.search(r"[.\-']+$", tok)                  # a full stop after the name is not part of it
        if tail:
            tok = tok[:tail.start()]
        if not tok or not _genetic(tok):
            continue
        add(s[last:start], False)
        add(tok, True)
        last = start + len(tok)
    add(s[last:], False)
    return out


def as_html(text):
    """The name, escaped for a page, with the genetic parts in <i>."""
    return "".join(f"<i>{html.escape(t)}</i>" if i else html.escape(t) for t, i in parts(text))


def as_markdown(text):
    """The name for a Markdown file (methods_text.md), with the genetic parts in _underscores_ (not asterisks:
    the Methods table marks a source with a note by a trailing *)."""
    return "".join(f"_{t}_" if i else t for t, i in parts(text))
