"""Apply durable homebrew spell overrides after SRD pages have been parsed."""
import copy, glob, json, os, re

FIELDS = {
    'name', 'level', 'school', 'classes', 'casting_time', 'range',
    'components', 'duration', 'ritual', 'concentration', 'description',
    'higher_levels',
}
ALIASES = {
    'casting': 'casting_time',
    'higher_level': 'higher_levels',
    'cantrip_upgrade': 'higher_levels',
}
HEADER = re.compile(r'^\s*(?:Level (\d+) (\w+) \(([^)]*)\)|(\w+) Cantrip \(([^)]*)\))')
DURATION = re.compile(
    r'(?:Concentration\s*,?\s*up to\s+)?(?:Up to\s+)?'
    r'(?:Instantaneous|Until dispelled(?: or triggered)?|\d+ (?:rounds?|minutes?|hours?|days?)|Special)',
    re.I,
)
HIGHER = re.compile(r'^\s*(Cantrip Upgrade|Using a Higher-Level Spell Slot)\.\s*')
BADGE = '<span class="homebrew-badge">Homebrew</span>'


def sort_name(name):
    return name.lower().replace('’', '').replace("'", '')


def runs_text(runs):
    return ''.join(r[0] for r in runs)


def slice_runs(runs, start, end=None):
    out, pos = [], 0
    for text, style in runs:
        a, b = pos, pos + len(text)
        pos = b
        lo = max(start, a)
        hi = b if end is None else min(end, b)
        if lo < hi:
            out.append([text[lo - a:hi - a], style])
    return out


def para(text, style=''):
    return {'type': 'p', 'runs': [[text, style]]}


def inline(text):
    runs = []
    pos = 0
    pattern = re.compile(r'\*\*\*(.+?)\*\*\*|\*\*(.+?)\*\*|\*([^*\n]+?)\*')
    for m in pattern.finditer(text):
        if m.start() > pos:
            runs.append([text[pos:m.start()], ''])
        for group, style in ((1, 'bi'), (2, 'b'), (3, 'i')):
            if m.group(group) is not None:
                runs.append([m.group(group), style])
        pos = m.end()
    if pos < len(text):
        runs.append([text[pos:], ''])
    return runs


def text_blocks(value):
    if value is None:
        return []
    parts = []
    chunks = [value] if isinstance(value, str) else value
    for chunk in chunks:
        buf = []

        def flush():
            if buf:
                parts.append({'type': 'p', 'runs': inline(' '.join(buf))})
                buf.clear()

        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                flush()
                continue
            bullet = re.match(r'^[-*]\s+(.*)$', line)
            numbered = re.match(r'^\d+[.)]\s+(.*)$', line)
            if bullet or numbered:
                flush()
                parts.append({
                    'type': 'li' if bullet else 'ol',
                    'runs': inline((bullet or numbered).group(1)),
                })
            else:
                buf.append(line)
        flush()
    return parts


def parse_spell(p, block_text):
    blocks = p['blocks']
    if len(blocks) < 2 or blocks[1]['type'] != 'p':
        raise ValueError('Cannot read spell header: ' + p['title'])
    first = blocks[1]['runs']
    text = runs_text(first)
    m = HEADER.match(text)
    if not m:
        raise ValueError('Cannot read spell header: ' + p['title'])
    classes_text = m.group(3) if m.group(1) is not None else m.group(5)
    meta = {
        'name': p['title'],
        'level': m.group(1) if m.group(1) is not None else '0',
        'school': m.group(2) if m.group(1) is not None else m.group(4),
        'classes': [c.strip() for c in classes_text.split(',') if c.strip()],
    }
    if 'Casting Time:' in text:
        cast_index = 1
        cast_runs = slice_runs(first, text.index('Casting Time:'))
    elif len(blocks) > 2 and blocks[2]['type'] == 'p' and 'Casting Time:' in block_text(blocks[2]):
        cast_index = 2
        cast_runs = blocks[2]['runs']
    else:
        raise ValueError('Cannot read casting details: ' + p['title'])

    cast = runs_text(cast_runs)
    def grab(label, nxt):
        mm = re.search(label + r':\s*(.*?)(?=\s+(?:' + nxt + r'):|$)', cast)
        return mm.group(1).strip() if mm else ''

    meta['casting_time'] = grab('Casting Time', 'Range|Components?|Duration')
    meta['range'] = grab('Range', 'Components?|Duration')
    meta['components'] = grab('Components?', 'Duration')
    di = cast.find('Duration:')
    if di < 0:
        raise ValueError('Cannot read duration: ' + p['title'])
    start = di + len('Duration:')
    while start < len(cast) and cast[start].isspace():
        start += 1
    dm = DURATION.match(cast, start)
    if not dm:
        raise ValueError('Cannot parse duration for %s: %s' % (p['title'], cast[start:]))
    meta['duration'] = dm.group(0).strip()
    meta['ritual'] = 'Ritual' in meta['casting_time']
    meta['concentration'] = meta['duration'].startswith('Concentration')

    body = copy.deepcopy(blocks[cast_index + 1:])
    rest = dm.end()
    while rest < len(cast) and cast[rest].isspace():
        rest += 1
    if rest < len(cast):
        body.insert(0, {'type': 'p', 'runs': slice_runs(cast_runs, rest)})

    hi = next((i for i, b in enumerate(body)
               if b['type'] == 'p' and HIGHER.match(block_text(b))), None)
    if hi is None:
        description, higher, appendix = body, [], []
    else:
        description = body[:hi]
        higher = [body[hi]]
        appendix = body[hi + 1:]
    return meta, description, higher, appendix, cast_index


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('Duplicate JSON key: ' + k)
        out[k] = v
    return out


