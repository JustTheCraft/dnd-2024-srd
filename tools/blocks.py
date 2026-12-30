
"""Turn the reading-order flow into structured blocks (headings, paragraphs, lists, tables...)."""
import re, sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf, pdfplumber
from flow import page_items, line_runs, PDF
from cells import cell_text

def style_of(font):
    if 'Bold' in font and 'Italic' in font:
        return 'bi'
    if 'Bold' in font or 'SemiBold' in font:
        return 'b'
    if 'Italic' in font:
        return 'i'
    return ''

def heading_level(ln):
    f, sz = ln['font'], ln['size']
    if f.startswith('GillSans-SemiBold') and not f.startswith('GillSans-SemiBold-SC') or f.startswith('GillSans-SemiBold-SC'):
        if sz >= 26: return 1
        if sz >= 18: return 2
        if abs(sz - 14.8) < 0.2: return 'stat'
        if abs(sz - 14.0) < 0.2: return 3
        if abs(sz - 12.0) < 0.2: return 4
    return None

def is_sidebar_heading(ln):
    return ln['font'].startswith('GillSans-Bold-SC')

def runs_of_line(ln):
    runs = []
    for s in ln['spans']:
        st = style_of(s['f'])
        t = s['t'].replace('\u00a0', ' ').replace('\u200b', '')
        if runs and runs[-1][1] == st:
            runs[-1][0] += t
        else:
            runs.append([t, st])
    return runs

def merge_runs(runs):
    out = []
    for t, st in runs:
        if not t:
            continue
        if out and out[-1][1] == st:
            out[-1][0] += t
        else:
            out.append([t, st])
    return out

def join_line(runs, new_runs, new_line_text):
    """Append a continuation line's runs to paragraph runs, handling hyphenation."""
    if not runs:
        return merge_runs(new_runs)
    last = runs[-1][0]
    stripped = last.rstrip()
    if stripped.endswith('\u00ad'):
        runs[-1][0] = stripped[:-1]
        joiner = ''
    elif stripped.endswith('-') and len(stripped) > 1 and stripped[-2].isalpha():
        joiner = None  # decide later
    else:
        joiner = ' '
    if joiner is None:
        runs.append(['\u0000', 'HY'])  # hyphen marker
    elif joiner == ' ':
        if not last.endswith(' '):
            runs[-1][0] = last + ' '
    else:
        runs[-1][0] = stripped
    for r in new_runs:
        runs.append(list(r))
    return merge_runs(runs)

def build_vocab(all_lines):
    vocab = set()
    hyph = set()
    for ln in all_lines:
        t = ln['text'].replace('\u00a0', ' ')
        for w in re.findall(r"[A-Za-z][A-Za-z’'\-]*", t):
            w = w.strip("-’'")
            if not w:
                continue
            vocab.add(w.lower())
            if '-' in w:
                hyph.add(w.lower())
    return vocab, hyph

def resolve_hyphens(runs, vocab, hyph):
    # runs contain '\u0000' markers where a line-break hyphen occurred
    out = []
    i = 0
    text_parts = []
    # flatten
    flat = []
    for t, st in runs:
        flat.append([t, st])
    res = []
    for idx, (t, st) in enumerate(flat):
        if '\u0000' not in t:
            res.append([t, st]); continue
        # marker at end of this run's text (it was appended as separate run ['\u0000',''])
        res.append([t, st])
    # simpler: process sequentially
    res = []
    pending_hyphen = False
    for t, st in flat:
        if st == 'HY':
            pending_hyphen = True
            continue
        if pending_hyphen and res:
            prev = res[-1][0]
            # previous ends with '-'
            left = re.search(r"([A-Za-z]+)-$", prev)
            right = re.match(r"([A-Za-z]+)", t)
            keep = False
            if left and right:
                lw, rw = left.group(1).lower(), right.group(1).lower()
                joined = lw + rw
                hy = lw + '-' + rw
                if hy in hyph and joined not in vocab:
                    keep = True
                elif joined in vocab:
                    keep = False
                elif hy in hyph:
                    keep = True
                elif rw in ('and', 'or') :
                    keep = True
                else:
                    keep = not t[:1].islower()
            else:
                keep = True
            if keep:
                res[-1][0] = prev + t
            else:
                res[-1][0] = prev[:-1] + t
            pending_hyphen = False
            res[-1][1] = res[-1][1]
            # style: if styles differ, keep separate
            if st != res[-1][1]:
                # move appended text? acceptable to keep prev style for joined word
                pass
            continue
        res.append([t, st])
    return merge_runs(res)

