"""Add or adjust class features from homebrew/classes/*.json."""
import copy, glob, json, os, re
import homebrew


def replace_in_runs(runs, find, replacement):
    text = homebrew.runs_text(runs)
    count = text.count(find)
    if not count:
        return runs, 0
    out = []
    pos = 0
    while True:
        i = text.find(find, pos)
        if i < 0:
            out.extend(homebrew.slice_runs(runs, pos))
            break
        out.extend(homebrew.slice_runs(runs, pos, i))
        matched = homebrew.slice_runs(runs, i, i + len(find))
        style = matched[0][1] if matched else ''
        if replacement:
            out.append([replacement, style])
        pos = i + len(find)
    return out, count


def apply(root, pages, state, block_text, slugify):
    state['features'] = []
    state['redirect_titles'] = {}
    folder = os.path.join(root, 'homebrew', 'classes')
    by_path = {p['path']: p for p in pages}

    for path in sorted(glob.glob(os.path.join(folder, '*'))):
        if not os.path.isfile(path):
            continue
        base = os.path.basename(path)
        if base.startswith('.') or base == 'README.md':
            continue
        fn = os.path.relpath(path, root)

        def fail(msg):
            raise ValueError(f'{fn}: {msg}')

        if not base.endswith('.json'):
            fail('homebrew class files must use the .json extension')
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f, object_pairs_hook=homebrew.unique_object)
        except (ValueError, OSError) as e:
            fail(str(e))
        if not isinstance(data, dict):
            fail('expected a JSON object')
        unknown = set(data) - {'add_features', 'replace_text'}
        if unknown:
            fail('unknown fields: ' + ', '.join(sorted(unknown)))
        p = by_path.get('classes/' + base[:-5] + '.html')
        if p is None or p.get('slug') != 'classes' or p['kind'] != 'section':
            fail('no class page matches this filename')
        cls = p['title']
        blocks = p['blocks']

        additions = data.get('add_features', [])
        replacements = data.get('replace_text', [])
        if not isinstance(additions, list) or not isinstance(replacements, list):
            fail('add_features and replace_text must be lists')

        for f in additions:
            if not isinstance(f, dict):
                fail('each added feature must be an object')
            unknown = set(f) - {'name', 'level', 'description', 'replaces_spell'}
            if unknown:
                fail('unknown feature fields: ' + ', '.join(sorted(unknown)))
            name, level = f.get('name'), f.get('level')
            if not isinstance(name, str) or not name.strip() or ',' in name:
                fail('feature name must be a nonempty string without commas')
            name = name.strip()
            if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 20:
                fail('feature level must be an integer from 1 to 20')
            desc = f.get('description')
            if not (isinstance(desc, str) or (isinstance(desc, list) and all(isinstance(x, str) for x in desc))):
                fail('feature description must be a string or a list of paragraphs')
            content = homebrew.text_blocks(desc)
            if not content:
                fail('feature description cannot be empty')

            tables = [b for b in blocks if b['type'] == 'table' and b.get('title') == cls + ' Features']
            row = None
            col = None
            for table in tables:
                for r in table['rows']:
                    for j, c in enumerate(r['cells']):
                        if c['text'] == 'Class Features':
                            col = j
                if col is not None:
                    for r in table['rows']:
                        if not r.get('header') and r['cells'] and r['cells'][0]['text'].strip() == str(level):
                            row = r
                            break
                if row is not None:
                    break
            if row is None or col is None:
                fail(f'cannot find level {level} in the {cls} Features table')

            start = next((i for i, b in enumerate(blocks)
                          if b['type'] == 'heading' and b['level'] == 3 and b['text'] == cls + ' Class Features'), None)
            if start is None:
                fail(f'cannot find the {cls} Class Features section')
            end = next((i for i in range(start + 1, len(blocks))
                        if blocks[i]['type'] == 'heading' and blocks[i]['level'] in (1, 2, 3)), len(blocks))

            title = f'Level {level}: {name}'
            for b in blocks[start + 1:end]:
                if b['type'] == 'heading' and re.sub(r'^Level \d+:\s*', '', b['text']) == name:
                    fail(f'{cls} already has a class feature named {name}')

            insert_at = end
            for i in range(start + 1, end):
                b = blocks[i]
                if b['type'] == 'heading' and b['level'] == 4:
                    m = re.match(r'Level (\d+):\s*(.*)', b['text'])
                    if m:
                        existing_level = int(m.group(1))
                        if existing_level > level or (
                            existing_level == level and homebrew.sort_name(m.group(2)) > homebrew.sort_name(name)
                        ):
                            insert_at = i
                            break

            cell = row['cells'][col]
            existing = [] if cell['text'].strip() in ('', '—', '–', '-') else [
                x.strip() for x in cell['text'].split(',')
            ]
            pos = len(existing)
            for i, item in enumerate(existing):
                if homebrew.sort_name(item) > homebrew.sort_name(name):
                    pos = i
                    break
            existing.insert(pos, name)
            row['cells'][col] = dict(cell, text=', '.join(existing), homebrew=True)

            anchor = slugify(title)
            used = {slugify(b['text']) for b in blocks if b['type'] == 'heading'}
            if anchor in used:
                fail(f'feature anchor already exists: {anchor}')
            heading = {'type': 'heading', 'level': 4, 'text': title, 'homebrew_feature': True}
            blocks[insert_at:insert_at] = [heading] + content
            url = p['path'] + '#' + anchor
            feature = {
                'name': name, 'title': title, 'level': level, 'class': cls,
                'page': p['path'], 'url': url,
                'text': ' '.join(block_text(b) for b in content),
                'aliases': [],
            }
            replaced = f.get('replaces_spell')
            if replaced is not None:
                deleted = next((d for d in state['deleted'] if d['name'] == replaced), None)
                if deleted is None:
                    fail(f'replaces_spell must name a deleted spell: {replaced!r}')
                deleted['feature_redirect'] = url
                feature['aliases'].append(replaced)
            state['features'].append(feature)

        for change in replacements:
            if not isinstance(change, dict) or set(change) != {'heading', 'find', 'replace'}:
                fail('each text replacement needs heading, find, and replace')
            if not all(isinstance(change[k], str) for k in change) or not change['find']:
                fail('text replacements must contain strings, and find cannot be empty')
            start = next((i for i, b in enumerate(blocks)
                          if b['type'] == 'heading' and b['text'] == change['heading']), None)
            if start is None:
                fail(f'cannot find heading {change["heading"]!r}')
            level = blocks[start]['level']
            end = len(blocks)
            for i in range(start + 1, len(blocks)):
                b = blocks[i]
                if b['type'] == 'heading' and isinstance(b['level'], int) and isinstance(level, int) and b['level'] <= level:
                    end = i
                    break
            original = copy.deepcopy(blocks[start:end])
            count = 0
            for i in range(start + 1, end):
                b = blocks[i]
                if b['type'] in ('p', 'li', 'ol'):
                    new_runs, n = replace_in_runs(b['runs'], change['find'], change['replace'])
                    if n:
                        blocks[i] = dict(b, runs=new_runs)
                        count += n
            if count != 1:
                fail(f'expected one match for {change["find"]!r} under {change["heading"]!r}, found {count}')
            head = copy.deepcopy(blocks[start])
            head['homebrew_feature'] = True
            blocks[start] = head
            modified = p.setdefault('homebrew_changes', [])
            if not any(m['heading'] == change['heading'] for m in modified):
                modified.append({'heading': change['heading'], 'original': original})

    for d in state['deleted']:
        target = d.get('feature_redirect') or d.get('redirect')
        if d.get('feature_redirect') and d.get('redirect') and d['feature_redirect'] != d['redirect']:
            raise ValueError(f'Conflicting redirects for deleted spell {d["name"]}')
        if target:
            dest, _, frag = target.partition('#')
            if dest not in by_path:
                raise ValueError(f'Invalid redirect for {d["name"]}: {target}')
            if frag:
                anchors = {slugify(b['text']) for b in by_path[dest]['blocks'] if b['type'] == 'heading'}
                if frag not in anchors:
                    raise ValueError(f'Invalid redirect anchor for {d["name"]}: {target}')
            d['redirect'] = target
            state['redirects'].append((d['path'], target))
            feature = next((f for f in state['features'] if f['url'] == target), None)
            if feature:
                state['redirect_titles'][d['path']] = feature['name'] + ' (' + feature['class'] + ')'
                if d['name'] != feature['name'] and d['name'] not in feature['aliases']:
                    feature['aliases'].append(d['name'])
    return state