def validate(change, filename):
    def fail(msg):
        raise ValueError(f'{filename}: {msg}')

    if 'name' in change and (not isinstance(change['name'], str) or not change['name'].strip()
                             or not re.search(r'[a-zA-Z0-9]', change['name'])):
        fail('name must be a nonempty string containing letters or numbers')
    for f in ('school', 'casting_time', 'range', 'components', 'duration'):
        if f in change and (not isinstance(change[f], str) or not change[f].strip()):
            fail(f + ' must be a nonempty string')
    if 'level' in change:
        v = change['level']
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 9:
            fail('level must be an integer from 0 (cantrip) to 9')
    if 'classes' in change:
        v = change['classes']
        if not isinstance(v, list) or any(not isinstance(c, str) or not c.strip() or re.search(r'[,()]', c) for c in v):
            fail('classes must be a list of class names')
    for f in ('ritual', 'concentration'):
        if f in change and not isinstance(change[f], bool):
            fail(f + ' must be true or false')
    for f in ('description', 'higher_levels'):
        if f in change:
            v = change[f]
            valid = isinstance(v, str) or (isinstance(v, list) and all(isinstance(x, str) for x in v))
            if f == 'higher_levels' and v is None:
                valid = True
            if not valid:
                fail(f + ' must be a string or a list of paragraphs (higher_levels may also be null)')


def base_duration(d):
    m = re.match(r'^Concentration\s*,?\s*(?:up to\s+)?(.*)$', d.strip(), re.I)
    return m.group(1).strip() if m else d.strip()


def base_casting(c):
    return re.sub(r'\s+or\s+Ritual\b', '', c.strip(), flags=re.I).strip()


def has_material(components):
    return bool(re.search(r'\bM\b', components.split('(')[0]))


def higher_label(level):
    return 'Cantrip Upgrade.' if str(level) == '0' else 'Using a Higher-Level Spell Slot.'


def make_higher(value, level):
    blocks = text_blocks(value)
    if not blocks:
        return []
    if blocks[0]['type'] != 'p':
        blocks.insert(0, {'type': 'p', 'runs': []})
    runs = blocks[0]['runs']
    m = HIGHER.match(runs_text(runs))
    if m:
        runs = slice_runs(runs, m.end())
    if runs:
        runs[0] = [runs[0][0].lstrip(), runs[0][1]]
    blocks[0]['runs'] = [[higher_label(level), 'bi']] + ([[' ' + runs[0][0], runs[0][1]]] + runs[1:] if runs else [])
    return blocks


def relabel_higher(blocks, level):
    if not blocks:
        return blocks
    out = copy.deepcopy(blocks)
    runs = out[0]['runs']
    m = HIGHER.match(runs_text(runs))
    if m and m.group(1) + '.' != higher_label(level):
        rest = slice_runs(runs, m.end())
        out[0]['runs'] = [[higher_label(level), 'bi']] + ([[' ' + rest[0][0], rest[0][1]]] + rest[1:] if rest else [])
    return out


