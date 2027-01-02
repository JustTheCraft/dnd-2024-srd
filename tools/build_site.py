#!/usr/bin/env python3
"""Generate the static SRD 5.2.1 reference site from source/blocks.json."""
import json, re, html, os, shutil
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import homebrew
import homebrew_classes
import homebrew_glossary
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'source', 'blocks.json')
OUT = os.path.join(ROOT, 'site')

ATTRIB = ('This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, '
          'available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 '
          'International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.')

def esc(s):
    return html.escape(s or '', quote=True)

def slugify(s):
    s = s.lower().replace('’', '').replace("'", '')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'entry'

def runs_text(runs):
    return ''.join(r[0] for r in runs)

def block_text(b):
    if b['type'] == 'related':
        return 'See also ' + ', '.join(x['text'] for x in b['links']) + '.'
    if b['type'] in ('p', 'li', 'ol'):
        return runs_text(b['runs'])
    if b['type'] == 'heading':
        return b['text']
    if b['type'] == 'table':
        return ' '.join(c['text'] for r in b['rows'] for c in r['cells'])
    if b['type'] == 'sidebar':
        return ' '.join(block_text(x) for x in b['blocks'])
    return ''

def load_blocks():
    import sys
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from tablefix import fix_tables
    blocks = json.load(open(SRC))
    blocks = fix_tables(blocks)
    return merge_split_headings(blocks)

def merge_split_headings(blocks):
    out = []
    for b in blocks:
        prev = out[-1] if out else None
        if prev and prev['type'] == 'page':
            k = len(out) - 2
            while k >= 0 and out[k]['type'] == 'page':
                k -= 1
            prev = out[k] if k >= 0 else None
        if (b['type'] == 'heading' and prev and prev['type'] == 'heading'
                and prev['level'] == b['level'] and b['level'] in (1, 2, 3, 4)):
            cont = b['text'][:1].islower() or prev['text'].endswith(':') or prev['text'].endswith('the') or prev['text'].endswith('and') or prev['text'].endswith(';') or (b['level']==1 and prev['text']=='Character')
            if cont:
                prev['text'] = prev['text'].rstrip() + ' ' + b['text'].strip()
                continue
        out.append(b)
    return out

CHAPTERS = [
    ('Playing the Game', 'playing-the-game', 'Playing the Game'),
    ('Character Creation', 'character-creation', 'Character Creation'),
    ('Classes', 'classes', 'Classes'),
    ('Character Origins', 'character-origins', 'Character Origins'),
    ('Feats', 'feats', 'Feats'),
    ('Equipment', 'equipment', 'Equipment'),
    ('Spells', 'spells', 'Spells'),
    ('Rules Glossary', 'rules-glossary', 'Rules Glossary'),
    ('Gameplay Toolbox', 'gameplay-toolbox', 'Gameplay Toolbox'),
    ('Magic Items', 'magic-items', 'Magic Items'),
    ('Monsters', 'monsters', 'Monsters'),
    ('Monsters A–Z', 'monsters', 'Monsters'),
    ('Animals', 'monsters', 'Monsters'),
]

def chapter_key(title):
    for name, slug, label in CHAPTERS:
        if title == name:
            return slug, label
    return slugify(title), title

class Site:
    def __init__(self):
        self.pages = {}  # path -> dict
        self.entries = []  # link targets
        self.used = set()

    def unique(self, path):
        base = path
        n = 2
        while path in self.used:
            path = base.replace('.html', f'-{n}.html')
            n += 1
        self.used.add(path)
        return path

def rel(from_path, to_path):
    depth = from_path.count('/')
    return ('../' * depth) + to_path

def render_runs(runs, linker, self_url):
    parts = []
    for text, style in runs:
        t = linker.link(text, self_url, italic=('i' in style)) if linker else esc(text)
        if style == 'b':
            t = f'<strong>{t}</strong>'
        elif style == 'i':
            t = f'<em>{t}</em>'
        elif style == 'bi':
            t = f'<strong><em>{t}</em></strong>'
        parts.append(t)
    return ''.join(parts)

def render_table(b, linker, self_url):
    # Remove empty separator columns between side-by-side panels for display.
    if b.get('panels', 1) > 1 and b['rows']:
        drop = []
        for ci in range(len(b['rows'][0]['cells'])):
            if all(ci < len(r['cells']) and not r['cells'][ci]['text'] for r in b['rows']):
                drop.append(ci)
        if drop and not any(r.get('span') for r in b['rows']):
            b = dict(b)
            b['rows'] = [dict(r, cells=[cell for ci, cell in enumerate(r['cells']) if ci not in drop]) for r in b['rows']]
    title = b.get('title')
    rows = b['rows']
    out = ['<div class="table-wrap">']
    if title:
        out.append(f'<p class="table-title">{esc(title)}</p>')
    out.append('<table>')
    in_head = False
    body_open = False
    i = 0
    while i < len(rows):
        r = rows[i]
        cells = r['cells']
        if r.get('header'):
            if not in_head:
                out.append('<thead>')
                in_head = True
            span = r.get('span')
            out.append('<tr>')
            j = 0
            while j < len(cells):
                if span and j == span['start']:
                    out.append(f'<th colspan="{span["count"]}" class="group">{esc(cells[j]["text"])}</th>')
                    j += span['count']
                    continue
                # rowspan if next header row has empty cell here and this cell has text
                rs = ''
                if span and j < span['start']:
                    rs = ' rowspan="2"'
                if i > 0 and rows[i-1].get('header') and rows[i-1].get('span') and not cells[j]['text'] and j < rows[i-1]['span']['start']:
                    j += 1
                    continue
                if i > 0 and rows[i-1].get('header') and rows[i-1].get('span') is None:
                    pass
                out.append(f'<th{rs}>{linker.link(cells[j]["text"], self_url) if cells[j]["text"] else ""}</th>')
                j += 1
            out.append('</tr>')
            i += 1
            continue
        if in_head:
            out.append('</thead>')
            in_head = False
        if not body_open:
            out.append('<tbody>')
            body_open = True
        if r.get('footnote'):
            out.append(f'<tr class="footnote"><td colspan="{len(cells)}">{linker.link(cells[0]["text"], self_url)}</td></tr>')
        elif r.get('category'):
            label = next((c['text'] for c in cells if c['text']), '')
            out.append(f'<tr class="category"><th colspan="{len(cells)}">{esc(label)}</th></tr>')
        else:
            anchor = f' id="{r["anchor"]}"' if r.get('anchor') else ''
            out.append(f'<tr{anchor}>')
            for c in cells:
                cls = ' class="num"' if re.fullmatch(r'[+\-−]?\d[\d,.]*|—|–|-', c['text'] or '') else ''
                txt = linker.link(c['text'], self_url) if c['text'] else ''
                if c.get('homebrew'):
                    txt += ' ' + homebrew.BADGE
                out.append(f'<td{cls}>{txt}</td>')
            out.append('</tr>')
        i += 1
    if in_head:
        out.append('</thead>')
    if body_open:
        out.append('</tbody>')
    out.append('</table></div>')
    return ''.join(out)

def render_blocks(blocks, linker, self_url, heading_ids):
    out = []
    list_open = None
    def close_list():
        nonlocal list_open
        if list_open:
            out.append(f'</{list_open}>')
            list_open = None
    for b in blocks:
        t = b['type']
        if t in ('li', 'ol'):
            tag = 'ol' if t == 'ol' else 'ul'
            if list_open != tag:
                close_list()
                out.append(f'<{tag}>')
                list_open = tag
            out.append(f'<li>{render_runs(b["runs"], linker, self_url)}</li>')
            continue
        close_list()
        if t == 'p':
            active_linker = linker
            if linker and b.get('link_overrides'):
                entries = dict(linker.entries)
                for name, url in b['link_overrides'].items():
                    entries[name] = {'url': url, 'kind': 'glossary'}
                active_linker = Linker(entries)
                active_linker.ambiguous = linker.ambiguous
            out.append(f'<p>{render_runs(b["runs"], active_linker, self_url)}</p>')
        elif t == 'related':
            links = ', '.join(
                f'<a class="xref" href="{esc(rel(self_url, x["url"]))}">{esc(x["text"])}</a>'
                for x in b['links']
            )
            out.append(f'<p class="see-also"><em>See also</em> {links}.</p>')
        elif t == 'heading':
            lvl = b['level']
            hid = heading_ids.get(id(b), slugify(b['text']))
            if lvl == 'stat':
                out.append(f'<h2 id="{hid}" class="stat-name">{esc(b["text"])}</h2>')
            elif lvl == 'sbhead':
                out.append(f'<h3 id="{hid}" class="stat-section">{esc(b["text"])}</h3>')
            elif lvl == 'sb':
                out.append(f'<h3 id="{hid}">{esc(b["text"])}</h3>')
            else:
                tag = {1: 'h1', 2: 'h2', 3: 'h3', 4: 'h4', 5: 'h5'}.get(lvl, 'h4')
                badge = homebrew.BADGE if b.get('homebrew_feature') else ''
                heading_text = esc(b['text'])
                if b.get('link_to'):
                    heading_text = f'<a class="xref" href="{esc(rel(self_url, b["link_to"]))}">{heading_text}</a>'
                if badge or b.get('link_to'):
                    suffix = ' ' + badge if badge else ''
                    out.append(f'<{tag} id="{hid}">{heading_text}{suffix}</{tag}>')
                    continue
                out.append(f'<{tag} id="{hid}">{esc(b["text"])}</{tag}>')
        elif t == 'table':
            out.append(render_table(b, linker, self_url))
        elif t == 'sidebar':
            out.append('<aside class="sidebar-note">')
            out.append(render_blocks(b['blocks'], linker, self_url, heading_ids))
            out.append('</aside>')
    close_list()
    return '\n'.join(out)

class Linker:
    def __init__(self, entries):
        self.entries = entries
        names = sorted(entries.keys(), key=len, reverse=True)
        self.pattern = None
        if names:
            self.pattern = re.compile(r'(?<![\w’\'])(' + '|'.join(re.escape(n) for n in names) + r')(?![\w’\'])')

    def link(self, text, self_url, italic=False):
        if italic and text:
            amb = getattr(self, 'ambiguous', {})
            stripped = text.strip()
            if stripped in amb and amb[stripped]['url'] != self_url:
                return esc(text[:len(text)-len(text.lstrip())]) + '<a class="xref" href="' + esc(rel(self_url, amb[stripped]['url'])) + '">' + esc(stripped) + '</a>' + esc(text[len(text.rstrip()):])
        if not text or not self.pattern:
            return esc(text)
        out = []
        pos = 0
        for m in self.pattern.finditer(text):
            name = m.group(1)
            target = self.entries[name]
            out.append(esc(text[pos:m.start()]))
            if target.get('kind') == 'class-feature' and target['url'].split('#')[0] == self_url.split('#')[0]:
                out.append(f'<a class="xref" href="{esc(rel(self_url, target["url"]))}">{esc(name)}</a>')
            elif target['url'].split('#')[0] == self_url.split('#')[0]:
                out.append(esc(name))
            elif target['url'].split('#')[0] == self_url.split('#')[0] and target['url'] == self_url:
                out.append(esc(name))
            else:
                href = rel(self_url, target['url'])
                out.append(f'<a class="xref" href="{esc(href)}">{esc(name)}</a>')
            pos = m.end()
        out.append(esc(text[pos:]))
        return ''.join(out)

