import pdfplumber, sys
from collections import defaultdict
pdf = pdfplumber.open('/workspace/dnd-2024-srd/srd-5.2.1.pdf')
for n in map(int, sys.argv[1:]):
    p = pdf.pages[n-1]
    print('=== page', n)
    rows = defaultdict(list)
    for r in p.rects:
        col = r['non_stroking_color']
        rows[(round(r['top'],1), round(r['bottom'],1), col[3] if isinstance(col,tuple) else col)].append((round(r['x0'],1), round(r['x1'],1)))
    for k in sorted(rows):
        print(k, sorted(rows[k]))
