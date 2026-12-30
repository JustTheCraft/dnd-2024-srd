import sys
sys.path.insert(0,'tools')
import pymupdf, pdfplumber
from lines import get_lines
from tables import *
doc=pymupdf.open('srd-5.2.1.pdf'); pdf=pdfplumber.open('srd-5.2.1.pdf')
for n in map(int, sys.argv[1:]):
    lines=get_lines(doc[n-1], n)
    cells,b,s=shaded_rects(pdf.pages[n-1]); cells=drop_sidebars(cells,s)
    bands=make_bands(cells)
    print('PAGE',n)
    for bd in sorted(bands,key=lambda b:(b['x0'],b['top'])):
        print(f"  band x{bd['x0']:.1f}-{bd['x1']:.1f} y{bd['top']:.1f}-{bd['bottom']:.1f} cells={len(bd['cells'])}")
    for t in cluster_tables(bands, lines):
        print(f"  TABLE x{t['x0']:.1f}-{t['x1']:.1f} y{t['top']:.1f}-{t['bottom']:.1f} b={len(t['bands'])}")