STOP_SINGLE = {
    'Light','Hide','Help','Magic','Attack','Action','Dash','Dodge','Study','Search','Ready','Utilize',
    'Influence','Shield','Area','Object','Objects','Ally','Enemy','Target','Speed','Range','Level',
    'Rest','Skill','Skills','Tool','Tools','Weapon','Weapons','Armor','Language','Languages',
    'Human','Humanoid','Beast','Dragon','Giant','Fiend','Celestial','Construct','Elemental','Fey',
    'Ooze','Plant','Undead','Aberration','Monstrosity','Heroic','Inspiration','Cover','Falling',
    'Burning','Suffocation','Travel','Vision','Combat','Damage','Healing','Death','Dying',
    'Advantage','Disadvantage','Proficiency','Bonus','Check','Save','Saving','Throw','Reaction',
    'Bonus','Turn','Round','Minute','Hour','Day','Difficult','Terrain','Climbing','Swimming',
    'Jumping','Flying','Crawling','Grappling','Shoving','Improvised','Ammunition','Loading',
    'Reach','Thrown','Versatile','Finesse','Heavy','Special','Two-Handed','Martial','Simple',
    'Common','Uncommon','Rare','Legendary','Artifact','Varies','Potion','Scroll','Wand','Ring',
    'Rod','Staff','Wondrous','Instrument','Focus','Component','Ritual','Concentration',
    'Instantaneous','Permanent','Special','See','Also','None','Creation','Slow','Symbol','Fly','Web','Sleep','Fear','Jump','Command','Guidance','Resistance','Shield','Aid','Bless','Bane','Heroism','Silence','Knock','Grease','Gust','Friends','Message','Mending','Spare','Wish','Dream','Suggestion','Confusion','Divination','Augury','Commune','Contact','Sending','Teleport','Plane','Gate','Wish','Varies','Small','Medium','Large',
    'Huge','Tiny','Gargantuan','Lawful','Chaotic','Neutral','Good','Evil','Unaligned',
    'Acid','Cold','Fire','Force','Lightning','Necrotic','Poison','Psychic','Radiant','Thunder',
    'Bludgeoning','Piercing','Slashing','Blinded','Charmed','Deafened','Exhaustion','Frightened',
    'Grappled','Incapacitated','Invisible','Paralyzed','Petrified','Poisoned','Prone','Restrained',
    'Stunned','Unconscious',
}
# Conditions should be linked; remove them from stop list.
CONDITIONS = ['Blinded','Charmed','Deafened','Exhaustion','Frightened','Grappled','Incapacitated','Invisible','Paralyzed','Petrified','Poisoned','Prone','Restrained','Stunned','Unconscious']
for c in CONDITIONS:
    STOP_SINGLE.discard(c)

def acceptable_name(name, kind):
    if not name or len(name) < 3:
        return False
    if ' ' in name or '-' in name or '/' in name:
        return True
    if name in STOP_SINGLE and kind not in ('condition',):
        return False
    if name in STOP_SINGLE and kind == 'condition':
        return True
    # single common lowercase-looking? names are capitalized
    if not name[0].isupper():
        return False
    return True

def homebrew_badge(p):
    return ' ' + homebrew.BADGE if p.get('homebrew') else ''

