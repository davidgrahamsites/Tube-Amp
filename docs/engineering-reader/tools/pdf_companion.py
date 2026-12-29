"""Build an offline HTML reading copy with every sheet from the print PDF."""
import argparse
import base64
import hashlib
import re
import subprocess
import tempfile
from html import escape
from pathlib import Path

import pymupdf
from schematic_display import schematic_svg

STYLE = """
* {box-sizing:border-box} body {margin:auto;max-width:105rem;padding:1.2rem;
font:1rem/1.5 system-ui,sans-serif;color:#223030;background:#f8f8f3}
a {color:#14555a} nav ol {columns:2;padding-left:2rem} nav li {break-inside:avoid}
section {margin-block:2rem} h1,h2 {line-height:1.15} h2 {font-size:1.35rem}
.sheet {overflow:auto;background:white;border:1px solid #bdc6c2}
.sheet.circuit {background:#000} .sheet img {display:block;width:100%;height:auto} input:checked ~ .sheet img {min-width:145rem}
pre {white-space:pre-wrap;overflow-wrap:anywhere;font:0.9rem/1.5 ui-monospace,monospace}
label,summary {cursor:pointer} section:target h2 {text-decoration:underline}
@media(max-width:46rem){nav ol{columns:1}body{padding:.75rem}}
"""


def build(pdf, title):
    pages = subprocess.check_output(['pdftotext', '-layout', str(pdf), '-']).decode().split('\f')
    if not pages[-1].strip():
        pages.pop()
    sections, links = [], []
    with tempfile.TemporaryDirectory() as tmp, pymupdf.open(pdf) as document:
        schematic = document.metadata.get("creator") == "Eeschema-PDF"
        assert len(document) == len(pages), pdf
        svg = Path(tmp) / 'sheet.svg'
        for num, page in enumerate(pages, 1):
            match = re.search(r'Title:\s*([^\n]+)', page)
            lines = [line.strip() for line in page.splitlines() if line.strip()]
            name = escape(match[1].strip() if match else lines[1 if len(lines) > 1 else 0])
            if schematic:
                native_page = document[num - 1]
                drawing = schematic_svg(native_page, native_page.rect)
            else:
                subprocess.run(['pdftocairo', '-svg', '-f', str(num), '-l', str(num), str(pdf), str(svg)], check=True)
                drawing = svg.read_bytes()
            data = base64.b64encode(drawing).decode()
            links.append(f'<li><a href="#sheet-{num}">{name}</a></li>')
            sections.append(f'''<section id="sheet-{num}"><h2>{num}. {name}</h2>
<input type="checkbox" id="zoom-{num}"> <label for="zoom-{num}">Enlarge sheet</label>
<div class="sheet{' circuit' if schematic else ''}" tabindex="0" aria-label="Drawing for sheet {num}"><img alt="Sheet {num}. {name}" src="data:image/svg+xml;base64,{data}"></div>
<details><summary>Read or search sheet text</summary><pre>{escape(page.strip())}</pre></details>
<a href="#contents">Back to sheets</a></section>''')
    title = escape(title)
    checksum = hashlib.sha256(pdf.read_bytes()).hexdigest()
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="source-pdf-sha256" content="{checksum}"><title>{title}</title><style>{STYLE}</style>
</head><body><main><h1>{title}</h1><p>{len(pages)} sheets · <a href="{escape(pdf.name)}">PDF for printing</a></p>
<nav id="contents" aria-label="Sheets"><ol>{''.join(links)}</ol></nav>{''.join(sections)}</main></body></html>'''
    pdf.with_suffix('.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('title')
    args = parser.parse_args()
    build(args.pdf, args.title)