def clean_runs(runs):
    out = []
    for t, st in runs:
        t = t.replace('\t', ' ').replace('\u00ad', '')
        t = re.sub(r' {2,}', ' ', t)
        out.append([t, st])
    if out:
        out[0][0] = out[0][0].lstrip()
        out[-1][0] = out[-1][0].rstrip()
    return [r for r in out if r[0]]

def table_block(it, vocab, hyph):
    rt = it['table']
    rows = []
    for r in rt['rows']:
        cells = []
        for c in r['cells']:
            if c is None:
                continue
            txt = cell_text(c)
            # fonts in cell
            fonts = set()
            for part in c:
                for w in part[3]:
                    fonts.add(w['f'])
            cells.append({'text': txt, 'italic': bool(fonts) and all('Italic' in f for f in fonts), 'fonts': sorted(fonts)})
        key = r['key']
        is_header = key == ('header', -1)
        rows.append({'cells': cells, 'header': is_header})
    edges = rt['edges']
    gutter_cols = [i for i, e in enumerate(edges) if e is None]
    return {'type': 'table', 'title': rt['title'], 'rows': rows, 'page': it['page'],
            'panels': rt.get('panels', 1), 'edges': edges, 'x0': it['x0'], 'x1': it['x1']}

def lines_to_blocks(lines, vocab, hyph, sidebar=False):
    blocks = []
    cur = None
    prev = None
    def close():
        nonlocal cur
        if cur:
            cur['runs'] = clean_runs(resolve_hyphens(cur['runs'], vocab, hyph))
            blocks.append(cur)
            cur = None
    for ln in lines:
        text = ln['text']
        f, sz = ln['font'], ln['size']
        hl = heading_level(ln)
        runs = runs_of_line(ln)
        stripped = text.strip()
        if hl and not sidebar:
            close()
            blocks.append({'type': 'heading', 'level': hl, 'text': stripped, 'page': ln['page'], 'font': f, 'size': sz})
            prev = ln
            continue
        if sidebar and is_sidebar_heading(ln):
            close()
            blocks.append({'type': 'heading', 'level': 'sb', 'text': stripped, 'page': ln['page']})
            prev = ln
            continue
        if f == 'GillSans' and abs(sz - 12.0) < 0.1 and not sidebar:
            close()
            blocks.append({'type': 'heading', 'level': 'sbhead', 'text': stripped, 'page': ln['page']})
            prev = ln
            continue
        if f == 'GillSans' and abs(sz - 10.0) < 0.1 and not sidebar and len(stripped) < 40 and ',' not in stripped and stripped[:1].isalpha() and stripped[:1].isupper():
            close()
            blocks.append({'type': 'heading', 'level': 5, 'text': stripped, 'page': ln['page']})
            prev = ln
            continue
        # stat block name? handled by heading
        is_bullet = stripped.startswith('•')
        starts_tab = text.startswith('\t') or text.startswith(' \t')
        new_para = False
        if cur is None:
            new_para = True
        elif is_bullet:
            new_para = True
        elif starts_tab:
            new_para = True
        elif prev is not None and ln['page'] == prev['page'] and ln['base'] - prev['base'] > 17 and ln['x0'] < 300 and prev['x0'] < 300 or (prev is not None and ln['page'] == prev['page'] and ln['base'] - prev['base'] > 17 and ln['x0'] >= 300 and prev['x0'] >= 300):
            new_para = True
        elif prev is not None and style_family(prev) != style_family(ln):
            new_para = True
        if new_para:
            close()
            kind = 'li' if is_bullet else 'p'
            if is_bullet:
                runs = strip_bullet(runs)
            cur = {'type': kind, 'runs': merge_runs(runs), 'page': ln['page'], 'font': f, 'size': sz, 'x0': ln['x0']}
        else:
            if cur['type'] == 'li' and is_bullet:
                pass
            cur['runs'] = join_line(cur['runs'], runs, text)
        prev = ln
    close()
    return blocks

