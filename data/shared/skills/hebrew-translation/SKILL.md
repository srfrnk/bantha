---
name: hebrew-translation
description: Translates progress notes, reports, and team communications to Hebrew with correct domain terminology, grammar, and RTL-safe formatting.
---

# Hebrew Translation Skill

Translates project communications (WhatsApp notes, progress updates, report summaries) from English to Hebrew, applying the terminology and quality lessons learned while preparing the spot-detection consensus progress note (Dec 2026).

## When to Use

- The user asks for a Hebrew translation or Hebrew version of a note/report/issue.
- A bilingual document is requested (e.g. Hebrew first, English original below).

## Workflow

1. **Clarify output format** before translating. For WhatsApp/messaging: plain text only (no markdown, no bold/headers; use caps for section headers and `-` bullets). Confirm whether the English original must be kept in the same file and in what order (the established pattern is: preface line `Note: this note was translated to Hebrew; the English original follows below.`, then Hebrew, then English).
2. **Translate section by section**, preserving numbers, filenames, and structure exactly.
3. **Apply the domain glossary** (below) - do not translate terms literally.
4. **Run the self-check list** (below) before presenting the draft.
5. **Always state** that the translation was machine-generated and recommend a native-speaker review before sending to the team.

## Domain Glossary (learned from review - do not regress)

| English | WRONG (literal) | CORRECT |
|---|---|---|
| well (microplate) | באר/בארים (masculine, means "pub") | באר / בארות (feminine; `33 בארות מסומנות`) |
| acquisition site | אתר רכישה (sounds like procurement) | אתר צילום / שדה צילום |
| pipeline (data processing) | הצנרת (sounds like plumbing) | תהליך העיבוד / הפייפליין |
| benchmark | מנטר (means "monitor") | מעריך / מודד ביצועים |
| precision | פרסיזיה | פרסיז'ן / דיוק |
| dense clusters | שכבות צפופות (layers) | אשכולות צפופים / צבירים צפופים |
| refactored | מתוקן (implies bug fix) | משוכתב / לאחר ריפקטורינג |
| flagged harder | לסמן בחוזקה יותר | להתריע בצורה בולטת יותר / לסמן בדגל חמור יותר |
| overlay | (keep) שכבה - correct here | שכבות |
| emit a vote | משמיע הצבעה (emits sound) | תורם הצבעה / מצביע |

**Keep in Latin script:** engine/tool names (CellProfiler, Trackastra, Cell-TRACTR, Imaris, PyBatch, KDE), metric names (F1, R2, IoU, recall, jitter, GT), run identifiers (NB005B), file formats (PDF).

**Keep exact English flag strings** quoted from English-language reports in quotes (e.g. `"Partial site gt coverage"`) so readers can search the PDF for them; add a Hebrew gloss in parentheses after.

## Grammar Rules (Hebrew)

- **Gender agreement:** microplate wells (בארות) are feminine - adjectives, verbs, and participles must be feminine (`מסומנות`, not `מסומנים`).
- **Verb/plural agreement with compound subjects:** `מצורפים דו"ח ומסמך...` (not `מצורף`).
- **Verb form after היה:** `לקואורדינטות הייתה "בעלות"` (not `היה`).
- **Adjective agreement:** `ראיה שוות-ערך` (not `שווה-ערך`).
- **Word order:** `מספיק מקורות בלתי-תלויים` (not `מקורות בלתי-תלויים מספיק`, which reads as "independent enough sources").
- **`אמנם`** sets up an explicit "but" clause; for trailing "though/although" use `למרות ש...` or `אם כי...`.
- **Typo watch:** `הסיק` (inferred), not `הסק`; never leave stray prepositions (`סיימתי אלגוריתם`, not `סיימתי באלגוריתם`).

## RTL-Safe Formatting

- Avoid bare inequality operators (`<=15`) - they can flip in RTL renderers (`15=>`). Write `עד 15 מיקרומטר` or `בסבילות של`.
- Numbers and Latin acronyms inside Hebrew sentences are fine; write them normally (renderers handle bidi).
- Do not hyphenate Hebrew words to "join" English fragments; pick the full Hebrew phrase.

## Self-Check List (run before presenting)

1. Glossary scan: `grep` the draft for the WRONG column terms.
2. Grammar scan: gender/number agreement on every noun phrase with בארות; compound-subject verbs.
3. No untranslated English residue accidentally left mid-phrase (check for stray Latin fragments inside Hebrew words).
4. Content coherence: the translation must not introduce statements the English original doesn't support (a prior draft claimed "we would never know if GT covers Site 2", contradicting the correlation logic - meaning was fixed to "cannot tell whether the GT was *intended* to cover both sites"). When translating, re-verify each sentence against the source for logical consistency.
5. Numbers, filenames, and quoted report strings identical to source.
6. State the native-speaker-review caveat to the user.

## Output Conventions

- Keep the translation and the English original in the same file when requested, separated by a blank line.
- Plain text for messaging targets; markdown acceptable for repo docs.
- Never reformat or "improve" the English original unless asked.