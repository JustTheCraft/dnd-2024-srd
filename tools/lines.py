import pymupdf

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
            if base > 735:
                continue
            lines.append({'page': pno, 'x0': x0, 'x1': x1, 'base': base, 'top': min(s['bbox'][1] for s in l['spans']),
                          'bottom': max(s['bbox'][3] for s in l['spans']),
                          'text': text, 'spans': spans, 'font': spans[0]['f'], 'size': spans[0]['sz']})
    return lines