def main():
    blocks = load_blocks()
    # assign chapter
    chapter = None
    for b in blocks:
        if b['type'] == 'heading' and b['level'] == 1:
            chapter = b['text']
        b['chapter'] = chapter

    site_pages = []  # list of page dicts
    # Build logical pages
    # We'll segment content.
    pages = []

    def new_page(path, title, section, crumbs, kind='section'):
        p = {'path': path, 'title': title, 'section': section, 'crumbs': crumbs, 'blocks': [], 'kind': kind, 'anchors': []}
        pages.append(p)
        return p

    # home
    # Walk blocks and create pages.
    current = None
    section_slug = None
    section_label = None
    # subsection page tracking
    used_paths = set()

    def alloc(path):
        base = path
        n = 2
        while path in used_paths:
            if path.endswith('.html'):
                path = base[:-5] + f'-{n}.html'
            else:
                path = base + f'-{n}'
            n += 1
        used_paths.add(path)
        return path

    # Identify entry starts
    # We'll iterate and decide.
    i = 0
    n = len(blocks)
    chapter_pages = defaultdict(list)
    entry_index = []  # dicts

    # Precompute heading context
    # Determine mode by chapter
    current_h2 = None
    current_h3 = None
    feat_category = None
    in_spell_desc = False
    in_glossary = False
    in_items = False
    in_bg_desc = False
    in_species_desc = False

    def start_section(slug, label, title, path, kind='section'):
        nonlocal current
        path = alloc(path)
        current = new_page(path, title, label, [('Home', 'index.html'), (label, f'{slug}/index.html')], kind)
        current['slug'] = slug
        chapter_pages[slug].append(current)
        return current

    # We'll do a simpler approach: one page per H2 within a chapter, plus entry pages.
    # First pass collect.

    # Build stream of content blocks excluding page markers
    content = [b for b in blocks if b['type'] != 'page']

    chapter_intro = {}
    # Create chapter index pages later from collected children.

    section_pages = defaultdict(list)  # slug -> pages in order

    cur = None
    cur_slug = None
    cur_label = None
    h2_page = None
    entry_page = None
    mode = None

    def open_chapter(title):
        nonlocal cur, cur_slug, cur_label, h2_page, entry_page, mode
        slug, label = chapter_key(title)
        cur_slug, cur_label = slug, label
        # chapter landing created if missing
        if not any(p['path'] == f'{slug}/index.html' for p in pages):
            p = new_page(alloc(f'{slug}/index.html'), label, label, [('Home', 'index.html'), (label, f'{slug}/index.html')], 'chapter')
            p['slug'] = slug
            section_pages[slug].append(p)
            chapter_intro[slug] = p
        cur = chapter_intro[slug]
        h2_page = cur
        entry_page = None
        mode = title

    ENTRY_CHAPTERS = {'Spells', 'Feats', 'Magic Items', 'Rules Glossary'}

    idx = 0
    while idx < len(content):
        b = content[idx]
        if b['type'] == 'heading' and b['level'] == 1:
            open_chapter(b['text'])
            # don't duplicate H1 on landing if landing already has title
            if b['text'] in ('Monsters A–Z', 'Animals'):
                cur['blocks'].append({'type': 'heading', 'level': 2, 'text': b['text'], 'page': b['page']})
                h2_page = cur
            idx += 1
            continue
        if cur is None:
            idx += 1
            continue

        chap = b.get('chapter')

        # H2 starts a subsection page, except monster group headings which become group pages
        if b['type'] == 'heading' and b['level'] == 2:
            title = b['text']
            path = alloc(f'{cur_slug}/{slugify(title)}.html')
            p = new_page(path, title, cur_label, [('Home', 'index.html'), (cur_label, f'{cur_slug}/index.html'), (title, path)], 'section')
            p['slug'] = cur_slug
            p['blocks'].append(b)
            section_pages[cur_slug].append(p)
            cur = p
            h2_page = p
            entry_page = None
            current_h2 = title
            if title == 'Spell Descriptions':
                in_spell_desc = True
            if title == 'Rules Definitions':
                in_glossary = True
            if title == 'Magic Items A–Z':
                in_items = True
            if title == 'Background Descriptions':
                in_bg_desc = True
            if title == 'Species Descriptions':
                in_species_desc = True
            idx += 1
            continue

        if b['type'] == 'heading' and b['level'] == 3:
            current_h3 = b['text']
            if b['text'] in ('Origin Feats', 'General Feats', 'Fighting Style Feats', 'Epic Boon Feats'):
                feat_category = b['text'].replace(' Feats', '')
            if b['text'] == 'Background Descriptions':
                in_bg_desc = True
            if b['text'] == 'Species Descriptions':
                in_species_desc = True

        # Entry pages
        is_entry = False
        kind = None
        if b['type'] == 'heading' and b['level'] == 4:
            if chap == 'Spells' and in_spell_desc:
                is_entry, kind = True, 'spell'
            elif chap == 'Feats' and feat_category:
                is_entry, kind = True, 'feat'
            elif chap == 'Magic Items' and in_items:
                is_entry, kind = True, 'magic-item'
            elif chap == 'Rules Glossary' and in_glossary:
                is_entry, kind = True, 'glossary'
            elif chap == 'Character Origins' and in_bg_desc and current_h2 == 'Character Backgrounds':
                is_entry, kind = True, 'background'
            elif chap == 'Character Origins' and in_species_desc:
                is_entry, kind = True, 'species'
        if b['type'] == 'heading' and b['level'] == 'stat':
            is_entry, kind = True, 'monster'

        if is_entry:
            name = b['text']
            folder = {'spell': 'spells', 'feat': 'feats', 'magic-item': 'magic-items', 'glossary': 'rules-glossary',
                      'background': 'character-origins', 'species': 'character-origins', 'monster': 'monsters'}[kind]
            reuse = (kind == 'monster' and h2_page is not None and h2_page['title'] == name
                     and h2_page['kind'] == 'section' and len(h2_page['blocks']) <= 1
                     and not h2_page.get('entry_kind'))
            if reuse:
                p = h2_page
                path = p['path']
                p['kind'] = kind
            else:
                path = alloc(f'{folder}/{slugify(name)}.html')
                crumbs = [('Home', 'index.html'), (cur_label, f'{cur_slug}/index.html')]
                if h2_page and h2_page is not chapter_intro.get(cur_slug):
                    crumbs.append((h2_page['title'], h2_page['path']))
                crumbs.append((name, path))
                p = new_page(path, name, cur_label, crumbs, kind)
                p['slug'] = folder
            p['blocks'].append(b)
            p['entry_kind'] = kind
            p['feat_category'] = feat_category if kind == 'feat' else None
            p['parent'] = h2_page
            section_pages[cur_slug].append(p)
            entry_page = p
            entry_index.append(p)
            idx += 1
            # consume until next entry/heading boundary
            while idx < len(content):
                nb = content[idx]
                if nb['type'] == 'heading' and nb['level'] in (1, 2):
                    break
                if nb['type'] == 'heading' and nb['level'] == 3 and kind in ('feat',):
                    break
                if nb['type'] == 'heading' and nb['level'] == 4 and kind != 'monster':
                    break
                if nb['type'] == 'heading' and nb['level'] == 'stat':
                    break
                if kind == 'monster' and nb['type'] == 'heading' and nb['level'] == 4:
                    break
                if nb['type'] == 'heading' and nb['level'] == 3 and kind == 'monster':
                    break
                # glossary H5 subentries stay inside parent
                p['blocks'].append(nb)
                idx += 1
            continue

        target = entry_page if entry_page and not (b['type'] == 'heading' and b['level'] in (3,)) else cur
        # if we left an entry via h3, entry_page cleared below
        if b['type'] == 'heading' and b['level'] == 3:
            entry_page = None
            target = h2_page
        if entry_page and b['type'] != 'heading':
            target = entry_page
        elif entry_page and b['type'] == 'heading' and b['level'] in (4, 5, 'sbhead', 'sb'):
            target = entry_page
        else:
            if not entry_page:
                target = cur
        target['blocks'].append(b)
        idx += 1

    # Apply homebrew overrides before building links, indexes, or search.
    hb = homebrew.apply(ROOT, pages, entry_index, section_pages, block_text, slugify)
    homebrew_classes.apply(ROOT, pages, hb, block_text, slugify)
    homebrew_glossary.apply(ROOT, pages, entry_index, section_pages, hb, block_text, slugify)

    # Build link index
    entries = {}
    ambiguous = {}
    def add_entry(name, url, kind):
        if kind == 'spell' and name in STOP_SINGLE and name not in ambiguous:
            ambiguous[name] = {'url': url, 'kind': kind}
        name = name.strip()
        if not acceptable_name(name, kind):
            return
        if name not in entries:
            entries[name] = {'url': url, 'kind': kind}

    for p in entry_index:
        add_entry(p['title'], p['path'], p['entry_kind'])
        # aliases
        if p['entry_kind'] == 'glossary':
            base = re.sub(r'\s*\[.*?\]\s*$', '', p['title']).strip()
            if base != p['title']:
                add_entry(base, p['path'], 'glossary')

    # classes and backgrounds already
    for slug, plist in section_pages.items():
        for p in plist:
            if p['kind'] == 'section' and slug == 'classes' and p['title'] not in ('Classes',):
                add_entry(p['title'], p['path'], 'class')

    # conditions explicitly
    for p in entry_index:
        if p['entry_kind'] == 'glossary':
            base = re.sub(r'\s*\[.*?\]\s*$', '', p['title']).strip()
            if base in CONDITIONS:
                entries[base] = {'url': p['path'], 'kind': 'condition'}

    # Equipment descriptions and equipment listed in tables.
    for p in section_pages.get('equipment', []):
        used = set()
        def walk(bs):
            for b in bs:
                if b['type'] == 'heading':
                    base = slugify(b['text'])
                    hid = base
                    k = 2
                    while hid in used:
                        hid = f'{base}-{k}'
                        k += 1
                    used.add(hid)
                    if b['level'] in (2, 3, 4) and b['text'] not in ('Time', 'Spellcasting', 'Cantrips', 'Magic Items', 'Properties', 'Attunement', 'Tools'):
                        add_entry(b['text'], p['path'] + '#' + hid, 'equipment')
                elif b['type'] == 'sidebar':
                    walk(b['blocks'])
                elif b['type'] == 'table' and b['rows']:
                    first = b['rows'][0]['cells'][0]['text']
                    if first in ('Name', 'Item', 'Armor', 'Tool', 'Mount', 'Vehicle', 'Saddle'):
                        for r in b['rows']:
                            if r.get('header') or r.get('category'):
                                continue
                            name = r['cells'][0]['text'].strip()
                            if name and len(name) < 45 and name not in ('Book', 'Chain', 'Club', 'Net'):
                                anchor = 'item-' + slugify(name)
                                r['anchor'] = anchor
                                add_entry(name, p['path'] + '#' + anchor, 'equipment')
        walk(p['blocks'])

    for _, slug, label in CHAPTERS:
        if ' ' in label:
            add_entry(label, slug + '/index.html', 'chapter')
    for name, target in list(entries.items()):
        if target['kind'] in ('class', 'monster', 'equipment') and len(name) >= 4:
            plural = name[:-1] + 'ies' if name.endswith('y') and name[-2:-1] not in 'aeiou' else name + 's'
            if plural not in entries:
                entries[plural] = dict(target)
    # Old names in the SRD still lead to the renamed spell.
    for r in hb['renamed']:
        old, new = r['old'], r['new']
        if new in ambiguous:
            ambiguous[old] = {'url': r['new_path'], 'kind': 'spell'}
        if acceptable_name(old, 'spell'):
            entries[old] = {'url': r['new_path'], 'kind': 'spell'}
        elif acceptable_name(new, 'spell'):
            # A renamed spell previously suppressed as a common word.
            ambiguous[old] = {'url': r['new_path'], 'kind': 'spell'}
    for f in hb['features']:
        for name in [f['name']] + f['aliases']:
            if ambiguous.get(name, {}).get('kind') == 'spell':
                del ambiguous[name]
            entries[name] = {'url': f['url'], 'kind': 'class-feature'}
    for g in hb['glossary']:
        if not g['new']:
            continue
        name = g['base']
        if g['condition']:
            ambiguous.pop(name, None)
            entries[name] = {'url': g['url'], 'kind': 'condition'}
            entries[g['name']] = {'url': g['url'], 'kind': 'condition'}
        elif acceptable_name(name, 'glossary') and name not in entries:
            entries[name] = {'url': g['url'], 'kind': 'glossary'}
    if hb['glossary']:
        for p in entry_index:
            if p.get('entry_kind') == 'glossary' and p.get('homebrew'):
                entries[p['title']] = {
                    'url': p['path'],
                    'kind': 'condition' if p['title'].endswith('[Condition]') else 'glossary',
                }
    linker = Linker(entries)
    linker.ambiguous = ambiguous

    # metadata extraction
    def plain_blocks(p):
        texts = []
        for b in p['blocks']:
            texts.append(block_text(b))
        return '\n'.join(texts)

    spells = []
    feats = []
    backgrounds = []
    items = []
    monsters = []

    for p in entry_index:
        text = plain_blocks(p)
        paras = [block_text(b).strip() for b in p['blocks'] if b['type'] in ('p',)]
        if p['entry_kind'] == 'spell':
            meta = {'name': p['title'], 'url': p['path'], 'level': '', 'school': '', 'classes': [], 'casting': '', 'range': '', 'components': '', 'duration': '', 'ritual': False, 'concentration': False}
            if paras:
                line = paras[0]
                m = re.match(r'Level (\d+) (\w+) \(([^)]+)\)', line)
                m2 = re.match(r'(\w+) Cantrip \(([^)]+)\)', line)
                if m:
                    meta['level'] = m.group(1)
                    meta['school'] = m.group(2)
                    meta['classes'] = [c.strip() for c in m.group(3).split(',')]
                elif m2:
                    meta['level'] = '0'
                    meta['school'] = m2.group(1)
                    meta['classes'] = [c.strip() for c in m2.group(2).split(',')]
            if paras and 'Casting Time:' in paras[0]:
                paras = [paras[0]] + paras
            if len(paras) > 1:
                line = paras[1]
                def grab(label, nxt):
                    mm = re.search(label + r':\s*(.*?)(?=\s+(?:' + nxt + r'):|$)', line)
                    return mm.group(1).strip() if mm else ''
                meta['casting'] = grab('Casting Time', 'Range|Components?|Duration')
                meta['range'] = grab('Range', 'Components?|Duration')
                meta['components'] = grab('Components?', 'Duration')
                meta['duration'] = grab('Duration', 'ZZZ')
                meta['ritual'] = 'Ritual' in meta['casting']
                meta['concentration'] = meta['duration'].startswith('Concentration')
            if p.get('homebrew'):
                h = p['homebrew']['meta']
                for key in ('name', 'level', 'school', 'classes', 'range', 'components', 'duration', 'ritual', 'concentration'):
                    meta[key] = h[key]
                meta['casting'] = h['casting_time']
                meta['homebrew'] = True
            spells.append(meta)
        elif p['entry_kind'] == 'feat':
            first = paras[0] if paras else ''
            prereq = ''
            mm = re.search(r'Prerequisite: ([^)]+)', first)
            if mm:
                prereq = mm.group(1).strip()
            feats.append({'name': p['title'], 'url': p['path'], 'category': p.get('feat_category') or '', 'prerequisite': prereq})
        elif p['entry_kind'] == 'background':
            first = ' '.join(paras)
            def field(label):
                mm = re.search(label + r':\s*(.*?)(?=\s+(?:Ability Scores|Feat|Skill Proficiencies|Tool Proficiency|Equipment):|$)', first)
                return mm.group(1).strip() if mm else ''
            abilities = field('Ability Scores')
            feat = re.sub(r'\s*\(see .*?\)', '', field('Feat')).strip()
            skills = field('Skill Proficiencies')
            backgrounds.append({'name': p['title'], 'url': p['path'], 'abilities': [a.strip() for a in abilities.split(',') if a.strip()], 'feat': feat, 'skills': skills})
        elif p['entry_kind'] == 'magic-item':
            first = paras[0] if paras else ''
            tm = re.match(r'Wondrous Item|Armor|Potion|Ring|Rod|Scroll|Staff|Wand|Weapon', first)
            typ = tm.group(0) if tm else first.split(',')[0].strip()
            first_block = next((x for x in p['blocks'] if x['type'] == 'p'), None)
            header = ''.join(t for t, st in first_block['runs'] if st == 'i').strip() if first_block else ''
            header = header or first
            mr = re.search(r'Rarity Varies|Very Rare|Uncommon|Common|Rare|Legendary|Artifact', header)
            rarity = mr.group(0) if mr else ''
            if re.search(r'(?:Common|Rare|Legendary).*?\bor\b.*?(?:Common|Rare|Legendary)', header):
                rarity = 'Rarity Varies'
            attune = 'Requires Attunement' in header
            items.append({'name': p['title'], 'url': p['path'], 'type': typ, 'rarity': rarity, 'attunement': attune})
        elif p['entry_kind'] == 'monster':
            first = paras[0] if paras else ''
            size = ''
            for sname in ['Tiny', 'Small', 'Medium', 'Large', 'Huge', 'Gargantuan']:
                if first.startswith(sname) or first.startswith(sname + ' or'):
                    size = sname
                    break
            typ = ''
            mm = re.search(r'(?:Tiny|Small|Medium|Large|Huge|Gargantuan)(?: or \w+)? ([A-Za-z]+)', first)
            if mm:
                typ = mm.group(1)
            cr = ''
            mm = re.search(r'\bCR\s+([0-9/]+)', text)
            if mm:
                cr = mm.group(1)
            monsters.append({'name': p['title'], 'url': p['path'], 'size': size, 'type': typ, 'cr': cr})

    # Write site
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    nav_sections = []
    seen = set()
    for name, slug, label in CHAPTERS:
        if slug not in seen:
            seen.add(slug)
            nav_sections.append((slug, label))

    def nav_html(path):
        items = [f'<a href="{rel(path, "index.html")}">Home</a>']
        for slug, label in nav_sections:
            items.append(f'<a href="{rel(path, slug + "/index.html")}">{esc(label)}</a>')
        items.append(f'<a href="{rel(path, "spells/index.html")}">Spell Index</a>')
        items.append(f'<a href="{rel(path, "feats/index.html")}">Feat Index</a>')
        items.append(f'<a href="{rel(path, "character-origins/backgrounds.html")}">Background Index</a>')
        items.append(f'<a href="{rel(path, "magic-items/index.html")}">Magic Item Index</a>')
        items.append(f'<a href="{rel(path, "monsters/index.html")}">Monster Index</a>')
        items.append(f'<a href="{rel(path, "tools/point-buy.html")}">Point Buy Calculator</a>')
        items.append(f'<a href="{rel(path, "tools/spell-review.html")}">Spell Review</a>')
        items.append(f'<a href="{rel(path, "tools/feat-review.html")}">Feat Review</a>')
        items.append(f'<a href="{rel(path, "legal.html")}">Legal</a>')
        return '\n'.join(items)

    def page_shell(path, title, crumbs, body, extra_head=''):
        crumb = ' <span>›</span> '.join(
            (f'<a href="{rel(path, u)}">{esc(t)}</a>' if u else esc(t)) for t, u in crumbs
        )
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · SRD 5.2.1</title>
<link rel="stylesheet" href="{rel(path, 'assets/style.css')}">
{extra_head}
</head>
<body>
<header class="top">
<button id="nav-toggle" aria-label="Menu">☰</button>
<a class="brand" href="{rel(path, 'index.html')}">SRD 5.2.1</a>
<a class="top-link" href="{rel(path, 'tools/point-buy.html')}">Point Buy</a>
<a class="top-link" href="{rel(path, 'tools/spell-review.html')}">Spell Review</a>
<a class="top-link" href="{rel(path, 'tools/feat-review.html')}">Feat Review</a>
<form class="search" action="{rel(path, 'search.html')}" method="get">
<input type="search" name="q" placeholder="Search the SRD" aria-label="Search">
</form>
<button id="theme-toggle" aria-label="Toggle dark mode">◐</button>
</header>
<div class="layout">
<nav class="sidenav" id="sidenav">
{nav_html(path)}
</nav>
<main>
<nav class="crumbs">{crumb}</nav>
{body}
</main>
</div>
<footer>
<p>{esc(ATTRIB)}</p>
<p><a href="{rel(path, 'legal.html')}">Legal information</a></p>
</footer>
<script src="{rel(path, 'assets/site.js')}"></script>
</body>
</html>
'''

    def toc_for(p):
        heads = []
        def walk(bs):
            for b in bs:
                if b['type'] == 'heading' and b['level'] in (2, 3, 4, 5, 'sbhead'):
                    heads.append(b)
                if b['type'] == 'sidebar':
                    walk(b['blocks'])
        walk(p['blocks'])
        if len(heads) < 2:
            return '', {}
        ids = {}
        used = set()
        items = []
        for h in heads:
            base = slugify(h['text'])
            hid = base
            k = 2
            while hid in used:
                hid = f'{base}-{k}'
                k += 1
            used.add(hid)
            ids[id(h)] = hid
            lvl = h['level'] if isinstance(h['level'], int) else 3
            items.append(f'<li class="lvl-{lvl}"><a href="#{hid}">{esc(h["text"])}</a></li>')
        return ('<nav class="toc"><details' + (' open' if len(heads) <= 8 else '') + '><summary><strong>On this page</strong></summary><ul>' + ''.join(items) + '</ul></details></nav>'), ids

    # heading ids also for entry title
    for p in pages:
        toc, ids = toc_for(p)
        body = render_blocks(p['blocks'], linker, p['path'], ids)
        if p.get('homebrew'):
            h = p['homebrew']
            if h.get('glossary'):
                original = h['original_blocks']
            else:
                original = homebrew.readable_original(p, block_text)
            original_ids = {}
            def collect(bs):
                for b in bs:
                    if b['type'] == 'heading':
                        original_ids[id(b)] = 'original-srd-' + str(len(original_ids) + 1)
                    elif b['type'] == 'sidebar':
                        collect(b['blocks'])
            collect(original)
            original_html = render_blocks(original, None, p['path'], original_ids)
            label = 'Changed from SRD'
            if h['original_title'] != p['title']:
                label += ' — originally ' + esc(h['original_title'])
            note = (
                '<p class="homebrew-note">' + homebrew.BADGE + ' '
                + '<a class="homebrew-original-link" href="' + esc(os.path.basename(p['path'])) + '#original-srd">'
                + label + '</a></p>'
            )
            if h.get('new'):
                note = '<p class="homebrew-note">' + homebrew.BADGE + ' Added to the SRD</p>'
            body = re.sub(r'(</h\d>)', lambda m: m.group(1) + '\n' + note, body, count=1)
            if not h.get('new'):
              body += (
                '<details class="original-srd" id="original-srd">'
                '<summary>Original SRD version</summary>'
                + original_html + '</details>'
              )
        # child links on chapter pages
        if p['kind'] == 'chapter':
            kids = [q for q in section_pages[p['slug']] if q is not p and q['kind'] == 'section']
            if kids:
                body += '<h2>Sections</h2><ul class="cards">' + ''.join(f'<li><a href="{rel(p["path"], q["path"])}">{esc(q["title"])}</a>{homebrew_badge(q)}</li>' for q in kids) + '</ul>'
            ents = [q for q in section_pages[p['slug']] if q['kind'] not in ('section', 'chapter')]
            if ents and p['slug'] in ('spells', 'feats', 'magic-items', 'monsters', 'rules-glossary', 'character-origins'):
                body += '<h2>Entries</h2><ul class="entry-list">' + ''.join(f'<li><a href="{rel(p["path"], q["path"])}">{esc(q["title"])}</a>{homebrew_badge(q)}</li>' for q in ents) + '</ul>'
        if p['kind'] == 'section':
            # entries that belong under this section: those whose crumbs include this path
            ents = [q for q in pages if q.get('parent') is p and q['kind'] not in ('section', 'chapter')]
            if ents:
                body += '<h2>Entries</h2><ul class="entry-list">' + ''.join(f'<li><a href="{rel(p["path"], q["path"])}">{esc(q["title"])}</a>{homebrew_badge(q)}</li>' for q in ents) + '</ul>'
        if p.get('homebrew_changes'):
            for ci, change in enumerate(p['homebrew_changes'], 1):
                original = change['original']
                oids = {}
                def collect_original(bs):
                    for b in bs:
                        if b['type'] == 'heading':
                            oids[id(b)] = f'original-class-{ci}-{len(oids) + 1}'
                        elif b['type'] == 'sidebar':
                            collect_original(b['blocks'])
                collect_original(original)
                body += (
                    f'<details class="original-srd" id="original-class-{ci}">'
                    f'<summary>Original SRD version — {esc(change["heading"])}</summary>'
                    + render_blocks(original, None, p['path'], oids) + '</details>'
                )
        if hb.get('conditions') and p['path'] == 'rules-glossary/rules-definitions.html':
            body += (
                '<h2 id="conditions">Conditions</h2><ul class="entry-list">'
                + ''.join(
                    f'<li><a href="{esc(rel(p["path"], c["url"]))}">{esc(c["name"])}</a>{homebrew_badge(c)}</li>'
                    for c in hb['conditions']
                )
                + '</ul>'
            )
        html_out = page_shell(p['path'], p['title'], p['crumbs'], toc + body)
        dest = os.path.join(OUT, p['path'])
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, 'w').write(html_out)

    for old_path, new_path in hb['redirects']:
        dest_path, sep, frag = new_path.partition('#')
        target = next(p for p in pages if p['path'] == dest_path)
        title = hb.get('redirect_titles', {}).get(old_path, target['title'])
        relative = os.path.relpath(dest_path, os.path.dirname(old_path) or '.').replace(os.sep, '/')
        href = esc(relative + (sep + frag if sep else ''))
        redirect = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · SRD 5.2.1</title>
<meta http-equiv="refresh" content="0; url={href}">
<link rel="canonical" href="{href}">
</head>
<body>
<p>This spell has moved to <a href="{href}">{esc(title)}</a>.</p>
</body>
</html>
"""
        with open(os.path.join(OUT, old_path), 'w') as f:
            f.write(redirect)

    for d in hb['deleted']:
        if d.get('redirect'):
            continue
        body = (f'<h1>{esc(d["name"])}</h1><p>This spell has been removed from this homebrew version.</p>'
                '<p><a href="index.html">Browse the spell index</a></p>')
        with open(os.path.join(OUT, d['path']), 'w') as f:
            f.write(page_shell(d['path'], d['name'], [('Home', 'index.html'), ('Spells', 'spells/index.html')], body))

    # indexes
    def write_index(path, title, data, columns, filters, crumbs):
        cols = ''.join(f'<th data-key="{k}" tabindex="0">{esc(lbl)}</th>' for k, lbl in columns)
        filt = ''.join(filters)
        key = slugify(title)
        os.makedirs(os.path.join(OUT, 'assets', 'data'), exist_ok=True)
        with open(os.path.join(OUT, 'assets', 'data', key + '.json'), 'w') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        existing = os.path.join(OUT, path)
        overview = ''
        if os.path.exists(existing) and path.endswith('/index.html'):
            overview_path = path[:-len('index.html')] + 'overview.html'
            with open(existing) as f:
                old = f.read()
            with open(os.path.join(OUT, overview_path), 'w') as f:
                f.write(old)
            overview = f'<p class="section-link"><a href="overview.html">{esc(title)} chapter contents and sections</a></p>'
        fallback = '<noscript><ul>' + ''.join(
            f'<li><a href="{rel(path, row["url"])}">{esc(row["name"])}</a>{homebrew_badge(row)}</li>' for row in data
        ) + '</ul></noscript>'
        body = f"""<h1>{esc(title)}</h1>
{overview}
<div class="filters" id="filters">{filt}<button id="reset-filters" type="button">Clear filters</button></div>
<p id="count" aria-live="polite"></p>
<div class="table-wrap"><table id="index-table" class="index" data-src="{rel(path, 'assets/data/' + key + '.json')}">
<thead><tr>{cols}</tr></thead>
<tbody></tbody>
</table></div>
{fallback}
<script>window.INDEX_COLS = {json.dumps([k for k,_ in columns])};</script>
<script src="{rel(path, 'assets/index.js')}"></script>
"""
        os.makedirs(os.path.dirname(existing), exist_ok=True)
        with open(existing, 'w') as f:
            f.write(page_shell(path, title, crumbs, body))

    def select(id_, label, values):
        opts = ''.join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in values)
        return f'<label>{esc(label)} <select data-filter="{id_}"><option value="">Any</option>{opts}</select></label>'

    def text_filter():
        return '<label>Search <input type="search" data-filter="q" placeholder="Name"></label>'

    schools = sorted({s['school'] for s in spells if s['school']})
    classes = sorted({c for s in spells for c in s['classes']})
    write_index('spells/index.html', 'Spells', spells,
        [('name','Name'),('level','Level'),('school','School'),('classes','Classes'),('casting','Casting Time'),('range','Range'),('components','Components'),('duration','Duration')],
        [text_filter(),
         select('level', 'Level', ['0','1','2','3','4','5','6','7','8','9']),
         select('school', 'School', schools),
         select('classes', 'Class', classes),
         select('casting', 'Casting Time', sorted({s['casting'] for s in spells if s['casting']})),
         select('ritual', 'Ritual', ['Yes','No']),
         select('concentration', 'Concentration', ['Yes','No']),
         select('range', 'Range', sorted({s['range'] for s in spells if s['range']})),
         select('components', 'Components', ['V','S','M'])],
        [('Home','index.html'),('Spells','spells/index.html')])

    write_index('feats/index.html', 'Feats', feats,
        [('name','Name'),('category','Category'),('prerequisite','Prerequisite')],
        [text_filter(), select('category','Category',['Origin','General','Fighting Style','Epic Boon']),
         select('prerequisite','Prerequisite', sorted({f['prerequisite'] for f in feats if f['prerequisite']}) + ['None'])],
        [('Home','index.html'),('Feats','feats/index.html')])

    abilities = sorted({a for b in backgrounds for a in b['abilities']})
    skillset = sorted({sk.strip() for b in backgrounds for sk in re.split(r',| and ', b['skills']) if sk.strip()})
    write_index('character-origins/backgrounds.html', 'Backgrounds', backgrounds,
        [('name','Name'),('abilities','Ability Scores'),('skills','Skill Proficiencies'),('feat','Origin Feat')],
        [text_filter(), select('abilities','Ability Score', abilities), select('skills','Skill', skillset), select('feat','Origin Feat', sorted({b['feat'] for b in backgrounds if b['feat']}))],
        [('Home','index.html'),('Character Origins','character-origins/index.html'),('Backgrounds','character-origins/backgrounds.html')])

    write_index('magic-items/index.html', 'Magic Items', items,
        [('name','Name'),('type','Type'),('rarity','Rarity'),('attunement','Attunement')],
        [text_filter(), select('rarity','Rarity',['Common','Uncommon','Rare','Very Rare','Legendary','Artifact','Rarity Varies']),
         select('type','Type', sorted({i['type'] for i in items if i['type']})),
         select('attunement','Attunement',['Yes','No'])],
        [('Home','index.html'),('Magic Items','magic-items/index.html')])

    def cr_key(m):
        cr = m['cr']
        if '/' in cr:
            a,b = cr.split('/')
            return int(a)/int(b)
        try:
            return float(cr)
        except:
            return 99
    crs = sorted({m['cr'] for m in monsters if m['cr']}, key=lambda c: cr_key({'cr': c}))
    write_index('monsters/index.html', 'Monsters', monsters,
        [('name','Name'),('cr','CR'),('type','Type'),('size','Size')],
        [text_filter(), select('cr','CR', crs), select('type','Type', sorted({m['type'] for m in monsters if m['type']})), select('size','Size',['Tiny','Small','Medium','Large','Huge','Gargantuan'])],
        [('Home','index.html'),('Monsters','monsters/index.html')])

    # home
    cards = ''.join(f'<li><a href="{slug}/index.html"><strong>{esc(label)}</strong></a></li>' for slug, label in nav_sections)
    home_body = f'''<h1>System Reference Document 5.2.1</h1>