def update_special(value, meta, changes):
    before = [x.strip() for x in value.split(',') if x.strip() in ('C', 'R', 'M')]
    flags = set(before)
    for flag, field, text_field in (
        ('C', 'concentration', 'duration'),
        ('R', 'ritual', 'casting_time'),
    ):
        if field in changes or text_field in changes:
            if meta[field]:
                flags.add(flag)
            else:
                flags.discard(flag)
    if 'components' in changes and not has_material(meta['components']):
        flags.discard('M')
    if flags == set(before):
        return value
    return ', '.join(f for f in ('C', 'R', 'M') if f in flags) or '—'


def update_class_lists(pages, records):
    tables = {}
    class_pages = {}
    seen = set()
    for p in pages:
        for b in p['blocks']:
            if b['type'] != 'table' or not b.get('rows') or id(b) in seen:
                continue
            if [c['text'] for c in b['rows'][0]['cells']] != ['Spell', 'School', 'Special']:
                continue
            m = re.search(r'Level (\d+) (.+) Spells', b.get('title') or '')
            if not m:
                continue
            seen.add(id(b))
            tables.setdefault((m.group(2), m.group(1)), b)
            class_pages.setdefault(m.group(2), p)

    def insert(cls, level, row):
        key = (cls, str(level))
        if key not in tables:
            if cls not in class_pages:
                print(f'Warning: no class spell list found for {cls}; {row["cells"][0]["text"]} remains in the spell index.')
                return
            title = (f'Cantrips (Level 0 {cls} Spells)' if str(level) == '0'
                     else f'Level {level} {cls} Spells')
            table = {'type': 'table', 'title': title, 'rows': [{
                'header': True,
                'cells': [{'text': t} for t in ('Spell', 'School', 'Special')],
            }]}
            class_pages[cls]['blocks'].append(table)
            tables[key] = table
        tables[key]['rows'].append(row)

    pending = []
    affected = set()
    for (cls, level), table in list(tables.items()):
        kept = []
        for row in table['rows']:
            if row.get('header') or len(row['cells']) != 3:
                kept.append(row)
                continue
            old = row['cells'][0]['text'].strip()
            rec = records.get(old)
            if rec is None:
                kept.append(row)
                continue
            affected.add((cls, level))
            if rec['deleted']:
                continue
            new = rec['meta']
            original = rec['original_meta']
            if cls in original['classes'] and cls not in new['classes']:
                continue
            row = copy.deepcopy(row)
            row['cells'][0]['text'] = new['name']
            row['cells'][1]['text'] = new['school']
            row['cells'][2]['text'] = update_special(row['cells'][2]['text'], new, rec['changes'])
            if level != new['level']:
                pending.append((cls, new['level'], row))
            else:
                kept.append(row)
        table['rows'] = kept

    for old, rec in records.items():
        if rec['deleted']:
            continue
        new = rec['meta']
        for cls in new['classes']:
            if cls in rec['original_meta']['classes']:
                continue
            flags = []
            if new['concentration']:
                flags.append('C')
            if new['ritual']:
                flags.append('R')
            materials = new['components']
            if has_material(materials) and re.search(r'\bGP\b|consum', materials):
                flags.append('M')
            row = {'header': False, 'cells': [
                {'text': new['name'], 'italic': True},
                {'text': new['school']},
                {'text': ', '.join(flags) or '—'},
            ]}
            pending.append((cls, new['level'], row))

    for cls, level, row in pending:
        insert(cls, level, row)
        affected.add((cls, str(level)))

    for key in affected:
        table = tables.get(key)
        if table is None:
            continue
        indices = [i for i, r in enumerate(table['rows'])
                   if not r.get('header') and not r.get('category') and not r.get('footnote')]
        ordered = sorted((table['rows'][i] for i in indices),
                         key=lambda r: sort_name(r['cells'][0]['text']))
        for i, row in zip(indices, ordered):
            table['rows'][i] = row


