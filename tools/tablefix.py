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

def apply_verified_corrections(blocks):
    """Corrections confirmed against the rendered PDF during the second pass."""
    import copy

    def cell(text):
        return {'text': text, 'italic': False, 'fonts': []}

    def header(label, start, columns):
        top = [label if i == 0 else '' for i in range(len(columns) + start)]
        top[start] = label
        return [
            {'cells': [cell(t) for t in top], 'header': True, 'span': {'start': start, 'count': len(columns)}},
            {'cells': [cell('')] * start + [cell(c) for c in columns], 'header': True},
        ]

    footnotes = {
        (20, 'Rare Languages'): ['*Primordial includes the Aquan, Auran, Ignan, and Terran dialects. Creatures that know one of these dialects can communicate with those that know a different one.'],
        (192, 'Travel Terrain'): ['*Appropriate equipment (such as skis) is necessary to keep up a Fast pace in Arctic terrain.', '†Characters’ rate of travel while waterborne depends on the vehicle carrying them; see “Vehicles.”'],
        (206, 'Magic Item Rarities and Values'): ['*Halve the value for a consumable item other than a Spell Scroll. The value of a Spell Scroll is double what it costs to scribe the scroll (as specified in the “Scribing Spell Scrolls” section of “Equipment”).'],
        (207, 'Magic Item Crafting Time and Cost'): ['*The time and cost are halved for a consumable item other than a Spell Scroll, whose crafting time and cost are given in “Equipment.”'],
        (217, 'Deck of Illusions'): ['*Stat blocks for these creatures (except the card drawer) appear in “Monsters.”'],
    }

    out = []
    for b in blocks:
        if b['type'] != 'table':
            out.append(b)
            continue
        key = (b['page'], b.get('title'))
        if b['page'] == 212 and b.get('title') in ('Rust Bag of Tricks', 'Tan Bag of Tricks'):
            # These fragments are restored together with the Gray Bag of Tricks table.
            continue
        if key in footnotes:
            if not any(c['text'].startswith('*') for c in b['rows'][-1]['cells']):
                raise ValueError(f'Expected footnote in {key}')
            b['rows'].pop()
            for note in footnotes[key]:
                b['rows'].append({'cells': [cell(note)] + [cell('') for _ in b['rows'][0]['cells'][1:]],
                                  'header': False, 'footnote': True})
        if key == (12, 'Travel Pace'):
            h = header('Distance Traveled Per …', 1, ['Minute', 'Hour', 'Day'])
            h[0]['cells'][0] = cell('Pace')
            b['rows'][:1] = h
        elif key == (202, 'XP Budget per Character'):
            h = header('Encounter Difficulty', 1, ['Low', 'Moderate', 'High'])
            h[0]['cells'][0] = cell('Party’s Level')
            b['rows'][:1] = h
        elif key == (26, 'Spell Slots per Spell Level'):
            b['title'] = 'Multiclass Spellcaster: Spell Slots per Spell Level'
        elif key == (120, 'Temperature'):
            other = copy.deepcopy(b)
            b['rows'] = [dict(r, cells=r['cells'][:2]) for r in b['rows']]
            other['title'] = 'Wind'
            other['rows'] = [dict(r, cells=r['cells'][3:5]) for r in other['rows'] if any(c['text'] for c in r['cells'][3:5])]
            b['panels'] = other['panels'] = 1
            out.extend([b, other])
            continue
        elif key == (212, 'Gray Bag of Tricks'):
            pairs = [
                ('Gray Bag of Tricks', [1, 1], [('Weasel','Panther'),('Giant Rat','Giant Badger'),('Badger','Dire Wolf'),('Boar','Giant Elk')]),
                ('Rust Bag of Tricks', None, [('Rat','Giant Goat'),('Owl','Giant Boar'),('Mastiff','Lion'),('Goat','Brown Bear')]),
                ('Tan Bag of Tricks', None, [('Jackal','Black Bear'),('Ape','Giant Weasel'),('Baboon','Giant Hyena'),('Axe Beak','Tiger')]),
            ]
            for title, _, data in pairs:
                t = copy.deepcopy(b)
                t['title'] = title
                rows = [['1d8', 'Creature'], [''][:0]]
                t['panels'] = 1
                vals = [['1d8', 'Creature'] for _ in range(1)]
                for i, (left, right) in enumerate(data):
                    vals.append([str(i + 1), left])
                for i, (left, right) in enumerate(data):
                    vals.append([str(i + 5), right])
                t['rows'] = [{'cells': [cell(c) for c in row], 'header': i == 0} for i, row in enumerate(vals)]
                out.append(t)
            continue
        # Remove entirely empty trailing columns left by unused side panels.
        while b['rows'] and len(b['rows'][0]['cells']) > 1 and not any(r.get('span') for r in b['rows']):
            if all(not r['cells'][-1]['text'] for r in b['rows']):
                for r in b['rows']:
                    r['cells'].pop()
            else:
                break
        out.append(b)
    return out

def fix_tables(blocks):
    blocks = fix_category_rows(blocks)
    blocks = split_header_lines(blocks)
    blocks = merge_table_continuations(blocks)
    blocks = apply_verified_corrections(blocks)
    return blocks