<p>A navigable reference for the 2024 System Reference Document. Use the sidebar, search, and indexes to move between rules, classes, spells, items, and monsters.</p>
<ul class="cards">{cards}</ul>
<h2>Indexes</h2>
<ul class="cards">
<li><a href="spells/index.html">Spells</a></li>
<li><a href="feats/index.html">Feats</a></li>
<li><a href="character-origins/backgrounds.html">Backgrounds</a></li>
<li><a href="magic-items/index.html">Magic Items</a></li>
<li><a href="monsters/index.html">Monsters</a></li>
</ul>
<h2>Tools</h2>
<ul class="cards">
<li><a href="tools/point-buy.html"><strong>Point Buy Calculator</strong></a></li>
<li><a href="tools/spell-review.html"><strong>Spell Review</strong></a></li>
<li><a href="tools/feat-review.html"><strong>Feat Review</strong></a></li>
</ul>'''
    open(os.path.join(OUT, 'index.html'), 'w').write(page_shell('index.html', 'Home', [('Home','index.html')], home_body))

    legal = f'''<h1>Legal Information</h1>
<p>The System Reference Document 5.2.1 (“SRD 5.2.1”) is provided free of charge by Wizards of the Coast LLC (“Wizards”) under the terms of the Creative Commons Attribution 4.0 International License (“CC-BY-4.0”).</p>
<blockquote><p>{esc(ATTRIB)}</p></blockquote>
<p>This site is an unofficial reference presentation of that document. It is not affiliated with or endorsed by Wizards of the Coast.</p>'''
    open(os.path.join(OUT, 'legal.html'), 'w').write(page_shell('legal.html', 'Legal Information', [('Home','index.html'),('Legal','legal.html')], legal))

    search_body = '''<h1>Search</h1>
