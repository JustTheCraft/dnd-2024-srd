# Homebrew overrides

Keep homebrew edits in this folder. The extracted SRD data in `source/blocks.json` stays unchanged. `tools/build_site.py` reads these files after extracting and dividing the SRD, before generating pages, links, indexes, search, and review data.

## Change a spell

Create one JSON file per spell in `homebrew/spells/`, named after the **original** SRD spell's page slug. For example, `homebrew/spells/dancing-lights.json` changes Dancing Lights. Keep that filename even if you rename the spell.

Include only the fields you want to replace. Omitted fields keep their SRD values.

```json
{
  "name": "Dancing Light",
  "duration": "1 minute",
  "concentration": false,
  "range": "120 feet"
}
```

| Field | Value |
| --- | --- |
| `name` | New spell name. Renaming creates a new page slug and a redirect at the old slug. |
| `level` | Integer from 0 to 9; `0` means cantrip. |
| `school` | School name, such as `"Illusion"`. |
| `classes` | Complete replacement list, such as `["Bard", "Sorcerer", "Wizard"]`. |
| `casting_time` | Casting time, such as `"Action"` or `"1 minute"`. |
| `range` | Range, such as `"120 feet"`, `"Touch"`, or `"Self"`. |
| `components` | Components, such as `"V, S, M (a bit of phosphorus)"`. |
| `duration` | Duration, such as `"1 minute"` or `"Instantaneous"`. |
| `ritual` | `true` or `false`; adds or removes `or Ritual` from the casting time. |
| `concentration` | `true` or `false`; controls the `Concentration, up to` prefix on the duration. |
| `description` | Replacement description, as a string or an array of paragraphs. |
| `higher_levels` | Replacement text for `Cantrip Upgrade.` or `Using a Higher-Level Spell Slot.`. The generator adds the appropriate bold, italic label. Set to `null` or `""` to remove this text. |

Explicit `ritual` and `concentration` values take precedence. If you only change `casting_time` or `duration`, including the word `Ritual` or starting the duration with `Concentration` enables that property; otherwise the previous setting is preserved. Set the boolean to `false` to turn it off.

In descriptions and higher-level text, separate paragraphs with a blank line or use an array. Lines beginning with `- ` become bullet lists, and lines beginning with `1. ` become numbered lists. Use `**bold**` and `*italic*` for formatting. HTML is displayed as literal text. Replacing `description` preserves the higher-level text, and replacing `higher_levels` preserves the description.

If you prefer a different filename, add `"original": "Dancing Lights"` with the exact original SRD name. The aliases `casting`, `higher_level`, and `cantrip_upgrade` are also accepted, but the names in the table are preferred.

Changed spells show a small Homebrew badge and a link to a collapsible copy of the original SRD version. In other SRD text, automatic links from the old name lead to the renamed spell; the surrounding SRD wording is preserved. Class spell lists are updated to show the new name, level, school, classes, and relevant flags.

## Delete a spell

Replace the contents of that spell's override file with:

```json
{
  "deleted": true
}
```

This removes the spell from its page listings, the spell index, search, spell review, and every class spell list. Its old URL becomes a short notice that the spell was removed. To redirect the old URL instead, add a destination relative to the site root:

```json
{
  "deleted": true,
  "redirect": "classes/warlock.html#level-1-eldritch-blast"
}
```

Other SRD prose may still mention a deleted spell. Check those mentions and adjust class text when needed.

## Add class features

Create `homebrew/classes/<class>.json`, for example `homebrew/classes/warlock.json`:

```json
{
  "add_features": [
    {
      "name": "Eldritch Blast",
      "level": 1,
      "description": [
        "As a Magic action, you hurl a beam of crackling energy. Make a ranged spell attack against one creature or object within 120 feet. On a hit, the target takes 1d10 Force damage."
      ]
    }
  ],
  "replace_text": [
    {
      "heading": "Level 1: Pact Magic",
      "find": "Eldritch Blast and Prestidigitation are recommended.",
      "replace": "Prestidigitation is recommended."
    }
  ]
}
```

Both `add_features` and `replace_text` are optional. Added features are placed by level, alphabetically within the same level, on the class page and in its class features table. They receive a Homebrew badge, a separate search entry, and automatic cross-links.

Each `replace_text` entry must match exactly once within the section identified by its exact `heading`. Modified sections also receive a Homebrew badge, and their original text appears at the bottom of the class page. If a deleted spell redirects to an added feature, its old name automatically links to that feature.

Alternatively, an added feature can specify `"replaces_spell": "Eldritch Blast"` to create the redirect for that deleted spell. If both files specify a redirect, they must agree.

## Change or add glossary entries

Create one JSON file per entry in `homebrew/glossary/`. Use `homebrew/glossary/burning-hazard.json` to replace an existing entry, or set `"new": true` to create one:

```json
{
  "name": "Burning [Condition]",
  "new": true,
  "description": [
    "A burning creature or object takes 1d4 Fire damage at the start of each of its turns."
  ],
  "see_also": ["Burning [Hazard]"]
}
```

- `name`: The glossary title, including its tag, such as `Burning [Hazard]`. For an existing entry, you can omit it and use the original page slug as the filename.
- `new`: Optional boolean; set to `true` to create a new entry.
- `description`: Replacement or new text, using the same formatting as spell descriptions.
- `replace_text`: Alternative to replacing the whole description. Use a list of objects with `find` and `replace`; each `find` must match exactly once.
- `see_also`: Optional list of exact glossary titles to link to.

New entries ending in `[Condition]` are automatically added to the Condition glossary page and the Conditions section of Rules Definitions. Capitalized mentions of their names link to the condition. Specific lists of hazards continue to link to the corresponding hazard.

## Restore the original

Delete the spell's or glossary entry's override file, or remove the relevant class entry, and regenerate the site.

## Rebuild

To rebuild only the site from the existing extracted data:

```bash
.venv/bin/python tools/build_site.py
```

That writes to `site/`. To extract the PDF again, run all checks, and update the published `docs/` folder:

```bash
bash tools/regenerate.sh
```

Unknown fields, unknown spells, duplicate overrides, and conflicting page addresses stop the build with an error. Add an entry to `CHANGELOG.md` for homebrew changes, and work on the `dev` branch.