def load_overrides(root, spells, slugify):
    folder = os.path.join(root, 'homebrew', 'spells')
    loaded = []
    if not os.path.isdir(folder):
        return loaded
    by_slug = {os.path.basename(p['path'])[:-5]: p for p in spells}
    seen = set()
    for path in sorted(glob.glob(os.path.join(folder, '*'))):
        if not os.path.isfile(path):
            continue
        filename = os.path.relpath(path, root)
        base = os.path.basename(path)
        if base.startswith('.') or base == 'README.md':
            continue
        if not base.endswith('.json'):
            raise ValueError(f'{filename}: homebrew spell files must use the .json extension')
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f, object_pairs_hook=unique_object)
        except (ValueError, OSError) as e:
            raise ValueError(f'{filename}: {e}') from e
        if not isinstance(data, dict):
            raise ValueError(f'{filename}: expected a JSON object')
        original = data.pop('original', None)
        if original is not None:
            if not isinstance(original, str):
                raise ValueError(f'{filename}: original must be the original SRD spell name')
            matches = [p for p in spells if p['title'] == original]
            if len(matches) != 1:
                raise ValueError(f'{filename}: unknown original spell {original!r}')
            p = matches[0]
        else:
            p = by_slug.get(base[:-5])
            if p is None:
                raise ValueError(f'{filename}: no SRD spell matches this filename; use the original SRD spell slug or set "original"')
        if id(p) in seen:
            raise ValueError(f'{filename}: more than one override for {p["title"]}')
        seen.add(id(p))
        deleted = data.pop('deleted', False)
        if not isinstance(deleted, bool):
            raise ValueError(f'{filename}: deleted must be true or false')
        redirect = data.pop('redirect', None)
        if redirect is not None:
            if not deleted or not isinstance(redirect, str) or not redirect or redirect.startswith(('/', 'http:', 'https:')):
                raise ValueError(f'{filename}: redirect requires deleted: true and a site-relative destination')
        changes = {}
        for k, v in data.items():
            canonical = ALIASES.get(k, k)
            if canonical not in FIELDS:
                raise ValueError(f'{filename}: unknown field {k!r}')
            if canonical in changes:
                raise ValueError(f'{filename}: field {canonical!r} specified more than once')
            changes[canonical] = v
        if deleted and changes:
            raise ValueError(f'{filename}: a deleted spell cannot also contain changed fields')
        validate(changes, filename)
        loaded.append((p, changes, deleted, filename))
        p['_homebrew_redirect'] = redirect
    return loaded