<form class="search big" onsubmit="return false"><input id="search-q" type="search" placeholder="Search titles and text" autofocus></form>
<p id="search-count"></p>
<ul id="search-results" class="entry-list"></ul>
<script src="assets/search.js"></script>'''
    open(os.path.join(OUT, 'search.html'), 'w').write(page_shell('search.html', 'Search', [('Home','index.html'),('Search','search.html')], search_body))

    # Point Buy Calculator (2024 SRD 5.2.1 rules)
    pb_bgs_json = json.dumps(backgrounds, ensure_ascii=False)
    pb_body = f'''<h1>Point Buy Calculator</h1>
<p>Build ability scores using the 2024 <a href="../character-creation/create-your-character.html#step-3-ability-scores">Point Cost</a> rules (27 points, base scores 8–15) and apply a <a href="../character-origins/backgrounds.html">Background</a> ability score adjustment (+2/+1 or +1/+1/+1 to three abilities, maximum 20).</p>
<div class="pb-controls">
  <label>Background
    <select id="pb-background">
      <option value="">Custom / Any Background</option>
    </select>
  </label>
  <label>Background Bonus Method
    <select id="pb-bonus-mode">
      <option value="2-1">+2 and +1</option>
      <option value="1-1-1">+1 to three abilities</option>
    </select>
  </label>
  <div class="pb-actions">
    <button type="button" id="pb-reset">Reset All</button>
  </div>
</div>
<div id="pb-bg-info" class="pb-bg-info" hidden></div>
<div class="table-wrap">
  <table class="pb-table">
    <thead>
      <tr>
        <th>Ability</th>
        <th class="num">Base</th>
        <th class="num">+ / −</th>
        <th>Background Bonus</th>
        <th class="num">Total</th>
        <th class="num">Modifier</th>
        <th class="num">Cost</th>
      </tr>
    </thead>
    <tbody id="pb-ability-table"></tbody>
  </table>
</div>
<div class="pb-summary">
  <span>Points used: <strong id="pb-points-used">0</strong> / 27</span>
  <span class="pb-remaining">Remaining: <strong id="pb-points-left">27</strong></span>
</div>
<h2>Ability Score Point Costs (SRD 5.2.1)</h2>
<div class="table-wrap">
  <table>
    <thead><tr><th class="num">Score</th><th class="num">Cost</th><th class="num">Score</th><th class="num">Cost</th></tr></thead>
    <tbody>
      <tr><td class="num">8</td><td class="num">0</td><td class="num">12</td><td class="num">4</td></tr>
      <tr><td class="num">9</td><td class="num">1</td><td class="num">13</td><td class="num">5</td></tr>
      <tr><td class="num">10</td><td class="num">2</td><td class="num">14</td><td class="num">7</td></tr>
      <tr><td class="num">11</td><td class="num">3</td><td class="num">15</td><td class="num">9</td></tr>
    </tbody>
  </table>
</div>
<p>See <a href="../character-creation/create-your-character.html">Create Your Character</a> for full ability score rules and <a href="../character-origins/backgrounds.html">Backgrounds</a> to compare origin options.</p>
<script>window.SRD_BACKGROUNDS = {pb_bgs_json};</script>
<script src="../assets/point-buy.js"></script>'''
    os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
    open(os.path.join(OUT, 'tools', 'point-buy.html'), 'w').write(
        page_shell('tools/point-buy.html', 'Point Buy Calculator', [('Home', 'index.html'), ('Point Buy Calculator', 'tools/point-buy.html')], pb_body)
    )

    # Spell Review / Feat Review tools: step through every entry one at a time.
    def review_body_html(url):
        with open(os.path.join(OUT, url)) as f:
            src = f.read()
        m = re.search(r'<main>\n<nav class="crumbs">.*?</nav>\n(.*?)\n</main>', src, re.S)
        if not m:
            raise RuntimeError('review: could not extract body of ' + url)
        # Drop the entry heading's id: it equals the slug used in the review URL hash,
        # and a matching id would make the browser scroll down to that heading.
        body = m.group(1)
        body = re.sub(
            r'(<a class="homebrew-original-link" href=")[^"]+(")',
            lambda mm: mm.group(1) + esc(rel('tools/spell-review.html', url)) + '#original-srd' + mm.group(2),
            body,
        )
        return re.sub(r'^<h\d id="[^"]*">', lambda mm: '<' + mm.group(0)[1:].split(' ')[0] + '>', body, count=1)

    def review_sort_name(name):
        return name.lower().replace('’', '').replace("'", '')

    spell_level_labels = {'0': 'Cantrip'}
    for n, word in enumerate(['1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th'], start=1):
        spell_level_labels[str(n)] = word + '-level'
    review_spells = sorted(spells, key=lambda s: (int(s['level']), review_sort_name(s['name'])))
    spell_items = [{
        'slug': os.path.basename(s['url'])[:-5], 'name': s['name'], 'url': s['url'],
        'group': s['level'], 'groupLabel': spell_level_labels[s['level']],
        'html': review_body_html(s['url']),
    } for s in review_spells]

    feat_categories = ['Origin', 'General', 'Fighting Style', 'Epic Boon']
    unknown = sorted({f['category'] for f in feats} - set(feat_categories))
    if unknown:
        raise RuntimeError('review: unknown feat categories ' + repr(unknown))
    review_feats = sorted(feats, key=lambda f: (feat_categories.index(f['category']), review_sort_name(f['name'])))
    feat_items = [{
        'slug': os.path.basename(f['url'])[:-5], 'name': f['name'], 'url': f['url'],
        'group': slugify(f['category']), 'groupLabel': f['category'] + ' Feat' if f['category'] in ('Origin', 'General') else f['category'],
        'html': review_body_html(f['url']),
    } for f in review_feats]

    def write_review(kind, title, noun, items, group_word, intro):
        cfg = {'kind': kind, 'title': title, 'storageKey': 'srd-' + kind + '-review', 'items': items}
        if kind == 'spell' and (hb['renamed'] or hb['deleted']):
            aliases = {}
            removed = {}
            for r in hb['renamed']:
                old = os.path.basename(r['old_path'])[:-5]
                new = os.path.basename(r['new_path'])[:-5]
                if old != new:
                    aliases[old] = new
            for d in hb['deleted']:
                old = os.path.basename(d['path'])[:-5]
                key = (int(d['level']), review_sort_name(d['name']))
                following = [x for x in review_spells if (int(x['level']), review_sort_name(x['name'])) >= key]
                target = following[0] if following else (review_spells[-1] if review_spells else None)
                if target:
                    removed[old] = os.path.basename(target['url'])[:-5]
            cfg['aliases'] = aliases
            cfg['removed'] = removed
        data_js = 'window.SRD_REVIEW = ' + json.dumps(cfg, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n'
        open(os.path.join(OUT, 'assets', kind + '-review-data.js'), 'w').write(data_js)
        path = 'tools/' + kind + '-review.html'
        body = f'''<h1>{esc(title)}</h1>
<p>{intro}</p>
<div class="rv-controls">
  <label class="rv-jump">Jump to {noun}
    <input type="search" id="rv-search" placeholder="Type a {noun} name…" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="rv-list" aria-autocomplete="list">
    <ul class="rv-list" id="rv-list" role="listbox" hidden></ul>
  </label>
  <label class="rv-group">{group_word}
    <select id="rv-group" aria-label="Jump to the first {noun} of a {group_word.lower()}"></select>
  </label>
  <label class="rv-reviewed-box"><input type="checkbox" id="rv-reviewed"> Reviewed</label>
  <span class="rv-count" id="rv-reviewed-count" aria-live="polite"></span>
</div>
<div class="rv-stage" id="rv-stage">
  <button type="button" class="rv-arrow" id="rv-prev" aria-label="Previous {noun}" title="Previous (Left arrow)">‹</button>
  <article class="rv-card" id="rv-content" aria-live="polite"></article>
  <button type="button" class="rv-arrow" id="rv-next" aria-label="Next {noun}" title="Next (Right arrow)">›</button>
</div>
<div class="rv-nav-bottom">
  <button type="button" id="rv-prev-bottom" aria-label="Previous {noun}">‹ Previous</button>
  <span class="rv-pos" id="rv-pos-bottom" aria-live="polite"></span>
  <button type="button" id="rv-next-bottom" aria-label="Next {noun}">Next ›</button>
</div>
<p class="rv-meta"><a id="rv-open" href="#">Open this {noun}’s own page</a></p>
<p class="rv-meta"><span>Use the ‹ › buttons or the left and right arrow keys. Your place and reviewed marks are saved in this browser.</span></p>
<noscript><p>This tool needs JavaScript. See the <a href="../{kind}s/index.html">{noun.title()} Index</a> instead.</p></noscript>
<script src="../assets/{kind}-review-data.js"></script>
<script src="../assets/review.js"></script>'''
        os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
        open(os.path.join(OUT, path), 'w').write(
            page_shell(path, title, [('Home', 'index.html'), (title, path)], body)
        )

    write_review('spell', 'Spell Review', 'spell', spell_items, 'Spell level',
                 f'Step through all {len(spell_items)} spells one at a time: cantrips first, then each spell level, alphabetical within each level.')
    write_review('feat', 'Feat Review', 'feat', feat_items, 'Category',
                 f'Step through all {len(feat_items)} feats one at a time: Origin, General, Fighting Style, then Epic Boon feats, alphabetical within each category.')

    # search index
    sindex = []
    for p in pages:
        text = ' '.join(block_text(b) for b in p['blocks'])
        text = re.sub(r'\s+', ' ', text).strip()
        item = {'title': p['title'], 'url': p['path'], 'section': p['section'], 'text': text[:4000]}
        if p.get('homebrew'):
            item['homebrew'] = True
            if p['homebrew']['original_title'] != p['title']:
                item['alias'] = p['homebrew']['original_title']
        sindex.append(item)
    for f in hb['features']:
        sindex.append({'title': f['name'], 'url': f['url'], 'section': 'Classes',
                       'text': f['class'] + ' — ' + f['title'] + '. ' + f['text'],
                       'homebrew': True})
    os.makedirs(os.path.join(OUT, 'assets'), exist_ok=True)
    sindex.append({'title': 'Point Buy Calculator', 'url': 'tools/point-buy.html', 'section': 'Tools', 'text': '2024 D&D 5e SRD 5.2.1 ability score point buy calculator 27 points scores 8 to 15 background ability score increase +2/+1 +1/+1/+1 Acolyte Criminal Sage Soldier'})
    sindex.append({'title': 'Spell Review', 'url': 'tools/spell-review.html', 'section': 'Tools', 'text': 'Spell review tool step through every spell one at a time cantrips by level alphabetical previous next arrows jump resume reviewed progress homebrew changes'})
    sindex.append({'title': 'Feat Review', 'url': 'tools/feat-review.html', 'section': 'Tools', 'text': 'Feat review tool step through every feat one at a time origin general fighting style epic boon alphabetical previous next arrows jump resume reviewed progress homebrew changes'})
    open(os.path.join(OUT, 'assets', 'search-index.json'), 'w').write(json.dumps(sindex, ensure_ascii=False))

    write_assets()

    counts = {
        'pages': len(pages),
        'spells': len(spells),
        'feats': len(feats),
        'backgrounds': len(backgrounds),
        'magic_items': len(items),
        'monsters': len(monsters),
        'tables': sum(1 for b in blocks if b['type'] == 'table'),
        'link_names': len(entries),
    }
    json.dump(counts, open(os.path.join(ROOT, 'source', 'site_counts.json'), 'w'), indent=2)
    print(json.dumps(counts, indent=2))

def write_assets():
    css = r'''
