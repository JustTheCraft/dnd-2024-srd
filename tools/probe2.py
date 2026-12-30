import sys
sys.path.insert(0, 'tools')
import pymupdf, pdfplumber
from lines import get_lines
from tables import *
doc = pymupdf.open('srd-5.2.1.pdf')
pdf = pdfplumber.open('srd-5.2.1.pdf')
total = 0
for i in range(4, len(doc)):
    lines = get_lines(doc[i], i+1)
    cells, banners, sides = shaded_rects(pdf.pages[i]); cells = drop_sidebars(cells, sides)
    ts = cluster_tables(make_bands(cells), lines)
    total += len(ts)
    desc = '; '.join(f"x{t['x0']:.0f}-{t['x1']:.0f} y{t['top']:.0f}-{t['bottom']:.0f} b={len(t['bands'])}" for t in sorted(ts, key=lambda t: (t['x0'] > 300 and t['x1']-t['x0']<300, t['top'])))
    print(i+1, len(ts), desc)
print('TOTAL', total)
