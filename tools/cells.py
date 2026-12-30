
"""Reconstruct table rows/columns using shaded cell rectangles + word positions."""
import re

def page_words(page):
    words = []
    d = page.get_text('rawdict')
    for b in d['blocks']:
        for l in b.get('lines', []):
            if abs(l['dir'][0] - 1) > 0.01:
                continue
            cur = None
            for s in l['spans']:
                for c in s['chars']:
                    ch = c['c']
                    if ch.isspace():
                        if cur:
                            words.append(cur); cur = None
                        continue
                    if cur is None:
                        cur = {'t': ch, 'x0': c['bbox'][0], 'x1': c['bbox'][2], 'base': c['origin'][1],
                               'f': s['font'], 'sz': round(s['size'], 1), 'top': c['bbox'][1], 'bottom': c['bbox'][3]}
                    else:
                        cur['t'] += ch
                        cur['x1'] = max(cur['x1'], c['bbox'][2])
                if cur:
                    words.append(cur)
    words = [w for w in words if w['base'] < 735]
    # The PDF overprints some styled words (faux bold / small caps); drop exact duplicates.
    seen = set()
    out = []
    for w in words:
        k = (round(w['x0'], 1), round(w['base'], 1), w['t'])
        if k in seen:
            continue
        seen.add(k)
        out.append(w)
    return out

def cluster_vals(vals, tol=1.5):
    vals = sorted(vals)
    groups = []
    for v in vals:
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]

def column_edges(table):
    edges = []
    for b in table['bands']:
        for c in b['cells']:
            edges.append(c['x0']); edges.append(c['x1'])
    return cluster_vals(edges, 2.0)

def is_header_word(w):
    return w['f'].startswith('GillSans-SemiBold') and w['sz'] in (9.2, 9.5) and False

def reconstruct(table, words, lines, page_tables):
    x0, x1 = table['x0'], table['x1']
    bands = sorted(table['bands'], key=lambda b: b['top'])
    edges = column_edges(table)
    # candidate words within x range
    inx = [w for w in words if w['x0'] >= x0 - 3 and w['x1'] <= x1 + 3]
    # header: lines above first band
    first_top = bands[0]['top']
    header_lines = []
    title = None
    above = [ln for ln in lines if ln['base'] < first_top + 1 and ln['x1'] > x0 - 3 and ln['x0'] < x1 + 3]
    above.sort(key=lambda ln: -ln['base'])
    for ln in above:
        if first_top - ln['base'] > 60:
            break
        f, sz = ln['font'], ln['size']
        if f.startswith('GillSans-SemiBold') and sz in (9.2,) or (f.startswith('GillSans-SemiBold') and sz == 9.5 and ln['base'] > first_top - 40):
            header_lines.append(ln)
            continue
        if f.startswith('GillSans-SemiBold') and abs(sz - 10.5) < 0.1:
            title = ln
            break
        if f.startswith('Cambria') or f.startswith('Optima') or sz >= 11 or f.startswith('GillSans-Bold-SC'):
            break
        # otherwise an unshaded leading data row; keep scanning upward
        continue
    header_lines.sort(key=lambda ln: ln['base'])
    header_top = (header_lines[0]['base'] - 11) if header_lines else first_top
    # bottom: include trailing unshaded rows
    last_bottom = bands[-1]['bottom']
    below = sorted([w for w in inx if w['base'] > last_bottom + 1], key=lambda w: w['base'])
    end = last_bottom
    # group below words by baseline
    blines = []
    for w in below:
        if blines and abs(blines[-1][0] - w['base']) < 2:
            blines[-1][1].append(w)
        else:
            blines.append([w['base'], [w]])
    prev = last_bottom
    for base, ws in blines:
        if base - prev > 22:
            break
        if any(w['f'].startswith('Cambria') or w['sz'] >= 10.4 and w['f'].startswith('GillSans-SemiBold') or w['f'].startswith('GillSans-Bold-SC') or w['f'].startswith('Optima') for w in ws):
            break
        # stop if another table starts
        if any(t is not table and t['top'] - 30 < base < t['bottom'] and t['x0'] < x1 and t['x1'] > x0 for t in page_tables):
            break
        end = base + 3
        prev = base
    # collect words in vertical range
    if header_lines:
        top_limit = header_top
    else:
        # include leading unshaded rows above the first shaded band
        top_limit = first_top - 2
        cand = sorted([ln for ln in lines if ln['base'] < first_top and ln['x1'] > x0 - 3 and ln['x0'] < x1 + 3 and ln['x0'] >= x0 - 6], key=lambda ln: -ln['base'])
        prevb = first_top
        for ln in cand:
            if prevb - ln['base'] > 20:
                break
            f, sz = ln['font'], ln['size']
            if f.startswith('Cambria') or f.startswith('Optima') or (f.startswith('GillSans-SemiBold') and sz >= 10.4) or sz >= 11:
                break
            if title and abs(ln['base'] - title['base']) < 1.5:
                break
            top_limit = ln['base'] - 10
            prevb = ln['base']
    tw = [w for w in inx if w['base'] > top_limit and w['base'] <= end + 1]
    # exclude title words
    if title:
        tw = [w for w in tw if abs(w['base'] - title['base']) > 1.5]
    # visual lines
    tw.sort(key=lambda w: (w['base'], w['x0']))
    vlines = []
    for w in tw:
        if vlines and abs(vlines[-1]['base'] - w['base']) < 2.0:
            vlines[-1]['words'].append(w)
        else:
            vlines.append({'base': w['base'], 'words': [w]})
    # assign lines to rows
    rows = []
    hdr_bases = [ln['base'] for ln in header_lines]
    def band_index(base):
        for i, b in enumerate(bands):
            if b['top'] - 1 <= base <= b['bottom'] + 2.5:
                return ('band', i)
        if base < bands[0]['top']:
            if any(abs(base - hb) < 2.0 for hb in hdr_bases) or not hdr_bases:
                if hdr_bases:
                    return ('header', -1)
            if hdr_bases and base < max(hdr_bases) + 2:
                return ('header', -1)
            return ('lead', -1)
        for i in range(len(bands) - 1):
            if bands[i]['bottom'] < base < bands[i + 1]['top']:
                return ('gap', i)
        return ('tail', len(bands))
    rowmap = {}
    order = []
    for vl in vlines:
        key = band_index(vl['base'])
        if key not in rowmap:
            rowmap[key] = {'key': key, 'lines': [], 'top': vl['base']}
            order.append(key)
        rowmap[key]['lines'].append(vl)
    rows = [rowmap[k] for k in order]
    # build cells
    ncols = len(edges) - 1
    out_rows = []
    for r in rows:
        cells = [[] for _ in range(ncols)]
        for vl in r['lines']:
            for w in vl['words']:
                cx = (w['x0'] + w['x1']) / 2
                ci = None
                for k in range(ncols):
                    if edges[k] - 1 <= cx <= edges[k + 1] + 1:
                        ci = k; break
                if ci is None:
                    ci = 0 if cx < edges[0] else ncols - 1
                cells[ci].append((vl['base'], w['x0'], w['t'], [w]))
        out_rows.append({'key': r['key'], 'cells': cells, 'base': r['lines'][0]['base']})
    return {'edges': edges, 'rows': out_rows, 'title': title['text'].strip() if title else None,
            'header_lines': len(header_lines), 'top': top_limit, 'bottom': end, 'x0': x0, 'x1': x1}

