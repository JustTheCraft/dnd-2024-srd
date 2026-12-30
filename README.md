# D&D 2024 SRD Reference

Static HTML reference for the System Reference Document 5.2.1.

Live site: https://justthecraft.github.io/dnd-2024-srd/

## Regenerate

```bash
python3 -m venv .venv
.venv/bin/pip install pymupdf pdfplumber
.venv/bin/python tools/dump_blocks.py
.venv/bin/python tools/build_site.py
.venv/bin/python tools/check_tables.py
cp -a site/. docs/
```

The published site is in `docs/` so GitHub Pages can serve it from the `main` branch.

This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.