def style_family(ln):
    f = ln['font']
    if f.startswith('Optima'):
        return 'optima'
    if f.startswith('Cambria'):
        return 'cambria'
    if f.startswith('GillSans'):
        return 'gill'
    return f

def strip_bullet(runs):
    runs = [list(r) for r in runs]
    if runs:
        runs[0][0] = runs[0][0].lstrip().lstrip('•').lstrip('\t').lstrip()
    return runs

def _text(b):
    return ''.join(t for t, s in b.get('runs', []))

def merge_continuations(blocks):
    out = []
    for b in blocks:
        if b['type'] in ('p', 'li'):
            # find previous paragraph-like block, skipping page markers and sidebars
            j = len(out) - 1
            skipped = []
            while j >= 0 and out[j]['type'] in ('page', 'sidebar'):
                skipped.append(out[j]); j -= 1
            if j >= 0 and out[j]['type'] in ('p', 'li'):
                prev = out[j]
                pt = _text(prev).rstrip()
                nt = _text(b).lstrip()
                if pt and nt and pt[-1] not in '.!?:;”’' and (nt[0].islower() or nt[0] in '(+−–-0123456789'):
                    # don't merge if previous is a formula line
                    if '=' not in pt[-40:] or pt.endswith(','):
                        runs = [list(r) for r in prev['runs']]
                        if runs and not runs[-1][0].endswith(' '):
                            runs[-1][0] += ' '
                        runs.extend([list(r) for r in b['runs']])
                        prev['runs'] = merge_runs(runs)
                        continue
        out.append(b)
    return out

def split_numbered(blocks):
    out = []
    for b in blocks:
        if b['type'] == 'p':
            runs = b['runs']
            text = _text(b)
            # split "1: ... 2: ..." numbered steps when runs start with bold number
            if re.match(r'^\d+:\s', text) and runs and runs[0][1] == 'b':
                # find positions in concatenated text where bold run starts with "N:"
                pieces = []
                cur = []
                pos = 0
                for t, st in runs:
                    if st == 'b' and re.match(r'^\d+:', t.lstrip()) and cur and pos > 0:
                        pieces.append(cur); cur = []
                    cur.append([t, st]); pos += len(t)
                if cur:
                    pieces.append(cur)
                if len(pieces) > 1:
                    for p in pieces:
                        nb = dict(b); nb['runs'] = clean_runs(p); nb['type'] = 'ol'
                        out.append(nb)
                    continue
                b = dict(b); b['type'] = 'ol'
        out.append(b)
    return out


def merge_across_tables(blocks):
    out = list(blocks)
    i = 0
    while i < len(out):
        b = out[i]
        if b['type'] in ('p', 'li', 'ol'):
            pt = _text(b).rstrip()
            if pt and pt[-1] not in '.!?:;”’' and '=' not in pt[-40:]:
                j = i + 1
                while j < len(out) and out[j]['type'] in ('page', 'sidebar', 'table'):
                    j += 1
                if j > i + 1 and j < len(out) and out[j]['type'] in ('p', 'li') and any(out[k]['type'] == 'table' for k in range(i + 1, j)):
                    nt = _text(out[j]).lstrip()
                    if nt and (nt[0].islower() or nt[0] in '(0123456789'):
                        runs = [list(r) for r in b['runs']]
                        if runs and not runs[-1][0].endswith(' '):
                            runs[-1][0] += ' '
                        runs.extend([list(r) for r in out[j]['runs']])
                        b['runs'] = merge_runs(runs)
                        del out[j]
                        continue
        i += 1
    return out


def merge_break_continuations(blocks):
    out = list(blocks)
    i = 0
    while i < len(out):
        b = out[i]
        if b['type'] in ('p', 'li', 'ol'):
            pt = _text(b).rstrip()
            if pt and pt[-1] not in '.!?:;”’' and '=' not in pt[-40:]:
                j = i + 1
                while j < len(out) and out[j]['type'] in ('page', 'sidebar'):
                    j += 1
                if j > i + 1 and j < len(out) and out[j]['type'] in ('p',) and b['type'] in ('p',):
                    runs = [list(r) for r in b['runs']]
                    if runs and not runs[-1][0].endswith(' '):
                        runs[-1][0] += ' '
                    runs.extend([list(r) for r in out[j]['runs']])
                    b['runs'] = merge_runs(runs)
                    del out[j]
                    continue
        i += 1
    return out
