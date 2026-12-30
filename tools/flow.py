
"""Build the reading-order stream of blocks from the PDF."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf, pdfplumber
from lines import get_lines
from tables import shaded_rects, drop_sidebars, make_bands, cluster_tables, group_panels
from cells import page_words, reconstruct_group, cell_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = ROOT + '/srd-5.2.1.pdf'

def inside(ln_or_w, box, pad=2):
    x0, y0, x1, y1 = box
    cx = (ln_or_w['x0'] + ln_or_w['x1']) / 2
    b = ln_or_w['base']
    return x0 - pad <= cx <= x1 + pad and y0 - 1 <= b <= y1 + 3

def sidebar_boxes(page):
    boxes = []
    dark = []
    for dr in page.get_drawings():
        if dr['type'] == 'f' and dr.get('fill') and dr['fill'][0] < 0.3:
            r = dr['rect']
            dark.append((r.x0, r.y0, r.x1, r.y1))
    return dark

def line_runs(ln):
    """Return inline runs [(text, style)] for a line."""
    runs = []
    for s in ln['spans']:
        f = s['f']
        style = ''
        if 'Bold' in f and 'Italic' in f:
            style = 'bi'
        elif 'Bold' in f or 'SemiBold' in f:
            style = 'b'
        elif 'Italic' in f:
            style = 'i'
        t = s['t']
        if runs and runs[-1][1] == style:
            runs[-1][0] += t
        else:
            runs.append([t, style])
    return runs

def page_items(doc, pdf, pno):
    page = doc[pno - 1]
    lines = get_lines(page, pno)
    words = page_words(page)
    cells, banners, sides = shaded_rects(pdf.pages[pno - 1])
    cells = drop_sidebars(cells, sides)
    groups = group_panels(cluster_tables(make_bands(cells), lines))
    sidebars = sidebar_boxes(page)
    items = []
    for g in groups:
        rt = reconstruct_group(g, words, lines, groups)
        # vertical extent including title
        top = rt['top']
        title_line = None
        if rt['title']:
            for ln in lines:
                if ln['text'].strip() == rt['title'] and ln['base'] < g['top'] and g['top'] - ln['base'] < 60 and ln['x1'] > g['x0'] - 3 and ln['x0'] < g['x1'] + 3:
                    title_line = ln
        if title_line:
            top = title_line['base'] - 12
        items.append({'kind': 'table', 'page': pno, 'x0': g['x0'], 'x1': g['x1'], 'top': top, 'bottom': rt['bottom'] + 2,
                      'base': top + 5, 'table': rt, 'title_line': title_line, 'group': g})
    for sb in sidebars:
        items.append({'kind': 'sidebar', 'page': pno, 'x0': sb[0], 'x1': sb[2], 'top': sb[1], 'bottom': sb[3], 'base': sb[1] + 5, 'lines': []})
    for b in banners:
        items.append({'kind': 'banner', 'page': pno, 'x0': b['x0'], 'x1': b['x1'], 'top': b['top'], 'bottom': b['bottom']})
    containers = [it for it in items if it['kind'] in ('table', 'sidebar')]
    for ln in lines:
        placed = None
        for c in containers:
            if c['kind'] == 'sidebar' and inside(ln, (c['x0'], c['top'], c['x1'], c['bottom'])):
                placed = c; break
        if placed is not None:
            placed['lines'].append(ln)
            ln['_used'] = True
            continue
        for c in containers:
            if c['kind'] == 'table':
                if inside(ln, (c['x0'], c['top'], c['x1'], c['bottom']), pad=3):
                    ln['_used'] = True
                    break
                if c['title_line'] is ln:
                    ln['_used'] = True
                    break
        if ln.get('_used'):
            continue
        items.append({'kind': 'line', 'page': pno, 'x0': ln['x0'], 'x1': ln['x1'], 'top': ln['base'] - 8, 'bottom': ln['base'] + 2, 'base': ln['base'], 'line': ln})
    # drop banners from items list for flow (keep separately)
    banners_ = [it for it in items if it['kind'] == 'banner']
    items = [it for it in items if it['kind'] != 'banner']
    # reading order
    full = [it for it in items if it['kind'] == 'table' and it['x0'] < 300 and it['x1'] > 300]
    full.sort(key=lambda it: it['top'])
    rest = [it for it in items if it not in full]
    def col(it):
        if it['kind'] == 'line':
            return 0 if it['x0'] < 296 else 1
        return 0 if it['x0'] < 296 else 1
    ordered = []
    zones = []
    bounds = [-1] + [f['top'] for f in full] + [10000]
    for zi in range(len(bounds) - 1):
        lo, hi = bounds[zi], bounds[zi + 1]
        zone = [it for it in rest if lo <= it['top'] < hi]
        left = sorted([it for it in zone if col(it) == 0], key=lambda it: it['base'])
        right = sorted([it for it in zone if col(it) == 1], key=lambda it: it['base'])
        ordered.extend(left); ordered.extend(right)
        if zi < len(full):
            ordered.append(full[zi])
    return ordered, banners_

if __name__ == '__main__':
    doc = pymupdf.open(PDF)
    pdf = pdfplumber.open(PDF)
    for n in map(int, sys.argv[1:]):
        ordered, banners = page_items(doc, pdf, n)
        print('##### PAGE', n)
        for it in ordered:
            if it['kind'] == 'line':
                ln = it['line']
                print(f"  L x{ln['x0']:.0f} {ln['font'][:14]} {ln['size']} | {ln['text'].rstrip()}")
            elif it['kind'] == 'table':
                rt = it['table']
                print(f"  TABLE {rt['title']!r} rows={len(rt['rows'])}")
            elif it['kind'] == 'sidebar':
                print(f"  SIDEBAR lines={len(it['lines'])}: " + ' / '.join(l['text'].strip() for l in sorted(it['lines'], key=lambda l: l['base']))[:200])
