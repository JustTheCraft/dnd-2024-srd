
"""Table detection and cell reconstruction from shaded cell rectangles."""
from collections import defaultdict

def shaded_rects(ppage):
    cells, banners, sidebars = [], [], []
    for r in ppage.rects:
        col = r['non_stroking_color']
        if not (isinstance(col, tuple) and len(col) == 4):
            continue
        k = round(col[3], 2)
        if k == 1.0:
            sidebars.append(r)
        elif k in (0.1, 0.06):
            cells.append(r)
        elif k == 0.2:
            if r['width'] > 150:
                banners.append(r)
            else:
                cells.append(r)
    return cells, banners, sidebars

def drop_sidebars(cells, sidebars):
    out = []
    for c in cells:
        inside = False
        for s in sidebars:
            if c['x0'] >= s['x0'] - 1 and c['x1'] <= s['x1'] + 1 and c['top'] >= s['top'] - 1 and c['bottom'] <= s['bottom'] + 1:
                inside = True
        if not inside:
            out.append(c)
    return out

def make_bands(cells):
    bands = []
    for r in sorted(cells, key=lambda r: (r['top'], r['x0'])):
        joined = False
        for b in bands:
            if abs(b['top'] - r['top']) < 1.5 and abs(b['bottom'] - r['bottom']) < 1.5:
                if r['x0'] <= b['x1'] + 3 and r['x1'] >= b['x0'] - 3:
                    b['cells'].append(r)
                    b['x0'] = min(b['x0'], r['x0']); b['x1'] = max(b['x1'], r['x1'])
                    joined = True
                    break
        if not joined:
            bands.append({'top': r['top'], 'bottom': r['bottom'], 'cells': [r], 'x0': r['x0'], 'x1': r['x1']})
    return bands

def overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)

def cluster_tables(bands, lines):
    """Group bands into tables. Bands in the same column stack merge unless a
    heading/title/body line sits in the gap between them."""
    tables = []
    for b in sorted(bands, key=lambda b: b['top']):
        best = None
        for t in tables:
            ov = overlap(t['x0'], t['x1'], b['x0'], b['x1'])
            if ov <= 0.5 * max(t['x1'] - t['x0'], b['x1'] - b['x0']):
                continue
            gap = b['top'] - t['bottom']
            if gap < -2:
                continue
            if gap_has_break(lines, t, b):
                continue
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

BREAK_FONTS = None

def gap_has_break(lines, t, b):
    x0 = max(t['x0'], b['x0']); x1 = min(t['x1'], b['x1'])
    for ln in lines:
        if ln['base'] <= t['bottom'] + 1 or ln['base'] >= b['top'] + 8:
            continue
        if overlap(ln['x0'], ln['x1'], x0, x1) < 5:
            continue
        f, sz = ln['font'], ln['size']
        if f.startswith('Cambria'):
            return True
        if f.startswith('GillSans-SemiBold') and sz >= 11.5:
            return True
        if f.startswith('GillSans-SemiBold') and abs(sz - 10.5) < 0.1:
            return True  # new table title
        if f == 'GillSans' and sz >= 11:
            return True
        if f.startswith('Optima'):
            return True
        if f.startswith('GillSans-Bold-SC'):
            return True
    return False

def group_panels(tables):
    """Group side-by-side panels of one table (same column, adjacent horizontally, overlapping vertically)."""
    groups = []
    for t in sorted(tables, key=lambda t: (t['x0'], t['top'])):
        placed = False
        for g in groups:
            for m in g:
                hgap = max(t['x0'], m['x0']) - min(t['x1'], m['x1'])
                if overlap(t['x0'], t['x1'], m['x0'], m['x1']) > 0:
                    continue
                if hgap > 30:
                    continue
                if (t['x1'] <= 300 and m['x0'] >= 300) or (m['x1'] <= 300 and t['x0'] >= 300):
                    continue
                vov = overlap(t['top'], t['bottom'], m['top'], m['bottom'])
                if vov > 0.5 * min(t['bottom'] - t['top'], m['bottom'] - m['top']) or vov > 10:
                    g.append(t); placed = True; break
            if placed:
                break
        if not placed:
            groups.append([t])
    out = []
    for g in groups:
        g.sort(key=lambda t: t['x0'])
        out.append({'panels': g, 'x0': min(t['x0'] for t in g), 'x1': max(t['x1'] for t in g),
                    'top': min(t['top'] for t in g), 'bottom': max(t['bottom'] for t in g)})
    return out