def cell_text(parts):
    parts = sorted(parts, key=lambda p: (p[0], p[1]))
    lines = []
    for base, sx0, txt, seg in parts:
        if lines and abs(lines[-1][0] - base) < 2:
            lines[-1][1].append((sx0, txt))
        else:
            lines.append([base, [(sx0, txt)]])
    out = ''
    for _, pieces in lines:
        t = ' '.join(p[1] for p in sorted(pieces))
        if not out:
            out = t
        elif out.endswith('-') and not out.endswith(' -'):
            out = out[:-1] + t if t[:1].islower() else out + t
        else:
            out += ' ' + t
    return out.strip()

def reconstruct_group(group, words, lines, groups):
    panels = [reconstruct(p, words, lines, [q for g in groups for q in g['panels']]) for p in group['panels']]
    if len(panels) == 1:
        rt = panels[0]
        rt['panels'] = 1
        return rt
    # combine side-by-side panels by row sequence
    n = max(len(p['rows']) for p in panels)
    rows = []
    edges = []
    for pi, p in enumerate(panels):
        if pi:
            edges.append(None)  # gutter marker
        edges.extend(p['edges'])
    def is_hdr(r):
        k = r['key']
        return k == ('header', -1)
    seqs = []
    for p in panels:
        hdr = [r for r in p['rows'] if is_hdr(r)]
        data = [r for r in p['rows'] if not is_hdr(r)]
        seqs.append((hdr, data))
    any_hdr = any(h for h, d in seqs)
    n = max(len(d) for h, d in seqs)
    plan = ([('h', 0)] if any_hdr else []) + [('d', i) for i in range(n)]
    for kind, i in plan:
        cells = []
        keys = []
        base = None
        for pi, (hdr, data) in enumerate(seqs):
            if pi:
                cells.append([])
            src = hdr if kind == 'h' else data
            if i < len(src):
                cells.extend(src[i]['cells'])
                keys.append(src[i]['key'])
                base = src[i]['base'] if base is None else base
            else:
                cells.extend([[] for _ in range(len(panels[pi]['edges']) - 1)])
        rows.append({'key': ('header', -1) if kind == 'h' else keys, 'cells': cells, 'base': base})
    title = next((p['title'] for p in panels if p['title']), None)
    return {'edges': edges, 'rows': rows, 'title': title, 'header_lines': panels[0]['header_lines'],
            'top': min(p['top'] for p in panels), 'bottom': max(p['bottom'] for p in panels),
            'x0': group['x0'], 'x1': group['x1'], 'panels': len(panels),
            'panel_bounds': [(p['x0'], p['x1']) for p in panels]}
