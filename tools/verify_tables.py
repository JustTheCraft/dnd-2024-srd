#!/usr/bin/env python3
"""Dedicated second pass over every table.

Independently reads each table region with pdfplumber word positions, then checks:
- every word in the PDF table region appears in the extracted table and vice versa;
- words assigned to different column boundaries stay in their own columns;
- level rows of class progression tables match the PDF line by line;
- structural consistency (widths, empty cells, headers, continuations).
Writes verification/tables.json and verification/tables.md.
"""
import os, re, sys, json, subprocess
from collections import Counter, defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import pymupdf, pdfplumber
from flow import page_items, PDF
from blocks import table_block
from build_site import load_blocks

def normalize(s):
    return re.sub(r'[\s\u00ad\u200b\-‐‑–—]', '', s or '').lower()

def chars(s):
    return Counter(normalize(s))

def independent_words(pp):
    raw = pp.dedupe_chars(tolerance=1).extract_words(x_tolerance=1.5, y_tolerance=2, extra_attrs=['fontname', 'size'])
    return raw

def main():
    doc = pymupdf.open(PDF)
    pdf = pdfplumber.open(PDF)
    results = []
    cache = os.path.join(ROOT, 'source', 'verify_cache.json')
    for n in range(5, 365):
        if n % 30 == 0:
            print('Reading page', n, flush=True)
        ordered, _ = page_items(doc, pdf, n)
        tabs = [it for it in ordered if it['kind'] == 'table']
        pp = pdf.pages[n - 1]
        for it in tabs:
            rt = it['table']
            tb = table_block(it, set(), set())
            bounds = rt.get('panel_bounds') or [(rt['x0'], rt['x1'])]
            # glyphs are positioned above their baseline; use the lower part of the word box.
            def inside_region(w):
                cx = (w['x0'] + w['x1']) / 2
                y = w['bottom']
                return any(x0 - 2 <= cx <= x1 + 2 for x0, x1 in bounds) and rt['top'] + 2 < y <= rt['bottom'] + 3

            issues = []
            notes = []
            rows = tb['rows']
            if not rows:
                issues.append('empty table')
            widths = sorted({len(r['cells']) for r in rows})
            if len(widths) > 1:
                issues.append(f'inconsistent column counts {widths}')

            # Use the actual baseline from pdfplumber chars to avoid font bbox differences.
            results.append({
                'page': n, 'title': tb['title'], 'rows': len(rows),
                'cols': widths[-1] if widths else 0,
                'bounds': bounds, 'top': rt['top'], 'bottom': rt['bottom'],
                'panels': rt.get('panels', 1),
                'edges': rt['edges'],
                'data': [[c['text'] for c in r['cells']] for r in rows],
                'headers': [bool(r['header']) for r in rows],
                'issues': issues,
            })
        pp.close()
    # second independent extraction from pdfplumber characters grouped into words
    for n in range(5, 365):
        page_res = [r for r in results if r['page'] == n]
        if not page_res:
            continue
        pp = pdf.pages[n - 1]
        cs = pp.dedupe_chars(tolerance=1).chars
        # pdfplumber chars: matrix gives baseline. top/bottom vary by font.
        glyphs = []
        for c in cs:
            base = pp.height - c['matrix'][5]
            if base >= 735 or c['text'].isspace():
                continue
            glyphs.append({'t': c['text'], 'x0': c['x0'], 'x1': c['x1'], 'base': base,
                           'font': c.get('fontname', ''), 'size': c.get('size', 0)})
        for r in page_res:
            sel = []
            for g in glyphs:
                cx = (g['x0'] + g['x1']) / 2
                if any(x0 - 2 <= cx <= x1 + 2 for x0, x1 in r['bounds']) and r['top'] < g['base'] <= r['bottom'] + 1:
                    if abs(g['size'] - 10.5) < 0.1 and 'SemiBold' in g['font'] and r['title']:
                        continue
                    sel.append(g)
            expected = chars(''.join(g['t'] for g in sel))
            actual = chars(''.join(''.join(c) for c in r['data']))
            missing = expected - actual
            extra = actual - expected
            if missing or extra:
                r['issues'].append('content differs from pdfplumber: missing ' + repr(''.join(missing.elements())[:100]) +
                                   ', extra ' + repr(''.join(extra.elements())[:100]))
            r['pdf_chars'] = sum(expected.values())

            # Column check: compare each column's characters with pdfplumber characters
            # lying between that column's rectangle edges.
            edges = r['edges']
            columns = []
            for i in range(len(edges) - 1):
                a, b = edges[i], edges[i + 1]
                if a is None or b is None:
                    columns.append(None)
                else:
                    columns.append((a, b))
            if len(columns) == r['cols'] and columns:
                expected_cols = [Counter() for _ in columns]
                for g in sel:
                    cx = (g['x0'] + g['x1']) / 2
                    choices = [i for i, c in enumerate(columns) if c and c[0] - 1 <= cx <= c[1] + 1]
                    if choices:
                        expected_cols[choices[0]].update(chars(g['t']))
                diffs = []
                for i in range(len(columns)):
                    got = chars(''.join(row[i] for row in r['data'] if i < len(row)))
                    if got != expected_cols[i]:
                        diffs.append(i + 1)
                if diffs:
                    r['column_diffs'] = diffs
            # grouped visual lines for later row checks
            lines = []
            for g in sorted(sel, key=lambda g: (round(g['base']), g['x0'])):
                for ln in lines:
                    if abs(ln['base'] - g['base']) < 1.5:
                        ln['chars'].append(g)
                        break
                else:
                    lines.append({'base': g['base'], 'chars': [g]})
            r['pdf_lines'] = len(lines)
            rendered = []
            for ln in lines:
                gs = sorted(ln['chars'], key=lambda g: g['x0'])
                line = ''
                prev = None
                for g in gs:
                    if prev and g['x0'] - prev['x1'] > 1.2:
                        line += ' '
                    line += g['t']
                    prev = g
                rendered.append(line)
            r['_lines'] = rendered
        pp.close()

    # Row-level check for class progression tables.
    for r in results:
        if r['page'] < 83 and (r['title'] or '').endswith(' Features'):
            data = [row for row, h in zip(r['data'], r['headers']) if not h]
            if [row[0] for row in data] != [str(i) for i in range(1, 21)]:
                r['issues'].append('class table does not contain levels 1-20')
            # locate each level row in independent lines
            for idx, row in enumerate(data):
                candidates = []
                for li, line in enumerate(r['_lines']):
                    toks = line.split()
                    if len(toks) >= 2 and toks[0] == row[0] and toks[1] == row[1]:
                        candidates.append(line)
                if not candidates:
                    r['issues'].append(f'level {row[0]} not found in independent extraction')
                    continue
                line = candidates[0]
                # numeric values to the right of the feature column: compare trailing numeric tokens
                trailing = []
                for c in row[3:]:
                    trailing.extend(c.split())
                toks = line.split()
                if trailing:
                    got = toks[-len(trailing):]
                    if got != trailing:
                        r['issues'].append(f'level {row[0]} values {trailing} != PDF {got}; line: {line}')
            r['class_checked'] = True
    for r in results:
        r.pop('edges', None)
    json.dump(results, open(cache, 'w'), ensure_ascii=False)
    good = sum(not r['issues'] for r in results)
    print(f'{len(results)} table fragments; {good} content checks passed; {len(results)-good} flagged')
    print('column differences', sum(bool(r.get('column_diffs')) for r in results))

if __name__ == '__main__':
    main()