:root { --bg:#f7f4ee; --fg:#1d1a16; --muted:#5c564c; --card:#fff; --line:#ddd4c6; --accent:#7a2e2e; --link:#7a2e2e; --side:#efe8dc; --th:#efe4d4; }
[data-theme="dark"] { --bg:#161412; --fg:#ece7df; --muted:#b7afa3; --card:#211e1b; --line:#3a342c; --accent:#e0a070; --link:#f0b27a; --side:#1d1a17; --th:#2a2520; }
* { box-sizing: border-box; }
body { margin:0; font-family: Georgia, "Times New Roman", serif; background:var(--bg); color:var(--fg); line-height:1.55; }
a { color: var(--link); text-underline-offset: .12em; }
.sidenav a { padding: .3rem .4rem; }
table { font-family: system-ui, sans-serif; }
.toc summary { cursor: pointer; }
.top { display:flex; gap:.6rem; align-items:center; padding:.6rem .8rem; border-bottom:1px solid var(--line); background:var(--card); position:sticky; top:0; z-index:5; }
.brand { font-weight:bold; text-decoration:none; color:var(--fg); }
.search { flex:1; }
.search input, .filters input, .filters select, #search-q { width:100%; padding:.4rem .5rem; border:1px solid var(--line); border-radius:6px; background:var(--bg); color:var(--fg); }
button { background:var(--side); color:var(--fg); border:1px solid var(--line); border-radius:6px; padding:.3rem .55rem; cursor:pointer; }
.layout { display:flex; align-items:flex-start; }
.sidenav { width:230px; flex:none; background:var(--side); border-right:1px solid var(--line); padding:.8rem; position:sticky; top:3.2rem; max-height:calc(100vh - 3.2rem); overflow:auto; }
.sidenav a { display:block; padding:.28rem .2rem; text-decoration:none; }
main { flex:1; min-width:0; padding:1rem 1.2rem 2rem; max-width:980px; }
.crumbs { color:var(--muted); font-size:.92rem; margin-bottom:.6rem; }
.crumbs span { margin:0 .3rem; }
h1,h2,h3,h4,h5 { line-height:1.25; }
.table-wrap { overflow-x:auto; margin: .8rem 0 1.1rem; }
table { border-collapse: collapse; width:100%; background:var(--card); font-size:.95rem; }
th, td { border:1px solid var(--line); padding:.28rem .45rem; vertical-align:top; text-align:left; }
th { background:var(--th); }
.index th { cursor:pointer; }
td.num, th.group { text-align:center; }
tr.footnote td { font-size: .88em; }
tr.category th { text-align:left; font-style:italic; }
.table-title { font-weight:bold; margin:.6rem 0 .2rem; }
.sidebar-note { border-left:4px solid var(--accent); background:var(--card); padding:.4rem .8rem; margin:1rem 0; }
.toc { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.5rem .8rem; margin-bottom:1rem; }
.toc ul { margin:.3rem 0; padding-left:1rem; }
.toc .lvl-3 { margin-left:.6rem; }
.toc .lvl-4, .toc .lvl-5 { margin-left:1.2rem; }
.cards, .entry-list { list-style:none; padding:0; display:grid; grid-template-columns:repeat(auto-fill, minmax(180px, 1fr)); gap:.5rem; }
.cards a, .entry-list a { display:block; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.55rem .7rem; text-decoration:none; }
.filters { display:flex; flex-wrap:wrap; gap:.5rem; margin:.6rem 0; }
.filters label { display:flex; flex-direction:column; font-size:.85rem; min-width:140px; flex:1; }
footer { border-top:1px solid var(--line); padding:.8rem 1rem 1.4rem; color:var(--muted); font-size:.85rem; }
.stat-name { background:var(--th); padding:.3rem .5rem; }
.top-link { text-decoration:none; font-weight:600; font-size:.92rem; padding:.25rem .55rem; border:1px solid var(--line); border-radius:6px; background:var(--side); color:var(--fg); white-space:nowrap; }
.top-link:hover { border-color:var(--accent); color:var(--link); }
.pb-controls { display:flex; flex-wrap:wrap; gap:.75rem; align-items:flex-end; margin:1rem 0; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.75rem; }
.pb-controls label { display:flex; flex-direction:column; gap:.25rem; font-size:.88rem; font-weight:600; min-width:190px; flex:1; }
.pb-controls select, .pb-table select { padding:.4rem .5rem; border:1px solid var(--line); border-radius:6px; background:var(--bg); color:var(--fg); font-size:.92rem; }
.pb-actions { display:flex; align-items:flex-end; }
.pb-bg-info { background:var(--card); border-left:4px solid var(--accent); border-top:1px solid var(--line); border-right:1px solid var(--line); border-bottom:1px solid var(--line); border-radius:6px; padding:.55rem .8rem; margin:0 0 1rem; font-size:.92rem; }
.pb-table th, .pb-table td { vertical-align:middle; }
.pb-table .pb-ability { font-weight:600; white-space:nowrap; }
.pb-table .pb-ability small { display:block; font-weight:normal; color:var(--muted); font-size:.8rem; }
.pb-step { display:inline-flex; gap:.3rem; align-items:center; justify-content:center; }
.pb-step button { min-width:2rem; font-weight:bold; font-size:1rem; padding:.2rem .5rem; }
.pb-step button:disabled, .pb-table select:disabled { opacity:.45; cursor:not-allowed; }
.pb-mod { font-style:italic; color:var(--muted); }
.pb-summary { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:.6rem; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.65rem .9rem; margin:.6rem 0 1.4rem; font-size:1.05rem; }
.pb-remaining { color:var(--muted); }
@media (max-width: 600px) {
  .pb-table { font-size:.84rem; }
  .pb-table th, .pb-table td { padding:.25rem .3rem; }
  .pb-step button { min-width:1.75rem; padding:.18rem .35rem; }
  .top-link { font-size:.82rem; padding:.2rem .4rem; }
}
@media (max-width: 800px) {
  .sidenav { display:none; position:fixed; top:3.2rem; left:0; bottom:0; z-index:4; width:min(80vw, 280px); }
  .sidenav.open { display:block; }
  main { padding:.8rem; }
}
'''
    css = css.replace('@media (max-width: 800px) {', r'''
.rv-controls { display:flex; flex-wrap:wrap; gap:.75rem; align-items:flex-end; margin:.8rem 0; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.75rem; }
.rv-controls label { display:flex; flex-direction:column; gap:.25rem; font-size:.88rem; font-weight:600; }
.rv-controls select, .rv-controls input[type="search"] { padding:.4rem .5rem; border:1px solid var(--line); border-radius:6px; background:var(--bg); color:var(--fg); font-size:.95rem; font-family:inherit; }
.rv-jump { position:relative; flex:2; min-width:220px; }
.rv-jump input { width:100%; }
.rv-group { flex:1; min-width:170px; }
.rv-group select { width:100%; }
.rv-list { position:absolute; left:0; right:0; top:100%; z-index:6; margin:.2rem 0 0; padding:.25rem 0; list-style:none; max-height:min(60vh, 420px); overflow:auto; background:var(--card); border:1px solid var(--line); border-radius:6px; box-shadow:0 6px 18px rgba(0,0,0,.18); font-weight:normal; }
.rv-list li { padding:.3rem .7rem; cursor:pointer; }
.rv-list li.rv-list-group { cursor:default; font-size:.78rem; font-weight:700; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); padding-top:.45rem; }
.rv-list li.rv-list-empty { cursor:default; color:var(--muted); font-style:italic; }
.rv-list li.rv-active, .rv-list li[data-index]:hover { background:var(--side); }
.rv-list li.rv-current { font-weight:700; color:var(--accent); }
.rv-list li.rv-done::after { content:" ✓"; color:var(--accent); }
.rv-reviewed-box { flex-direction:row !important; align-items:center; gap:.4rem !important; padding-bottom:.35rem; }
.rv-reviewed-box input { width:1.15rem; height:1.15rem; accent-color:var(--accent); }
.rv-count { color:var(--muted); font-size:.92rem; padding-bottom:.45rem; margin-left:auto; }
.rv-stage { display:grid; grid-template-columns:auto minmax(0,1fr) auto; gap:.6rem; align-items:start; }
.rv-arrow { position:sticky; top:40vh; font-size:2.6rem; line-height:1; padding:.6rem .55rem; min-width:3rem; font-family:system-ui, sans-serif; color:var(--accent); }
.rv-arrow:hover:not(:disabled) { border-color:var(--accent); }
.rv-arrow:disabled, .rv-nav-bottom button:disabled { opacity:.35; cursor:not-allowed; }
.rv-card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:.4rem 1.1rem 1rem; min-width:0; }
.rv-card h4 { font-size:1.5rem; margin:.8rem 0 .5rem; }
.rv-is-reviewed .rv-card { border-color:var(--accent); }
.rv-meta { display:flex; justify-content:flex-end; gap:.6rem; flex-wrap:wrap; align-items:center; margin:.6rem 0 0; color:var(--muted); font-size:.95rem; }
.rv-nav-bottom { display:flex; justify-content:space-between; align-items:center; gap:.6rem; margin:.8rem 0 0; }
.rv-nav-bottom button { font-size:1.05rem; padding:.5rem 1rem; }
.rv-pos { font-weight:600; text-align:center; }
.homebrew-badge { display:inline-block; border:1px solid var(--line); border-radius:4px; padding:0 .35em; color:var(--muted); font-size:.72rem; font-weight:500; line-height:1.5; vertical-align:middle; white-space:nowrap; }
.homebrew-note { font-size:.88rem; color:var(--muted); }
.original-srd { margin-top:1.6rem; padding:.7rem 1rem; border:1px solid var(--line); border-radius:6px; color:var(--muted); }
.original-srd summary { cursor:pointer; font-weight:600; }
@media (max-width: 700px) {
  .rv-stage { grid-template-columns:minmax(0,1fr); }
  .rv-stage > .rv-arrow { display:none; }
  .rv-card { padding:.3rem .8rem .8rem; }
  .rv-count { margin-left:0; }
  .rv-nav-bottom { flex-wrap:wrap; justify-content:center; }
  .rv-nav-bottom .rv-pos { order:-1; flex-basis:100%; }
  .top { flex-wrap:wrap; }
  .top .search { order:5; flex-basis:100%; }
}
''' + '@media (max-width: 800px) {', 1)
    review_js = r'''(function () {
  'use strict';
  var cfg = window.SRD_REVIEW;
  if (!cfg || !cfg.items || !cfg.items.length) return;
  var items = cfg.items;
  var total = items.length;
  var KEY_POS = cfg.storageKey + ':current';
  var KEY_DONE = cfg.storageKey + ':reviewed';
  var bySlug = {};
  items.forEach(function (it, i) { bySlug[it.slug] = i; });
  Object.keys(cfg.aliases || {}).forEach(function (old) {
    var target = cfg.aliases[old];
    if (!(old in bySlug) && target in bySlug) bySlug[old] = bySlug[target];
  });
  Object.keys(cfg.removed || {}).forEach(function (old) {
    var target = cfg.removed[old];
    if (!(old in bySlug) && target in bySlug) bySlug[old] = bySlug[target];
  });

  var groups = [];
  var groupIndex = {};
  items.forEach(function (it, i) {
    if (!(it.group in groupIndex)) {
      groupIndex[it.group] = groups.length;
      groups.push({ key: it.group, label: it.groupLabel, first: i, count: 0 });
    }
    groups[groupIndex[it.group]].count++;
  });

  function $(id) { return document.getElementById(id); }
  var el = {
    prev: [$('rv-prev'), $('rv-prev-bottom')],
    next: [$('rv-next'), $('rv-next-bottom')],
    pos: [$('rv-pos'), $('rv-pos-bottom')],
    content: $('rv-content'),
    search: $('rv-search'),
    list: $('rv-list'),
    group: $('rv-group'),
    done: $('rv-reviewed'),
    doneCount: $('rv-reviewed-count'),
    open: $('rv-open'),
    stage: $('rv-stage')
  };

  function load(key, fallback) {
    try { var v = localStorage.getItem(key); return v === null ? fallback : v; } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* storage unavailable */ }
  }
  var reviewed = {};
  try {
    var arr = JSON.parse(load(KEY_DONE, '[]'));
    if (Array.isArray(arr)) arr.forEach(function (s) {
      if (s in (cfg.removed || {})) return;
      if (s in bySlug) reviewed[items[bySlug[s]].slug] = true;
    });
  } catch (e) { reviewed = {}; }

  function hashSlug() {
    var h = location.hash.replace(/^#/, '');
    try { h = decodeURIComponent(h); } catch (e) { /* keep raw */ }
    return h;
  }

  var current = 0;
  var h = hashSlug();
  if (h && h in bySlug) current = bySlug[h];
  else {
    var saved = load(KEY_POS, '');
    if (saved in bySlug) current = bySlug[saved];
  }

  function ordinal(n) {
    var s = ['th', 'st', 'nd', 'rd'], v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function positionInGroup(i) {
    var g = groups[groupIndex[items[i].group]];
    return { group: g, n: i - g.first + 1 };
  }

  function reviewedCount() {
    var c = 0;
    for (var k in reviewed) if (reviewed[k]) c++;
    return c;
  }

  function render(scroll) {
    var it = items[current];
    el.content.innerHTML = it.html;
    var pg = positionInGroup(current);
    var text = pg.group.label + ', ' + pg.n + ' of ' + pg.group.count + ' · ' + (current + 1) + ' of ' + total + ' overall';
    el.pos.forEach(function (p) { if (p) p.textContent = text; });
    el.prev.forEach(function (b) { if (b) b.disabled = current === 0; });
    el.next.forEach(function (b) { if (b) b.disabled = current === total - 1; });
    el.group.value = it.group;
    el.done.checked = !!reviewed[it.slug];
    el.doneCount.textContent = 'Reviewed: ' + reviewedCount() + ' of ' + total;
    el.open.href = '../' + it.url;
    el.stage.classList.toggle('rv-is-reviewed', !!reviewed[it.slug]);
    document.title = it.name + ' · ' + cfg.title + ' · SRD 5.2.1';
    save(KEY_POS, it.slug);
    if (hashSlug() !== it.slug) {
      try { history.replaceState(null, '', '#' + it.slug); }
      catch (e) { location.hash = it.slug; }
    }
    if (scroll) {
      var top = el.stage.getBoundingClientRect().top + window.pageYOffset - 70;
      if (window.pageYOffset > top) window.scrollTo(0, Math.max(0, top));
    }
  }

  function go(i, scroll) {
    if (i < 0 || i >= total) return;
    current = i;
    render(scroll !== false);
    closeList();
  }

  el.content.addEventListener('click', function (e) {
    var link = e.target.closest ? e.target.closest('a.homebrew-original-link') : null;
    if (!link) return;
    var original = el.content.querySelector('#original-srd');
    if (original) {
      e.preventDefault();
      original.open = true;
      original.scrollIntoView({block:'start'});
    }
  });

  el.prev.forEach(function (b) { if (b) b.addEventListener('click', function () { go(current - 1); }); });
  el.next.forEach(function (b) { if (b) b.addEventListener('click', function () { go(current + 1); }); });

  document.addEventListener('keydown', function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var t = e.target;
    var tag = t && t.tagName ? t.tagName.toLowerCase() : '';
    var typing = tag === 'input' || tag === 'select' || tag === 'textarea' || (t && t.isContentEditable);
    if (e.key === 'ArrowLeft' && !typing) { e.preventDefault(); go(current - 1); }
    else if (e.key === 'ArrowRight' && !typing) { e.preventDefault(); go(current + 1); }
  });

  window.addEventListener('hashchange', function () {
    var s = hashSlug();
    if (s in bySlug && bySlug[s] !== current) { current = bySlug[s]; render(true); }
  });

  // Group selector: jump to the first entry of that group.
  groups.forEach(function (g) {
    var o = document.createElement('option');
    o.value = g.key;
    o.textContent = g.label + ' (' + g.count + ')';
    el.group.appendChild(o);
  });
  el.group.addEventListener('change', function () {
    var g = groups[groupIndex[el.group.value]];
    if (g) go(g.first);
  });

  // Searchable jump list, in review order.
  var active = -1;
  var shown = [];
  function norm(s) { return s.toLowerCase().replace(/[’']/g, ''); }
  function closeList() {
    el.list.hidden = true;
    el.search.setAttribute('aria-expanded', 'false');
    active = -1;
  }
  function openList(filter) {
    var q = norm(filter || '').trim();
    shown = [];
    el.list.innerHTML = '';
    var lastGroup = null;
    items.forEach(function (it, i) {
      if (q && norm(it.name).indexOf(q) === -1) return;
      if (it.group !== lastGroup) {
        var hd = document.createElement('li');
        hd.className = 'rv-list-group';
        hd.setAttribute('role', 'presentation');
        hd.textContent = it.groupLabel;
        el.list.appendChild(hd);
        lastGroup = it.group;
      }
      var li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.id = 'rv-opt-' + i;
      li.dataset.index = i;
      li.textContent = it.name;
      if (reviewed[it.slug]) li.classList.add('rv-done');
      if (i === current) li.classList.add('rv-current');
      el.list.appendChild(li);
      shown.push(li);
    });
    if (!shown.length) {
      var none = document.createElement('li');
      none.className = 'rv-list-empty';
      none.textContent = 'No matches';
      el.list.appendChild(none);
    }
    el.list.hidden = false;
    el.search.setAttribute('aria-expanded', 'true');
    active = -1;
    var cur = el.list.querySelector('.rv-current');
    if (cur && !q) el.list.scrollTop = cur.offsetTop - el.list.clientHeight / 2;
  }
  function highlight(n) {
    if (!shown.length) return;
    if (active >= 0 && shown[active]) shown[active].classList.remove('rv-active');
    active = (n + shown.length) % shown.length;
    shown[active].classList.add('rv-active');
    shown[active].scrollIntoView({ block: 'nearest' });
    el.search.setAttribute('aria-activedescendant', shown[active].id);
  }
  el.search.addEventListener('focus', function () { openList(el.search.value); });
  el.search.addEventListener('input', function () { openList(el.search.value); });
  el.search.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (el.list.hidden) openList(el.search.value); highlight(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (el.list.hidden) openList(el.search.value); highlight(active - 1); }
    else if (e.key === 'Enter') {
      e.preventDefault();
      var pick = active >= 0 ? shown[active] : shown[0];
      if (pick) { go(parseInt(pick.dataset.index, 10)); el.search.value = ''; el.search.blur(); }
    } else if (e.key === 'Escape') { closeList(); el.search.blur(); }
  });
  el.list.addEventListener('mousedown', function (e) {
    var li = e.target.closest('li[data-index]');
    if (!li) return;
    e.preventDefault();
    go(parseInt(li.dataset.index, 10));
    el.search.value = '';
  });
  el.search.addEventListener('blur', function () { setTimeout(closeList, 120); });
  document.addEventListener('click', function (e) {
    if (!el.list.contains(e.target) && e.target !== el.search) closeList();
  });

  el.done.addEventListener('change', function () {
    var slug = items[current].slug;
    if (el.done.checked) reviewed[slug] = true; else delete reviewed[slug];
    save(KEY_DONE, JSON.stringify(Object.keys(reviewed).filter(function (k) { return reviewed[k]; })));
    el.doneCount.textContent = 'Reviewed: ' + reviewedCount() + ' of ' + total;
    el.stage.classList.toggle('rv-is-reviewed', !!reviewed[slug]);
  });

  render(false);

  // The hash names the entry, and entry headings share that id, so undo the browser's anchor scroll.
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  window.scrollTo(0, 0);
  window.addEventListener('load', function () { window.scrollTo(0, 0); });
})();
'''
    js = r'''
(function(){
  const root = document.documentElement;
  const saved = localStorage.getItem('theme');
  if (saved) root.setAttribute('data-theme', saved);
  else if (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) root.setAttribute('data-theme','dark');
  const t = document.getElementById('theme-toggle');
  if (t) t.onclick = () => {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
  };
  function openOriginal() {
    if (location.hash === '#original-srd') {
      const original = document.getElementById('original-srd');
      if (original) { original.open = true; original.scrollIntoView({block:'start'}); }
    }
  }
  document.querySelectorAll('a.homebrew-original-link').forEach(function (link) {
    link.addEventListener('click', function () {
      const original = document.getElementById('original-srd');
      if (original) original.open = true;
    });
  });
  window.addEventListener('hashchange', openOriginal);
  openOriginal();
  const n = document.getElementById('nav-toggle');
  if (n) n.onclick = () => document.getElementById('sidenav').classList.toggle('open');
})();
'''
    index_js = r'''
(function(){
  let data = window.INDEX_DATA || [];
  const cols = window.INDEX_COLS || [];
  const tbody = document.querySelector('#index-table tbody');
  const count = document.getElementById('count');
  let sortKey = 'name';
  let sortDir = 1;
  function val(row, key){
    const v = row[key];
    if (Array.isArray(v)) return v.join(', ');
    if (typeof v === 'boolean') return v ? 'Yes' : 'No';
    return v == null ? '' : String(v);
  }
  function matches(row){
    const filters = document.querySelectorAll('[data-filter]');
    for (const f of filters) {
      const key = f.getAttribute('data-filter');
      const q = f.value.trim();
      if (!q) continue;
      if (key === 'q') {
        if (!row.name.toLowerCase().includes(q.toLowerCase())) return false;
        continue;
      }
      if (key === 'components') {
        const c = row.components || '';
        if (!new RegExp('\\b' + q + '\\b').test(c)) return false;
        continue;
      }
      if (key === 'ritual' || key === 'concentration' || key === 'attunement') {
        const yes = !!row[key];
        if ((q === 'Yes') !== yes) return false;
        continue;
      }
      if (key === 'prerequisite' && q === 'None') {
        if (row.prerequisite) return false;
        continue;
      }
      const v = row[key];
      if (Array.isArray(v)) {
        if (!v.includes(q) && !v.join(', ').includes(q)) return false;
      } else if (key === 'skills') {
        if (!(row.skills || '').includes(q)) return false;
      } else if (String(v) !== q) return false;
    }
    return true;
  }
  function cmp(a,b){
    let av = val(a, sortKey), bv = val(b, sortKey);
    const an = parseFloat(av), bn = parseFloat(bv);
    if (!isNaN(an) && !isNaN(bn) && /^[0-9./]+$/.test(av) && /^[0-9./]+$/.test(bv)) {
      const af = av.includes('/') ? eval(av) : an;
      const bf = bv.includes('/') ? eval(bv) : bn;
      return (af - bf) * sortDir;
    }
    return av.localeCompare(bv, undefined, {numeric:true}) * sortDir;
  }
  function render(){
    const rows = data.filter(matches).sort(cmp);
    tbody.innerHTML = rows.map(r => '<tr>' + cols.map(k => {
      const text = val(r,k);
      if (k === 'name') {
        const href = '../' + r.url;
        return '<td><a href="' + href + '">' + text.replace(/</g,'&lt;') + '</a>' + (r.homebrew ? ' <span class="homebrew-badge">Homebrew</span>' : '') + '</td>';
      }
      return '<td>' + text.replace(/</g,'&lt;') + '</td>';
    }).join('') + '</tr>').join('');
    count.textContent = rows.length + ' of ' + data.length;
  }
  document.querySelectorAll('[data-filter]').forEach(f => f.addEventListener('input', render));
  document.querySelectorAll('#index-table th').forEach(th => th.addEventListener('click', () => {
    const k = th.getAttribute('data-key');
    if (sortKey === k) sortDir *= -1; else { sortKey = k; sortDir = 1; }
    render();
  }));
  const reset = document.getElementById('reset-filters');
  if (reset) reset.addEventListener('click', () => {
    document.querySelectorAll('[data-filter]').forEach(f => f.value = '');
    render();
  });
  document.querySelectorAll('#index-table th').forEach(th => th.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); th.click(); }
  }));
  fetch(document.getElementById('index-table').getAttribute('data-src'))
    .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(d => { data = d; render(); })
    .catch(e => { count.textContent = 'Unable to load index: ' + e.message; });
})();
'''
    search_js = r'''
