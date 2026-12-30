#!/usr/bin/env python3
"""Check every internal link and anchor in the generated site."""
import os, re
from urllib.parse import unquote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    pages = {}
    for root, _, files in os.walk(os.path.join(ROOT, 'site')):
        for f in files:
            if f.endswith('.html'):
                p = os.path.normpath(os.path.join(root, f))
                pages[p] = open(p, encoding='utf-8').read()
    ids = {p: set(re.findall(r'\sid="([^"]+)"', h)) for p, h in pages.items()}
    bad, n = [], 0
    for p, h in pages.items():
        for href in re.findall(r'\shref="([^"]+)"', h):
            if href.startswith(('http', 'mailto')):
                continue
            a, _, frag = href.partition('#')
            target = os.path.normpath(os.path.join(os.path.dirname(p), unquote(a))) if a else p
            n += 1
            if not os.path.exists(target) or (frag and target in ids and frag not in ids[target]):
                bad.append((os.path.relpath(p, ROOT), href))
    print(f'Checked {n} internal links; {len(bad)} broken')
    for b in bad[:30]:
        print(b)
    raise SystemExit(1 if bad else 0)

if __name__ == '__main__':
    main()
