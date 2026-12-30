# Table verification

Every extracted table fragment was compared with an independent pdfplumber extraction. Logical tables also include continuations merged across columns and pages. Not every table was individually inspected as an image.

| Metric | Count |
|---|---:|
| initial fragments | 597 |
| tables | 571 |
| regular tables | 235 |
| ability grids | 336 |
| passed | 571 |
| needs review | 0 |
| generated html tables | 571 |
| fragment mapping complete | True |
| class tables | 12 |
| class tables passed | 12 |

## Class progression tables

| Table | PDF page | Levels | Result |
|---|---:|---:|---|
| Barbarian Features | 28 | 20 | Passed |
| Bard Features | 31 | 20 | Passed |
| Cleric Features | 36 | 20 | Passed |
| Druid Features | 41 | 20 | Passed |
| Fighter Features | 47 | 20 | Passed |
| Monk Features | 50 | 20 | Passed |
| Paladin Features | 53 | 20 | Passed |
| Ranger Features | 58 | 20 | Passed |
| Rogue Features | 62 | 20 | Passed |
| Sorcerer Features | 65 | 20 | Passed |
| Warlock Features | 71 | 20 | Passed |
| Wizard Features | 77 | 20 | Passed |

## Tables requiring review

None detected by the automated checks.

## Corrected or specially reviewed tables

- PDF page 12, Travel Pace: Corrected headers, footnotes, or table layout after visual review
- PDF page 20, Rare Languages: Corrected headers, footnotes, or table layout after visual review
- PDF page 31, Bard Features: Spanning spell-slot header rebuilt
- PDF page 36, Cleric Features: Spanning spell-slot header rebuilt
- PDF page 41, Druid Features: Spanning spell-slot header rebuilt
- PDF page 53, Paladin Features: Spanning spell-slot header rebuilt
- PDF page 58, Ranger Features: Spanning spell-slot header rebuilt
- PDF page 65, Sorcerer Features: Spanning spell-slot header rebuilt
- PDF page 77, Wizard Features: Spanning spell-slot header rebuilt
- PDF page 91, Weapons: Column difference limited to spanning category labels
- PDF page 92, Armor: Category labels span columns; checked against rendered PDF
- PDF page 120, Temperature: Corrected after reviewing the PDF
- PDF page 192, Travel Terrain: Corrected headers, footnotes, or table layout after visual review
- PDF page 202, XP Budget per Character: Corrected headers, footnotes, or table layout after visual review
- PDF page 206, Magic Item Rarities and Values: Corrected content or footnote identified by independent extraction
- PDF page 207, Magic Item Crafting Time and Cost: Corrected headers, footnotes, or table layout after visual review
- PDF page 212, Gray Bag of Tricks: Corrected content or footnote identified by independent extraction
- PDF page 212, Rust Bag of Tricks: Corrected after reviewing the PDF; Restored missing rows combined with the adjacent Bag of Tricks tables
- PDF page 212, Tan Bag of Tricks: Corrected after reviewing the PDF; Restored missing rows combined with the adjacent Bag of Tricks tables
- PDF page 217, Deck of Illusions: Corrected after reviewing the PDF
