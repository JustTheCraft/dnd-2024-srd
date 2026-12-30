"""Post-processing for reconstructed tables: category rows, two-line headers, continuations."""
import re

def fix_category_rows(blocks):
    for b in blocks:
        if b['type'] != 'table':
            continue
        for r in b['rows']:
            cells = r['cells']
            if len(cells) >= 3 and cells[0]['italic'] and cells[1]['text'] and all(not c['text'] for c in cells[2:]) and not re.match(r'^[\d+\-−]', cells[1]['text']):
                cells[0]['text'] = (cells[0]['text'] + ' ' + cells[1]['text']).strip()
                cells[1]['text'] = ''
                r['category'] = True
            elif len(cells) >= 2 and cells[0]['italic'] and cells[0]['text'] and all(not c['text'] for c in cells[1:]):
                r['category'] = True
    return blocks

def split_header_lines(blocks):
    """Class tables have a two-line header: a spanning 'Spell Slots per Spell Level'
    label sits above the slot-level numbers. Rebuild both header rows explicitly."""
    for b in blocks:
        if b['type'] != 'table' or not b['rows'] or not b['rows'][0]['header']:
            continue
        hdr = b['rows'][0]
        texts = [c['text'] for c in hdr['cells']]
        if not any('—' in t for t in texts):
            continue
        # slot columns are the trailing columns whose header text is a number,
        # a dashed label fragment, or a fragment plus number
        start = None
        for i, t in enumerate(texts):
            tt = t.replace('—', ' ').strip()
            if i >= 3 and (tt.isdigit() or '—' in t):
                start = i
                break
        if start is None:
            continue
        n = len(texts) - start
        top = texts[:start] + ['Spell Slots per Spell Level'] + [''] * (n - 1)
        bottom = [''] * start + [str(k) for k in range(1, n + 1)]
        hdr['cells'] = [{'text': t, 'italic': False, 'fonts': []} for t in top]
        hdr['span'] = {'start': start, 'count': n}
        b['rows'].insert(1, {'cells': [{'text': t, 'italic': False, 'fonts': []} for t in bottom], 'header': True})
    return blocks

def merge_table_continuations(blocks):
    out = []
    for b in blocks:
        if b['type'] == 'table' and not b.get('title'):
            j = len(out) - 1
            while j >= 0 and out[j]['type'] == 'page':
                j -= 1
            if j >= 0 and out[j]['type'] == 'table':
                prev = out[j]
                h1 = [c['text'] for c in prev['rows'][0]['cells']]
                h2 = [c['text'] for c in b['rows'][0]['cells']]
                if h1 == h2 and len(h1) == len(h2):
                    rows = b['rows'][1:] if b['rows'][0]['header'] or h2 == h1 else b['rows']
                    # repeated header row: drop it
                    if b['rows'] and [c['text'] for c in b['rows'][0]['cells']] == h1:
                        rows = b['rows'][1:]
                    prev['rows'].extend(rows)
                    prev.setdefault('continued_from', []).append(b['page'])
                    continue
        out.append(b)
    return out

def fix_tables(blocks):
    blocks = fix_category_rows(blocks)
    blocks = split_header_lines(blocks)
    blocks = merge_table_continuations(blocks)
    return blocks
