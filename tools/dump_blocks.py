import sys, json
sys.path.insert(0, 'tools')
import pymupdf, pdfplumber
from flow import page_items, PDF
from blocks import *
doc = pymupdf.open(PDF); pdf = pdfplumber.open(PDF)
pages = list(map(int, sys.argv[1:])) or list(range(5, 365))
allitems = []
for n in range(5, 365):
    ordered, banners = page_items(doc, pdf, n)
    allitems.append((n, ordered))
lines_all = []
for n, ordered in allitems:
    for it in ordered:
        if it['kind'] == 'line':
            lines_all.append(it['line'])
        elif it['kind'] == 'sidebar':
            lines_all.extend(it['lines'])
vocab, hyph = build_vocab(lines_all)
out = []
for n, ordered in allitems:
    if n not in pages:
        continue
    out.append({'type': 'page', 'page': n})
    buf = []
    def flush():
        global buf
        if buf:
            out.extend(lines_to_blocks(buf, vocab, hyph))
            buf = []
    for it in ordered:
        if it['kind'] == 'line':
            buf.append(it['line'])
        elif it['kind'] == 'table':
            flush()
            out.append(table_block(it, vocab, hyph))
        elif it['kind'] == 'sidebar':
            flush()
            sl = sorted(it['lines'], key=lambda l: (l['x0'] > 300, l['base']))
            out.append({'type': 'sidebar', 'blocks': lines_to_blocks(sl, vocab, hyph, sidebar=True), 'page': n})
    flush()
out = merge_break_continuations(merge_across_tables(split_numbered(merge_continuations(out))))
json.dump(out, open('source/blocks.json', 'w'), ensure_ascii=False, indent=0)
for b in out:
    if b['type'] == 'page':
        if b['page'] in pages:
            print('##### PAGE', b['page'])
        continue
    if b['type'] == 'heading':
        print(f"  H{b['level']}: {b['text']}")
    elif b['type'] in ('p', 'li'):
        print(f"  {b['type']}: " + ''.join(t for t, s in b['runs'])[:300])
    elif b['type'] == 'table':
        print(f"  TABLE {b['title']!r} rows={len(b['rows'])}")
    elif b['type'] == 'sidebar':
        print('  SIDEBAR:')
        for sb in b['blocks']:
            if sb['type'] == 'heading':
                print(f"    H: {sb['text']}")
            else:
                print(f"    {sb['type']}: " + ''.join(t for t, s in sb['runs'])[:200])