def apply(root, pages, entry_index, section_pages, block_text, slugify):
    state = {'redirects': [], 'renamed': [], 'deleted': [], 'records': {}}
    spells = [p for p in entry_index if p.get('entry_kind') == 'spell']
    loaded = load_overrides(root, spells, slugify)
    records = state['records']

    for p, changes, deleted, filename in loaded:
        original_blocks = copy.deepcopy(p['blocks'])
        meta, description, higher, appendix, cast_index = parse_spell(p, block_text)
        original_meta = copy.deepcopy(meta)
        records[p['title']] = {
            'deleted': deleted, 'changes': changes, 'original_meta': original_meta,
            'meta': meta, 'old_path': p['path'],
        }
        if deleted:
            continue

        for k, v in changes.items():
            if k not in ('description', 'higher_levels'):
                meta[k] = v.strip() if isinstance(v, str) else copy.deepcopy(v)
        meta['level'] = str(meta['level'])

        # Explicit flags take precedence. Text containing the marker enables it;
        # otherwise changing the text alone preserves the existing flag.
        if 'ritual' in changes:
            meta['ritual'] = changes['ritual']
        elif 'casting_time' in changes and 'Ritual' in changes['casting_time']:
            meta['ritual'] = True
        if 'concentration' in changes:
            meta['concentration'] = changes['concentration']
        elif 'duration' in changes and changes['duration'].strip().lower().startswith('concentration'):
            meta['concentration'] = True

        if 'ritual' in changes or 'casting_time' in changes:
            c = base_casting(meta['casting_time'])
            meta['casting_time'] = c + (' or Ritual' if meta['ritual'] else '')
        if 'concentration' in changes or 'duration' in changes:
            if meta['duration'] != original_meta['duration'] or meta['concentration'] != original_meta['concentration']:
                d = base_duration(meta['duration'])
                if meta['concentration']:
                    if d.lower() == 'instantaneous':
                        raise ValueError(f'{filename}: an Instantaneous spell cannot require concentration')
                    d = re.sub(r'^Up to\s+', '', d, flags=re.I)
                    meta['duration'] = 'Concentration, up to ' + d
                else:
                    meta['duration'] = d

        old_title, old_path = p['title'], p['path']
        new_path = old_path
        if meta['name'] != old_title:
            new_path = 'spells/' + slugify(meta['name']) + '.html'
        p['homebrew'] = {'original_title': old_title, 'original_blocks': original_blocks, 'meta': meta}

        heading = copy.deepcopy(original_blocks[0])
        heading['text'] = meta['name']
        if not (set(changes) - {'name'}):
            p['blocks'] = [heading] + copy.deepcopy(original_blocks[1:])
        else:
            if set(changes) - {'name', 'description', 'higher_levels'}:
                classes = ', '.join(meta['classes']) or 'None'
                if meta['level'] == '0':
                    line = f'{meta["school"]} Cantrip ({classes})'
                else:
                    line = f'Level {meta["level"]} {meta["school"]} ({classes})'
                head = [
                    para(line, 'i'),
                    {'type': 'p', 'runs': [
                        ['Casting Time:', 'b'], [' ' + meta['casting_time'] + ' ', ''],
                        ['Range:', 'b'], [' ' + meta['range'] + ' ', ''],
                        ['Components:', 'b'], [' ' + meta['components'] + ' ', ''],
                        ['Duration:', 'b'], [' ' + meta['duration'], ''],
                    ]},
                ]
            else:
                head = copy.deepcopy(original_blocks[1:cast_index + 1])
                runs = head[-1]['runs']
                full = runs_text(runs)
                di = full.index('Duration:') + len('Duration:')
                while di < len(full) and full[di].isspace():
                    di += 1
                dm = DURATION.match(full, di)
                head[-1]['runs'] = slice_runs(runs, 0, dm.end())

            if 'description' in changes:
                description = text_blocks(changes['description'])
            if 'higher_levels' in changes:
                higher = make_higher(changes['higher_levels'], meta['level'])
            elif 'level' in changes:
                higher = relabel_higher(higher, meta['level'])
            p['blocks'] = [heading] + head + description + higher + appendix

        p['title'] = meta['name']
        p['path'] = new_path
        p['crumbs'] = [(meta['name'] if u == old_path else t, new_path if u == old_path else u)
                       for t, u in p['crumbs']]
        if meta['name'] != old_title:
            state['renamed'].append({'old': old_title, 'new': meta['name'],
                                     'old_path': old_path, 'new_path': new_path})
        if new_path != old_path:
            state['redirects'].append((old_path, new_path))

    deleted_ids = {id(p) for p, _, deleted, _ in loaded if deleted}
    for p, _, deleted, _ in loaded:
        if deleted:
            state['deleted'].append({'name': p['title'], 'path': p['path'],
                                     'level': records[p['title']]['original_meta']['level'],
                                     'redirect': p.pop('_homebrew_redirect', None)})
    pages[:] = [p for p in pages if id(p) not in deleted_ids]
    entry_index[:] = [p for p in entry_index if id(p) not in deleted_ids]
    for lst in section_pages.values():
        lst[:] = [p for p in lst if id(p) not in deleted_ids]

    # Reject collisions instead of overwriting another page or a redirect.
    paths = set()
    all_paths = ([p['path'] for p in pages] + [old for old, _ in state['redirects']]
                 + [d['path'] for d in state['deleted']])
    for path in all_paths:
        if path in paths and loaded:
            raise ValueError('Homebrew spell path collision: ' + path)
        paths.add(path)

    if state['renamed']:
        def reorder(lst):
            groups = {}
            for i, p in enumerate(lst):
                if p.get('entry_kind') == 'spell':
                    groups.setdefault(id(p.get('parent')), []).append(i)
            for indices in groups.values():
                ordered = sorted((lst[i] for i in indices), key=lambda p: sort_name(p['title']))
                for i, p in zip(indices, ordered):
                    lst[i] = p
        reorder(pages)
        reorder(entry_index)
        for lst in section_pages.values():
            reorder(lst)

    if records:
        update_class_lists(pages, records)
    return state


def readable_original(p, block_text):
    """Separate metadata and description merged by PDF extraction, preserving text."""
    original = copy.deepcopy(p['homebrew']['original_blocks'])
    parsed = parse_spell({'title': p['homebrew']['original_title'], 'blocks': original}, block_text)
    meta, description, higher, appendix, cast_index = parsed
    full = block_text(original[cast_index])
    di = full.index('Duration:') + len('Duration:')
    while di < len(full) and full[di].isspace():
        di += 1
    dm = DURATION.match(full, di)
    if dm and full[dm.end():].strip():
        original[cast_index]['runs'] = slice_runs(original[cast_index]['runs'], 0, dm.end())
        rest = dm.end()
        # Use the original merged runs to preserve their formatting.
        merged = p['homebrew']['original_blocks'][cast_index]['runs']
        while rest < len(full) and full[rest].isspace():
            rest += 1
        original.insert(cast_index + 1, {'type': 'p', 'runs': slice_runs(copy.deepcopy(merged), rest)})
    return original
