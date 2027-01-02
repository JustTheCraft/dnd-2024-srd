# Proposed Changes

This is the plan of action for the homebrew d20 system. Everything here is an idea, and nothing is locked in.

How it works:
- New ideas get added here under the section they affect.
- Once an idea is built and pushed to the `dev` branch, it's removed from this list and logged in `CHANGELOG.md`.
- Dropped ideas are deleted from this list.

## Core Resolution
_No proposals yet._

## Character Creation & Ability Scores

_No proposals yet._

## Classes & Subclasses

These are proposals only, and nothing is locked in.

### Scrap the Ranger (proposed Dec 30, 2026)
- Remove the Ranger class entirely, and nothing replaces it.
- Its features, subclasses and mechanics get cut up and repurposed elsewhere in the system. Where each piece goes is still to be decided.

### Scrap the Barbarian (proposed Dec 30, 2026)
- Remove the Barbarian class entirely, and nothing replaces it.
- Its features, such as Rage, subclasses and mechanics get cut up and redistributed elsewhere. Where each piece goes is still to be decided.

### Scrap the Bard (proposed Dec 30, 2026)
- Remove the Bard class entirely, and nothing replaces it.
- Its features (such as Bardic Inspiration), subclasses and mechanics get cut up and repurposed elsewhere in the system. Where each piece goes is still to be decided.

### Fold the Wizard into the Sorcerer; spellbook becomes a ritual book (proposed Dec 30, 2026, still being considered)
- Chop up the Wizard class and make the Sorcerer the default mage class.
- Repurpose the Wizard's spellbook as a ritual book with much more ritual freedom. The ritual spell list could be greatly expanded, or any spell could be cast as a ritual.
- Rituals take about an hour and carry a real cost, so there's a tradeoff.
- Ritual Caster moves from a General feat to a class feat for the Sorcerer (and possibly the Wizard). It lets you collect spells and scribe them into your book to ritual cast later.
- Flags to work out:
  - Do rituals cost gold, take time only, or both? How long, and how much?
  - How far does the ritual list expand: a bigger list, or any spell at all?
  - How does scribing work: how you find spells, what copying costs and how long it takes, and whether there's a limit on book size?
  - Does a ritual cost mana, or is the time and gold the whole cost?
  - Which Wizard features and subclasses go to the Sorcerer, and which get repurposed elsewhere?

### Fold the Paladin into the Cleric (proposed Dec 30, 2026)
- Remove the Paladin as its own class.
- The Cleric absorbs its features, subclasses and mechanics, such as Lay on Hands, Divine Smite, Auras and Oaths.

## Species & Backgrounds
_No proposals yet._

## Feats
_No proposals yet._

## Combat & Actions
_No proposals yet._

## Spells & Magic

### Mana point spellcasting (replaces spell slots) — proposed Dec 30, 2026
- **Mana pool:** Each caster has mana points equal to the total levels of the spell slots they would normally have. A 1st-level slot is 1 mana, a 2nd-level slot is 2 mana, and so on.
- **Casting:** Casting a spell costs mana equal to its level, so a 1st-level spell costs 1 and a 4th-level spell costs 4. Cantrips cost 0.
- **Max spell level:** A caster can only cast spells up to the highest slot level they would normally have.

Full caster mana by character level (draft):

| Level | Max spell level | Mana |
|---|---|---|
| 1 | 1 | 2 |
| 2 | 1 | 3 |
| 3 | 2 | 8 |
| 4 | 2 | 10 |
| 5 | 3 | 16 |
| 6 | 3 | 19 |
| 7 | 4 | 23 |
| 8 | 4 | 27 |
| 9 | 5 | 36 |
| 10 | 5 | 41 |
| 11 | 6 | 47 |
| 12 | 6 | 47 |
| 13 | 7 | 54 |
| 14 | 7 | 54 |
| 15 | 8 | 62 |
| 16 | 8 | 62 |
| 17 | 9 | 71 |
| 18 | 9 | 76 |
| 19 | 9 | 82 |
| 20 | 9 | 89 |

All 20 levels match the standard full-caster slot table, with 9th level as the highest spell level.

Open questions (flagged to revisit during class changes):
- Should 6th-level and higher spells be limited to once each per long rest, like the slot table does now? Without a limit, a 17th-level caster could cast seven 9th-level spells.
- How do half casters (Paladin, Ranger) and Warlocks convert?
- Does mana refresh fully on a long rest, and does any of it come back on a short rest?
- What happens to features that create or restore spell slots, such as Arcane Recovery, Font of Magic and Harness Divine Power?

### Spells known replaces prepared spells (proposed Dec 30, 2026)
- Prepared spellcasting is removed. Every caster learns a fixed list of spells known and can cast any of them by spending mana, with no daily preparation.
- When we do class changes, rewrite each class's Spellcasting feature to match this and to use mana.
- Flags to revisit during class changes: how many spells each class knows per level, when a caster can swap a known spell, and what happens to always-prepared subclass and domain spells.

## Progression & Leveling
_No proposals yet._

## Equipment, Magic Items & Economy
_No proposals yet._

## Monsters & Encounters
_No proposals yet._

## Other
_No proposals yet._