(function(){
  const input = document.getElementById('search-q');
  const list = document.getElementById('search-results');
  const count = document.getElementById('search-count');
  const params = new URLSearchParams(location.search);
  let index = [];
  fetch('assets/search-index.json').then(r => r.json()).then(d => { index = d; if (params.get('q')) { input.value = params.get('q'); run(); } });
  function run(){
    const q = input.value.trim().toLowerCase();
    if (!q) { list.innerHTML=''; count.textContent=''; return; }
    const hits = [];
    for (const item of index) {
      const title = item.title.toLowerCase();
      const text = (item.text || '').toLowerCase();
      const alias = (item.alias || '').toLowerCase();
      if (title.includes(q) || text.includes(q) || alias.includes(q)) {
        hits.push({item, score: title === q ? 0 : (title.includes(q) || alias.includes(q)) ? 1 : 2});
      }
    }
    hits.sort((a,b) => a.score - b.score || a.item.title.localeCompare(b.item.title));
    count.textContent = hits.length + ' results';
    list.innerHTML = hits.slice(0, 80).map(h => {
      const i = h.item;
      const pos = (i.text || '').toLowerCase().indexOf(q);
      const snip = pos >= 0 ? i.text.slice(Math.max(0,pos-60), pos+120) : (i.text || '').slice(0,140);
      return '<li><a href="' + i.url + '"><strong>' + i.title.replace(/</g,'&lt;') + '</strong>' + (i.homebrew ? ' <span class="homebrew-badge">Homebrew</span>' : '') + '<br><small>' + i.section + ' — ' + snip.replace(/</g,'&lt;') + '</small></a></li>';
    }).join('');
  }
  input.addEventListener('input', run);
})();
'''
    open(os.path.join(OUT, 'assets', 'style.css'), 'w').write(css)
    open(os.path.join(OUT, 'assets', 'site.js'), 'w').write(js)
    open(os.path.join(OUT, 'assets', 'index.js'), 'w').write(index_js)
    open(os.path.join(OUT, 'assets', 'search.js'), 'w').write(search_js)
    point_buy_js = r'''
