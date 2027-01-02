# D&D 2024 SRD Reference

Static HTML reference for the System Reference Document 5.2.1.

Live site: https://justthecraft.github.io/dnd-2024-srd/

## Regenerate

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash tools/regenerate.sh
```

The published site is in `docs/`, served by GitHub Pages from the `main` branch. Serve that directory with any static web server to view it locally.

The table verification report is in [verification/tables.md](verification/tables.md). `source/blocks.json` contains the extracted document, so the site alone can be regenerated with `tools/build_site.py`.

Homebrew spell and class changes are stored separately from the SRD. See [homebrew/README.md](homebrew/README.md).

## License

This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.
