
#!/usr/bin/env python3
"""Extract the SRD 5.2.1 PDF into an ordered stream of structured blocks.

Uses word/line coordinates, font names and the shaded table-cell rectangles
that the PDF draws, so table columns and rows come from the layout itself.
Output: source/blocks.json
"""
import json, re, sys
from collections import defaultdict
import pymupdf
import pdfplumber

ROOT = '/workspace/dnd-2024-srd'
PDF = ROOT + '/srd-5.2.1.pdf'

def fshort(f):
    return f

def get_lines(page, pno):
    lines = []
    d = page.get_text('dict')
    for b in d['blocks']:
        for l in b.get('lines', []):
            spans = []
            for s in l['spans']:
                spans.append({'t': s['text'], 'f': s['font'], 'sz': round(s['size'], 1), 'x0': s['bbox'][0], 'x1': s['bbox'][2]})
            if not spans:
                continue
            text = ''.join(s['t'] for s in spans)
            if not text.strip():
                continue
            x0 = min(s['bbox'][0] for s in l['spans'])
            x1 = max(s['bbox'][2] for s in l['spans'])
            base = l['spans'][0]['origin'][1]
            if base > 735:  # footer
                continue
            lines.append({'page': pno, 'x0': x0, 'x1': x1, 'base': base, 'top': l['bbox'][1],
                          'text': text, 'spans': spans, 'font': spans[0]['f'], 'size': spans[0]['sz']})
    return lines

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

def make_bands(cells):
    bands = []
    for r in sorted(cells, key=lambda r: (r['top'], r['x0'])):
        for b in bands:
            if abs(b['top'] - r['top']) < 1.5 and abs(b['bottom'] - r['bottom']) < 1.5:
                # only join if horizontally near the band (same column)
                if r['x0'] <= b['x1'] + 3 and r['x1'] >= b['x0'] - 3:
                    b['cells'].append(r)
                    b['x0'] = min(b['x0'], r['x0']); b['x1'] = max(b['x1'], r['x1'])
                    break
        else:
            bands.append({'top': r['top'], 'bottom': r['bottom'], 'cells': [r], 'x0': r['x0'], 'x1': r['x1']})
    return bands
