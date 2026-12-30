
import pdfplumber, pymupdf
from collections import defaultdict

pdf = pdfplumber.open('/workspace/dnd-2024-srd/srd-5.2.1.pdf')

def shaded(page):
    out = []
    for r in page.rects:
        col = r['non_stroking_color']
        if isinstance(col, tuple) and len(col) == 4 and col[3] in (0.1, 0.06, 0.2):
            out.append(r)
    return out

def bands_of(rects):
    bands = []
    for r in sorted(rects, key=lambda r: (r['top'], r['x0'])):
        placed = False
        for b in bands:
            if abs(b['top'] - r['top']) < 1.5 and abs(b['bottom'] - r['bottom']) < 1.5:
                b['cells'].append(r); placed = True; break
        if not placed:
            bands.append({'top': r['top'], 'bottom': r['bottom'], 'cells': [r]})
    for b in bands:
        b['x0'] = min(c['x0'] for c in b['cells'])
        b['x1'] = max(c['x1'] for c in b['cells'])
    return bands

def cluster(bands):
    tables = []
    for b in sorted(bands, key=lambda b: b['top']):
        best = None
        for t in tables:
            ov = min(t['x1'], b['x1']) - max(t['x0'], b['x0'])
            if ov > 0.5 * min(t['x1']-t['x0'], b['x1']-b['x0']):
                gap = b['top'] - t['bottom']
                if -2 < gap < 40:
                    if best is None or gap < best[0]:
                        best = (gap, t)
        if best:
            t = best[1]
            t['bands'].append(b)
            t['bottom'] = max(t['bottom'], b['bottom'])
            t['x0'] = min(t['x0'], b['x0']); t['x1'] = max(t['x1'], b['x1'])
        else:
            tables.append({'bands': [b], 'top': b['top'], 'bottom': b['bottom'], 'x0': b['x0'], 'x1': b['x1']})
    return tables

total = 0
for i, p in enumerate(pdf.pages):
    if i < 4: continue
    ts = cluster(bands_of(shaded(p)))
    total += len(ts)
    desc = '; '.join(f"x{t['x0']:.0f}-{t['x1']:.0f} y{t['top']:.0f}-{t['bottom']:.0f} bands={len(t['bands'])}" for t in sorted(ts, key=lambda t: (t['x0']>300, t['top'])))
    print(i+1, len(ts), desc)
print('TOTAL', total)