(function(){
  const ABILITIES = [
    { key: 'STR', name: 'Strength' },
    { key: 'DEX', name: 'Dexterity' },
    { key: 'CON', name: 'Constitution' },
    { key: 'INT', name: 'Intelligence' },
    { key: 'WIS', name: 'Wisdom' },
    { key: 'CHA', name: 'Charisma' }
  ];
  const COST_TABLE = { 8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9 };
  const MAX_POINTS = 27;
  const MAX_TOTAL = 20;

  let scores = Object.fromEntries(ABILITIES.map(a => [a.key, 8]));
  let bgBonus = Object.fromEntries(ABILITIES.map(a => [a.key, 0]));
  let backgrounds = Array.isArray(window.SRD_BACKGROUNDS) ? window.SRD_BACKGROUNDS : [];

  const tbody = document.getElementById('pb-ability-table');
  const bgSelect = document.getElementById('pb-background');
  const modeSelect = document.getElementById('pb-bonus-mode');
  const bgInfo = document.getElementById('pb-bg-info');
  const pointsUsedEl = document.getElementById('pb-points-used');
  const pointsLeftEl = document.getElementById('pb-points-left');
  const resetBtn = document.getElementById('pb-reset');

  function modifier(score) {
    return Math.floor((score - 10) / 2);
  }

  function totalCost(map) {
    return ABILITIES.reduce((sum, a) => sum + COST_TABLE[map[a.key]], 0);
  }

  function selectedBackground() {
    const name = bgSelect.value;
    if (!name) return null;
    return backgrounds.find(b => b.name === name) || null;
  }

  function eligibleKeys() {
    const bg = selectedBackground();
    if (!bg || !Array.isArray(bg.abilities) || !bg.abilities.length) {
      return new Set(ABILITIES.map(a => a.key));
    }
    const allowed = new Set();
    for (const a of ABILITIES) {
      if (bg.abilities.includes(a.name)) allowed.add(a.key);
    }
    return allowed;
  }

  function populateBackgrounds() {
    while (bgSelect.options.length > 1) bgSelect.remove(1);
    backgrounds.forEach(bg => {
      const opt = document.createElement('option');
      opt.value = bg.name;
      opt.textContent = bg.name + ' (' + bg.abilities.join(', ') + ')';
      bgSelect.appendChild(opt);
    });
  }

  function createTable() {
    tbody.innerHTML = '';
    ABILITIES.forEach(a => {
      const tr = document.createElement('tr');
      tr.innerHTML =
        '<td class="pb-ability">' + a.key + '<small>' + a.name + '</small></td>' +
        '<td class="num" id="pb-' + a.key + '-score">8</td>' +
        '<td class="num"><span class="pb-step">' +
          '<button type="button" data-stat="' + a.key + '" data-delta="-1" aria-label="Decrease ' + a.name + '">−</button>' +
          '<button type="button" data-stat="' + a.key + '" data-delta="1" aria-label="Increase ' + a.name + '">+</button>' +
        '</span></td>' +
        '<td><select class="pb-bonus-select" data-stat="' + a.key + '" aria-label="' + a.name + ' background bonus">' +
          '<option value="0">+0</option>' +
          '<option value="1">+1</option>' +
          '<option value="2">+2</option>' +
        '</select></td>' +
        '<td class="num"><strong id="pb-' + a.key + '-total">8</strong></td>' +
        '<td class="num pb-mod" id="pb-' + a.key + '-mod">-1</td>' +
        '<td class="num" id="pb-' + a.key + '-cost">0</td>';
      tbody.appendChild(tr);
    });

    tbody.querySelectorAll('button[data-stat]').forEach(btn => {
      btn.addEventListener('click', () => changeScore(btn.dataset.stat, parseInt(btn.dataset.delta, 10)));
    });
    tbody.querySelectorAll('.pb-bonus-select').forEach(sel => {
      sel.addEventListener('change', updateBackgroundBonus);
    });
    updateBackgroundInfo();
    updateBackgroundBonus();
  }

  function changeScore(stat, delta) {
    const next = scores[stat] + delta;
    if (next < 8 || next > 15) return;
    const trial = Object.assign({}, scores, { [stat]: next });
    if (totalCost(trial) <= MAX_POINTS) {
      scores[stat] = next;
      updateUI();
    }
  }

  function updateBackgroundInfo() {
    const bg = selectedBackground();
    if (!bg) {
      bgInfo.hidden = true;
      bgInfo.innerHTML = '';
      return;
    }
    const href = '../' + bg.url;
    bgInfo.hidden = false;
    bgInfo.innerHTML =
      '<strong><a href="' + href + '">' + bg.name + '</a></strong> — ' +
      'Abilities: ' + bg.abilities.join(', ') +
      (bg.feat ? ' · Origin Feat: ' + bg.feat : '') +
      (bg.skills ? ' · Skills: ' + bg.skills : '');
  }

  function updateBackgroundBonus() {
    const mode = modeSelect.value;
    const allowed = eligibleKeys();
    const selects = tbody.querySelectorAll('.pb-bonus-select');
    const bonusCounts = { 1: 0, 2: 0 };

    selects.forEach(sel => {
      const stat = sel.dataset.stat;
      if (!allowed.has(stat)) {
        sel.value = '0';
        sel.disabled = true;
        bgBonus[stat] = 0;
      } else {
        sel.disabled = false;
        let val = parseInt(sel.value, 10) || 0;
        if (mode === '1-1-1' && val === 2) {
          val = 0;
          sel.value = '0';
        }
        bgBonus[stat] = val;
        if (val > 0) bonusCounts[val]++;
      }
    });

    selects.forEach(sel => {
      const stat = sel.dataset.stat;
      if (!allowed.has(stat)) return;
      const current = parseInt(sel.value, 10) || 0;
      for (const opt of sel.options) {
        const val = parseInt(opt.value, 10);
        opt.disabled = false;
        if (mode === '2-1') {
          if (val === 2 && bonusCounts[2] >= 1 && current !== 2) opt.disabled = true;
          if (val === 1 && bonusCounts[1] >= 1 && current !== 1) opt.disabled = true;
        } else if (mode === '1-1-1') {
          if (val === 2) opt.disabled = true;
          if (val === 1 && bonusCounts[1] >= 3 && current !== 1) opt.disabled = true;
        }
      }
    });

    updateUI();
  }

  function resetBackgroundBonus(autoFillTriple) {
    const allowed = eligibleKeys();
    const mode = modeSelect.value;
    const bg = selectedBackground();
    tbody.querySelectorAll('.pb-bonus-select').forEach(sel => {
      const stat = sel.dataset.stat;
      if (autoFillTriple && bg && mode === '1-1-1' && allowed.has(stat)) {
        sel.value = '1';
      } else {
        sel.value = '0';
      }
    });
    bgBonus = Object.fromEntries(ABILITIES.map(a => [a.key, 0]));
    updateBackgroundBonus();
  }

  function resetAll() {
    scores = Object.fromEntries(ABILITIES.map(a => [a.key, 8]));
    bgSelect.value = '';
    modeSelect.value = '2-1';
    updateBackgroundInfo();
    resetBackgroundBonus(false);
  }

  function updateUI() {
    const used = totalCost(scores);
    const left = MAX_POINTS - used;

    ABILITIES.forEach(a => {
      const base = scores[a.key];
      const bonus = bgBonus[a.key];
      const total = Math.min(MAX_TOTAL, base + bonus);
      const mod = modifier(total);
      const cost = COST_TABLE[base];

      document.getElementById('pb-' + a.key + '-score').textContent = base;
      document.getElementById('pb-' + a.key + '-total').textContent = total;
      document.getElementById('pb-' + a.key + '-mod').textContent = (mod >= 0 ? '+' : '') + mod;
      document.getElementById('pb-' + a.key + '-cost').textContent = cost;

      const decBtn = tbody.querySelector('button[data-stat="' + a.key + '"][data-delta="-1"]');
      const incBtn = tbody.querySelector('button[data-stat="' + a.key + '"][data-delta="1"]');
      if (decBtn) decBtn.disabled = base <= 8;
      if (incBtn) {
        const nextCost = base < 15 ? (COST_TABLE[base + 1] - cost) : Infinity;
        incBtn.disabled = base >= 15 || nextCost > left;
      }
    });

    pointsUsedEl.textContent = used;
    pointsLeftEl.textContent = left;
  }

  bgSelect.addEventListener('change', () => {
    updateBackgroundInfo();
    resetBackgroundBonus(true);
  });
  modeSelect.addEventListener('change', () => resetBackgroundBonus(true));
  resetBtn.addEventListener('click', resetAll);

  populateBackgrounds();
  createTable();
})();
'''
    open(os.path.join(OUT, 'assets', 'point-buy.js'), 'w').write(point_buy_js)
    open(os.path.join(OUT, 'assets', 'review.js'), 'w').write(review_js)
    open(os.path.join(OUT, '.nojekyll'), 'w').write('')

if __name__ == '__main__':
    main()
