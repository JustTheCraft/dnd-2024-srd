#!/usr/bin/env python3
"""Verify reconstructed SRD tables, especially class progression tables."""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from build_site import load_blocks

blocks = load_blocks()
tables = [b for b in blocks if b['type'] == 'table']
issues = []
passed = 0

def cell_rows(t):
    return [[c['text'] for c in r['cells']] for r in t['rows']]

class_tables = [t for t in tables if (t.get('title') or '').endswith(' Features') and t['page'] < 83]
print('class feature tables', len(class_tables))
for t in class_tables:
    rows = cell_rows(t)
    data = [r for r, src in zip(rows, t['rows']) if not src.get('header')]
    levels = [r[0] for r in data]
    ok = levels == [str(i) for i in range(1, 21)]
    # proficiency bonus pattern
    pb_ok = True
    expect_pb = ['+2']*4 + ['+3']*4 + ['+4']*4 + ['+5']*4 + ['+6']*4
    if len(data) == 20:
        pb_ok = [r[1] for r in data] == expect_pb
    else:
        pb_ok = False
    numeric_ok = True
    for r in data:
        for c in r[3:]:
            if c in ('', '—', '–', '-'):
                continue
            if not re.fullmatch(r'[+\-−]?\d+(\.\d+)?|\d+d\d+|D\d+|\+\d+ ft\.|\d+ ft\.', c):
                # class feature text is column 2 only; later columns should be numeric-ish
                if not re.search(r'\d', c):
                    numeric_ok = False
    status = ok and pb_ok and numeric_ok and len(data) == 20
    print(f"{'PASS' if status else 'FAIL'} {t['title']} page {t['page']} levels={len(data)} pb={pb_ok} numeric={numeric_ok}")
    if not status:
        issues.append(t['title'])

# general checks
bad = []
for t in tables:
    rows = t['rows']
    if not rows:
        bad.append((t['page'], t.get('title'), 'empty'))
        continue
    widths = {len(r['cells']) for r in rows}
    if len(widths) != 1:
        bad.append((t['page'], t.get('title'), f'ragged {sorted(widths)}'))
    for r in rows:
        for c in r['cells']:
            if re.search(r'\b(\w{2,}) \1\b', c['text']):
                bad.append((t['page'], t.get('title'), 'dup ' + c['text'][:60]))
            if '\x00' in c['text']:
                bad.append((t['page'], t.get('title'), 'marker'))

print('tables', len(tables))
print('structural issues', len(bad))
for b in bad[:40]:
    print(' ', b)

# armor category
for t in tables:
    if t.get('title') == 'Armor':
        for r in t['rows']:
            if r.get('category'):
                print('armor category:', r['cells'][0]['text'])

report = {
    'tables': len(tables),
    'class_tables': len(class_tables),
    'class_failures': issues,
    'structural_issues': len(bad),
    'structural_samples': bad[:40],
}
json.dump(report, open(os.path.join(os.path.dirname(__file__), '..', 'source', 'table_check.json'), 'w'), indent=2, ensure_ascii=False)
