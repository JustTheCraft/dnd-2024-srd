import sys
sys.path.insert(0, 'tools')
import pymupdf, pdfplumber
from lines import get_lines
from tables import *
from cells import *
doc = pymupdf.open('srd-5.2.1.pdf')
pdf = pdfplumber.open('srd-5.2.1.pdf')
for n in map(int, sys.argv[1:]):
    lines = get_lines(doc[n-1], n)
    words = page_words(doc[n-1])
    cells_, banners, sides = shaded_rects(pdf.pages[n-1])
    cells_ = drop_sidebars(cells_, sides)
    ts = group_panels(cluster_tables(make_bands(cells_), lines))
    ts.sort(key=lambda t: (0 if t['x1'] - t['x0'] > 300 else (1 if t['x0'] < 300 else 2), t['top']))
    print('##### PAGE', n)
    for t in ts:
        rt = reconstruct_group(t, words, lines, ts)
        print(f"== table title={rt['title']!r} x{t['x0']:.0f}-{t['x1']:.0f} edges={[round(e) if e is not None else '|' for e in rt['edges']]} headerlines={rt['header_lines']}")
        for r in rt['rows']:
            print('   ', r['key'], ' | '.join(cell_text(c) for c in r['cells']))
