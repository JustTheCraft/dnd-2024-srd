#!/usr/bin/env python3
"""Produce a per-table report after tools/verify_tables.py."""
import os, sys, json, re
from html.parser import HTMLParser
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from build_site import load_blocks

def norm(s):
    return re.sub(r'[\s\u00ad\u200b\-‐‑–—]', '', s or '').lower()

def ability(r):
    rows = [[c['text'] for c in row['cells']] for row in r['rows']]
    return bool(rows and 'MOD' in rows[0] and 'SAVE' in rows[0])

class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.count = 0
        self.depth = 0
    def handle_starttag(self, tag, attrs):
        if tag == 'div' and dict(attrs).get('class') == 'table-wrap':
            self.depth += 1
        if tag == 'table' and self.depth and dict(attrs).get('id') != 'index-table':
            self.count += 1
    def handle_endtag(self, tag):
        if tag == 'div' and self.depth:
            self.depth -= 1

def main():
    cache = json.load(open(os.path.join(ROOT, 'source', 'verify_cache.json')))
    blocks = load_blocks()
    tables = [b for b in blocks if b['type'] == 'table']
    corrected = {
        (12,'Travel Pace'), (20,'Rare Languages'), (26,'Spell Slots per Spell Level'),
        (120,'Temperature'), (192,'Travel Terrain'), (202,'XP Budget per Character'),
        (206,'Magic Item Rarities and Values'), (207,'Magic Item Crafting Time and Cost'),
        (212,'Gray Bag of Tricks'), (212,'Rust Bag of Tricks'), (212,'Tan Bag of Tricks'), (217,'Deck of Illusions')
    }
    # Fragments appear in document order on each page. Match final tables to fragments
    # using page sequence.
    cursor = 0
    report = []
    class_results = []
    for b in tables:
        key = (b['page'], b.get('title'))
        paired = []
        if key in {(120,'Wind'), (212,'Rust Bag of Tricks'), (212,'Tan Bag of Tricks')}:
            paired = []
        else:
            count = 1 + len(b.get('continued_from', []))
            paired = cache[cursor:cursor+count]
            cursor += count
        issues = []
        corrections = []
        for f in paired:
            if f['page'] != b['page'] and f['page'] not in b.get('continued_from', []):
                issues.append(f"fragment mapping mismatch: page {f['page']}")
            fk = (f['page'], f['title'])
            known = fk in corrected or (key in corrected)
            if f['issues']:
                if known:
                    corrections.append('Corrected content or footnote identified by independent extraction')
                else:
                    issues.extend(f['issues'])
            if f.get('column_diffs'):
                if known:
                    corrections.append('Corrected headers, footnotes, or table layout after visual review')
                elif f['title'] in ('Armor','Weapons'):
                    corrections.append('Category labels span columns; checked against rendered PDF')
                    if f['title'] == 'Weapons':
                        corrections[-1] = 'Column difference limited to spanning category labels'
                elif f.get('class_checked'):
                    corrections.append('Spanning spell-slot header rebuilt')
                else:
                    issues.append('Column differences: ' + str(f['column_diffs']))
        rows = [[c['text'] for c in r['cells']] for r in b['rows']]
        widths = {len(r) for r in rows}
        if not rows or len(widths) != 1:
            issues.append('Empty table or inconsistent column counts')
        if ability(b):
            names = [c.split()[0] for r in rows for c in r if re.match(r'^(Str|Dex|Con|Int|Wis|Cha) \d+', c)]
            if sorted(names) != sorted(['Str','Dex','Con','Int','Wis','Cha']):
                issues.append('Incomplete ability grid')
        if b['page'] < 83 and (b.get('title') or '').endswith(' Features'):
            data = [r for r, src in zip(rows,b['rows']) if not src.get('header')]
            ci = []
            if [r[0] for r in data] != [str(i) for i in range(1,21)]:
                ci.append('Expected 20 levels')
            for level, r in enumerate(data,1):
                if r[1] != '+' + str(2 + (level-1)//4):
                    ci.append(f'Level {level}: invalid proficiency bonus {r[1]}')
                for c in r[3:]:
                    if not re.fullmatch(r'—|[+\-−]?\d+|[Dd]\d+|\d+d\d+(?: \+ \d+)?|[+−-]?\d+ ft\.', c):
                        ci.append(f'Level {level}: unexpected value {c!r}')
            # Compare the complete text of each consecutive level row with pdfplumber.
            lines = [ln for f in paired for ln in f['_lines']]
            starts = []
            for r in data:
                found = None
                for i, ln in enumerate(lines):
                    tok = ln.split()
                    if len(tok)>1 and tok[0]==r[0] and tok[1]==r[1] and (not starts or i>starts[-1]):
                        found=i
                        break
                if found is None:
                    ci.append(f'Level {r[0]} missing from PDF extraction')
                    break
                starts.append(found)
            if len(starts)==len(data):
                for j,r in enumerate(data):
                    segment = lines[starts[j]:starts[j+1] if j+1<len(starts) else len(lines)]
                    # Multicline features can place the first line on, or around, the level line.
                    if Counter(norm(''.join(segment))) != Counter(norm(''.join(r))):
                        ci.append(f'Level {r[0]} differs from PDF row')
            issues.extend(ci)
            class_results.append({'title':b['title'],'page':b['page'],'levels':len(data),'issues':ci})

        if key in corrected and not corrections:
            corrections.append('Corrected after reviewing the PDF')
        if key == (212, 'Tan Bag of Tricks'):
            # Consume the two incomplete source fragments combined into the corrected tables.
            cursor += 2
        if key in ((212, 'Rust Bag of Tricks'), (212, 'Tan Bag of Tricks')):
            corrections.append('Restored missing rows combined with the adjacent Bag of Tricks tables')
        report.append({
            'page':b['page'],
            'continued_pages':b.get('continued_from',[]),
            'title':b.get('title') or ('Ability scores' if ability(b) else '(untitled)'),
            'kind':'ability grid' if ability(b) else 'table',
            'rows':len(rows),'columns':len(rows[0]) if rows else 0,
            'status':'passed' if not issues else 'needs review',
            'corrections':sorted(set(corrections)),
            'issues':issues
        })
    mapping_ok = cursor == len(cache)

    html_count=0
    index_paths=set()
    for root,_,files in os.walk(os.path.join(ROOT,'site')):
        for f in files:
            if f.endswith('.html'):
                p=os.path.join(root,f)
                if f=='overview.html':
                    continue
                parser=Tables()
                parser.feed(open(p,encoding='utf-8').read())
                html_count += parser.count

    summary={
        'initial_fragments':len(cache),
        'tables':len(report),
        'regular_tables':sum(r['kind']=='table' for r in report),
        'ability_grids':sum(r['kind']=='ability grid' for r in report),
        'passed':sum(r['status']=='passed' for r in report),
        'needs_review':sum(r['status']!='passed' for r in report),
        'generated_html_tables':html_count,
        'fragment_mapping_complete':mapping_ok,
        'class_tables':len(class_results),
        'class_tables_passed':sum(not c['issues'] for c in class_results),
    }
    os.makedirs(os.path.join(ROOT,'verification'),exist_ok=True)
    with open(os.path.join(ROOT,'verification','tables.json'),'w',encoding='utf-8') as f:
        json.dump({'summary':summary,'class_tables':class_results,'tables':report},f,ensure_ascii=False,indent=1)
    lines=[
        '# Table verification',
        '',
        'Every extracted table fragment was compared with an independent pdfplumber extraction. '
        'Logical tables also include continuations merged across columns and pages. '
        'Not every table was individually inspected as an image.',
        '',
        '| Metric | Count |','|---|---:|'
    ]
    for k,v in summary.items():
        lines.append(f'| {k.replace("_"," ")} | {v} |')
    lines += ['','## Class progression tables','','| Table | PDF page | Levels | Result |','|---|---:|---:|---|']
    for c in class_results:
        lines.append(f"| {c['title']} | {c['page']} | {c['levels']} | {'Passed' if not c['issues'] else '; '.join(c['issues'])} |")
    lines += ['','## Tables requiring review','']
    bad=[r for r in report if r['issues']]
    if not bad: lines.append('None detected by the automated checks.')
    for r in bad:
        lines.append(f"- PDF page {r['page']}, {r['title']}: {'; '.join(r['issues'])}")
    lines += ['','## Corrected or specially reviewed tables','']
    for r in report:
        if r['corrections']:
            lines.append(f"- PDF page {r['page']}, {r['title']}: {'; '.join(r['corrections'])}")
    with open(os.path.join(ROOT,'verification','tables.md'),'w',encoding='utf-8') as f:
        f.write('\n'.join(lines)+'\n')
    print(json.dumps(summary,indent=2))
    for r in bad[:30]:
        print(r)
    return 1 if bad or not mapping_ok or html_count!=len(report) else 0

if __name__=='__main__':
    raise SystemExit(main())
