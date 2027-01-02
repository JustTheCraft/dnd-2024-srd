"""Create or replace Rules Glossary entries from homebrew/glossary/*.json."""
import copy, glob, json, os, re
import homebrew
from homebrew_classes import replace_in_runs


def base_name(title):
    return re.sub(r'\s*\[.*?\]\s*$', '', title).strip()


def apply(root, pages, entry_index, section_pages, state, block_text, slugify):
    state['glossary'] = []
    folder = os.path.join(root, 'homebrew', 'glossary')
    if not os.path.isdir(folder):
        return
    glossary = {p['path']: p for p in entry_index if p.get('entry_kind') == 'glossary'}
    loaded = []
    seen = set()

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
            fail('homebrew glossary files must use the .json extension')
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f, object_pairs_hook=homebrew.unique_object)
        except (ValueError, OSError) as e:
            fail(str(e))
        if not isinstance(data, dict):
            fail('expected a JSON object')
        unknown = set(data) - {'name', 'new', 'description', 'see_also', 'replace_text'}
        if unknown:
            fail('unknown fields: ' + ', '.join(sorted(unknown)))
        new = data.get('new', False)
        if not isinstance(new, bool):
            fail('new must be true or false')
        name = data.get('name')
        if name is not None and (not isinstance(name, str) or not name.strip()):
            fail('name must be a nonempty string')
        target_path = 'rules-glossary/' + (slugify(name) if name else base[:-5]) + '.html'
        if target_path in seen:
            fail('more than one override for ' + target_path)
        seen.add(target_path)

        if new:
            if not name or 'description' not in data:
                fail('a new glossary entry needs name and description')
            if any(p['path'] == target_path for p in pages) or any(
                old == target_path for old, _ in state['redirects']
            ) or any(d['path'] == target_path for d in state['deleted']):
                fail('page already exists: ' + target_path)
            template = next(iter(glossary.values()), None)
            if template is None:
                fail('cannot find the Rules Glossary')
            parent = template['parent']
            p = copy.deepcopy({k: v for k, v in template.items() if k not in ('parent', 'blocks', 'homebrew')})
            p['parent'] = parent
            p['path'] = target_path
            p['title'] = name.strip()
            p['crumbs'] = [(p['title'], target_path) if u == template['path'] else (t, u)
                           for t, u in template['crumbs']]
            p['anchors'] = []
            p['blocks'] = [{'type': 'heading', 'level': 4, 'text': p['title']}]
            for lst in [pages, entry_index] + [v for v in section_pages.values()]:
                if lst is pages or lst is entry_index or any(x is template for x in lst):
                    indices = [i for i, x in enumerate(lst)
                               if x.get('entry_kind') == 'glossary' and x.get('parent') is parent]
                    pos = next((i for i in indices
                                if homebrew.sort_name(lst[i]['title']) > homebrew.sort_name(p['title'])),
                               indices[-1] + 1 if indices else len(lst))
                    lst.insert(pos, p)
            glossary[target_path] = p
        else:
            if target_path not in glossary:
                fail('no glossary entry matches ' + target_path)
            p = glossary[target_path]

        p['homebrew'] = {
            'original_title': p['title'],
            'original_blocks': [] if new else copy.deepcopy(p['blocks']),
            'meta': {},
            'new': new,
            'glossary': True,
        }
        if 'description' in data and 'replace_text' in data:
            fail('use either description or replace_text, not both')
        if 'description' in data:
            desc = data['description']
            if not (isinstance(desc, str) or (isinstance(desc, list) and all(isinstance(x, str) for x in desc))):
                fail('description must be a string or a list of paragraphs')
            content = homebrew.text_blocks(desc)
            if not content:
                fail('description cannot be empty')
            p['blocks'] = [copy.deepcopy(p['blocks'][0])] + content

        replacements = data.get('replace_text', [])
        if not isinstance(replacements, list):
            fail('replace_text must be a list')
        for change in replacements:
            if (not isinstance(change, dict) or set(change) != {'find', 'replace'}
                    or not all(isinstance(change[k], str) for k in change) or not change['find']):
                fail('each text replacement needs find and replace strings')
            count = 0
            for i, b in enumerate(p['blocks']):
                if b['type'] in ('p', 'li', 'ol'):
                    runs, n = replace_in_runs(b['runs'], change['find'], change['replace'])
                    if n:
                        p['blocks'][i] = dict(b, runs=runs)
                        count += n
            if count != 1:
                fail(f'expected one match for {change["find"]!r}, found {count}')

        see = data.get('see_also', [])
        if not isinstance(see, list) or not all(isinstance(x, str) for x in see):
            fail('see_also must be a list of glossary entry names')
        loaded.append((p, see, fn))

    titles = {p['title']: p for p in glossary.values()}
    for p, see, fn in loaded:
        links = []
        for title in see:
            if title not in titles:
                raise ValueError(f'{fn}: unknown see_also glossary entry {title!r}')
            links.append({'text': title, 'url': titles[title]['path']})
        if links:
            p['blocks'].append({'type': 'related', 'links': links})

        base = base_name(p['title'])
        state['glossary'].append({
            'name': p['title'], 'base': base, 'url': p['path'],
            'condition': p['title'].endswith('[Condition]'),
            'new': p['homebrew']['new'],
        })

    conditions = [p for p in glossary.values() if p['title'].endswith('[Condition]')]
    hazards = [p for p in glossary.values() if p['title'].endswith('[Hazard]')]
    new_conditions = [g for g in state['glossary'] if g['new'] and g['condition']]

    condition_page = titles.get('Condition')
    if condition_page is not None and new_conditions:
        bs = condition_page['blocks']
        for g in new_conditions:
            indices = [i for i, b in enumerate(bs) if b['type'] == 'heading' and b['level'] == 5]
            pos = next((i for i in indices
                        if homebrew.sort_name(bs[i]['text']) > homebrew.sort_name(g['base'])),
                       indices[-1] + 1 if indices else len(bs))
            bs.insert(pos, {'type': 'heading', 'level': 5, 'text': g['base'],
                            'homebrew_feature': True})
        by_base = {base_name(p['title']): p['path'] for p in conditions}
        for i, b in enumerate(bs):
            if b['type'] == 'heading' and b['level'] == 5 and b['text'] in by_base:
                bs[i] = dict(b, link_to=by_base[b['text']])

    new_hazards = [g for g in state['glossary'] if g['new'] and g['name'].endswith('[Hazard]')]
    hazard_by_base = {base_name(p['title']): p['path'] for p in hazards}
    hazard_bases = {
        g['base'] for g in state['glossary']
        if g['base'] in hazard_by_base
    }
    # Keep references that explicitly list hazards pointing to the hazard entry.
    for p in pages:
        if p is titles.get('Hazard'):
            for i, b in enumerate(p['blocks']):
                if b['type'] in ('p', 'li', 'ol') and hazard_bases:
                    p['blocks'][i] = dict(b, link_overrides={
                        name: hazard_by_base[name] for name in hazard_bases
                    })
        in_hazards = False
        for i, b in enumerate(p['blocks']):
            if b['type'] != 'heading':
                continue
            if b['text'] == 'Hazards' and p.get('slug') == 'playing-the-game':
                in_hazards = True
                hazard_level = b['level']
                continue
            if in_hazards:
                if isinstance(b['level'], int) and isinstance(hazard_level, int) and b['level'] <= hazard_level:
                    in_hazards = False
                    continue
                if b['text'] in hazard_bases:
                    p['blocks'][i] = dict(b, link_to=hazard_by_base[b['text']])

    hazard_page = titles.get('Hazard')
    if hazard_page is not None:
        for g in new_hazards:
            hazard_page['blocks'].append({'type': 'related', 'links': [{'text': g['name'], 'url': g['url']}]})

    state['conditions'] = [
        {'name': base_name(p['title']), 'url': p['path'], 'homebrew': bool(p.get('homebrew'))}
        for p in sorted(conditions, key=lambda p: homebrew.sort_name(base_name(p['title'])))
    ] if new_conditions else []
