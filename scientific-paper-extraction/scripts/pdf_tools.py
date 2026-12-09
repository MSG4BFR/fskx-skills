#!/usr/bin/env python3
"""
pdf_tools.py - read a scientific paper in any environment.

    python pdf_tools.py text   paper.pdf [--pages 1-3] [--out paper.txt]
    python pdf_tools.py render paper.pdf --pages 4 [--zoom 2] [--outdir pages]
    python pdf_tools.py find   paper.pdf "Table 2" "Figure 3" "Eq"      # which pages mention it

text    prints the text of the pages (layout kept as far as the library allows). Tables come out
        as columns of numbers: re-read them against the page image before trusting a value.
render  writes one PNG per page; open the PNG with an image viewer / the Read tool to LOOK at a
        figure or a table (needed to choose and reproduce the paper's figure).
find    lists the pages on which each phrase occurs.

Uses PyMuPDF (pip install pymupdf) when available, otherwise pypdf (pip install pypdf; text only).
"""

import argparse
import sys
from pathlib import Path


def parse_pages(spec, n):
    if not spec:
        return list(range(n))
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a) - 1, min(int(b), n)))
        else:
            out.append(int(part) - 1)
    return [p for p in out if 0 <= p < n]


def open_doc(path):
    try:
        try:
            import pymupdf as fitz  # PyMuPDF >= 1.24.3
        except ImportError:
            import fitz  # older PyMuPDF
        doc = fitz.open(path)
        return "fitz", doc, len(doc)
    except ImportError:
        try:
            import pypdf
        except ImportError:
            sys.exit("Install PyMuPDF or pypdf:  pip install pymupdf   (or: pip install pypdf)")
        doc = pypdf.PdfReader(path)
        return "pypdf", doc, len(doc.pages)


def page_text(kind, doc, i):
    if kind == "fitz":
        return doc[i].get_text("text")
    return doc.pages[i].extract_text() or ""


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("text")
    t.add_argument("pdf")
    t.add_argument("--pages")
    t.add_argument("--out")
    r = sub.add_parser("render")
    r.add_argument("pdf")
    r.add_argument("--pages", required=True)
    r.add_argument("--zoom", type=float, default=2.0)
    r.add_argument("--outdir", default="pages")
    f = sub.add_parser("find")
    f.add_argument("pdf")
    f.add_argument("phrases", nargs="+")
    a = ap.parse_args()

    kind, doc, n = open_doc(a.pdf)
    if a.cmd == "text":
        chunks = []
        for i in parse_pages(a.pages, n):
            chunks.append("\n===== page %d / %d =====\n%s" % (i + 1, n, page_text(kind, doc, i)))
        text = "\n".join(chunks)
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            print("wrote %s (%d characters, %d pages)" % (a.out, len(text), len(chunks)))
        else:
            print(text)
    elif a.cmd == "render":
        if kind != "fitz":
            sys.exit("render needs PyMuPDF:  pip install pymupdf")
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
        out = Path(a.outdir)
        out.mkdir(parents=True, exist_ok=True)
        for i in parse_pages(a.pages, n):
            pix = doc[i].get_pixmap(matrix=fitz.Matrix(a.zoom, a.zoom))
            p = out / ("page_%02d.png" % (i + 1))
            pix.save(str(p))
            print(p)
    else:
        for ph in a.phrases:
            pages = [i + 1 for i in range(n) if ph.lower() in page_text(kind, doc, i).lower()]
            print("%-20s pages: %s" % (ph, pages or "-"))


if __name__ == "__main__":
    main()
