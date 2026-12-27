---
name: cold-room-quote
description: Produce a TNDK cold room quotation in the standard house format (The New Doha Kitchen Equipment Services W.L.L.). Use this skill whenever the user asks for a cold room, cold storage, chiller, freezer or refrigeration quotation or quote; says "make a quotation", "draft a quote", "send a price" or "quote this client" for a cold room project; mentions a QUT/DCTS reference number; or gives client name, room dimensions and a price and wants the document built. Also use when revising or re-issuing an existing cold room quotation. Produces a branded multi-page Word document with the fixed 13-section structure, computing all panel areas, floor areas and heat-load volumes from the room dimensions.
---

# Cold Room Quote

Builds a TNDK cold room quotation from the saved master template, in the exact
format of `QUT/DCTS/SQ072/2026` (Marza Group). **Every cold room quotation uses
this format** — the layout, section order and wording are fixed; only the
client, sizes, equipment and price change.

**Company:** TNDK — The New Doha Kitchen Equipment Services W.L.L., a division
of Doha Cooling Trading & Solutions W.L.L. Quotations are signed by Farhan,
Sales Engineer.

## How it works

The master (`template/master.docx`) is copied and edited in place — never
rebuilt. That is what keeps the full-bleed cover page, the brand header strip,
the footer and all thirteen section photographs intact. The generator locates
each field by its **label** ("Wall Coverage", "GRAND TOTAL (Lump Sum)"), not by
a hardcoded position, so it stays correct if rows shift.

Verified: regenerating the Marza Group quote from its spec reproduces the
original document exactly — same text, same 13 images byte-for-byte, same
brand colours, same fonts and sizes.

The section 2 photograph is replaced by the house door picture
(`template/door.png`) in every quotation — the master's own is labelled
"SIZE: 90 x 190 cm" in the artwork and contradicts any job quoting a different
size. Pass `"door": {"image": "<path>"}` to show the actual door being quoted,
or `"image": false` to keep the master's.

**Every picture is set to the house size**, listed as `HOUSE_PICTURES` in
`scripts/generate.py`. Those are the sizes Farhan set by hand on
`QUT/DCTS/SQ088/2026`, and they are not the master's own proportions: the four
banners keep their full width and give up height instead, so each sits under
the section it belongs to rather than stranding itself on a sheet of its own.
Both width and height are written, so the aspect ratio is deliberately not
preserved.

Section 5 is drawn as a condensing unit standing beside an evaporator. A
monoblock is one casing doing both jobs, so that pair of pictures and the
captions beneath them contradict the table under them — use `table_images` to
swap both at once, as `QUT/DCTS/SQ102/2026` does for its ZANOTTI ceiling-mounted
units.

**Section 11 opens its own page**, as sections 7 and 10 already do — on a
short quotation the bill of quantities leaves room underneath and the warranty
table would otherwise start on the pricing page and spill its last rows onto
the next one. Pass `"warranty_new_page": false` to let it follow on.

**Each picture belongs to a section and has to stay on that section's page** —
a banner that flows onto the next sheet reads as belonging to the wrong
section. How much room is left under a table moves with the number of rooms
and the length of the text above it, so no fixed size suits every job. After
writing the document the generator renders it, checks where each picture
actually landed, and takes 10% off any that drifted — and only that one —
until every picture is back with its section and no page is left nearly empty.
That needs `soffice`, `pdfimages` and `pdftotext`; pass `--no-fit-pages` to
skip it, or `"house_pictures": false` to keep the master's own sizes, as the
reference quotation does so it still reproduces its source document.

## Workflow

### Step 1 — collect the inputs

Take whatever the user has already given and only ask about what is genuinely
missing and genuinely matters. The price and the room dimensions are the two
things never to guess.

Required:
- **Client** — name, and the contact person if known
- **Rooms** — type (chiller/freezer), quantity, operating temperature, and
  external L × W × H in metres
- **Total price** in QAR

Defaulted if not supplied:
- Reference — next in the `QUT/DCTS/SQNNN/YYYY` series
- Date — today, formatted `05 August 2026`
- Validity — `15 Days from quote date`
- Panel core — **PIR**, the house panel: section 1 reads polyisocyanurate,
  k = 0.021, B-s1 d0, and the PIR sheet replaces the master's PU artwork.
  `panel_core: "PUF"` goes back to the old core where a client's own spec
  calls for it
- Panel thickness — `100 mm` (use `150 mm` for freezers)
- Door — 1 No., hinged, 900 × 1900 mm; pass `"type": "sliding"` for a slider
- Floor — included; `floor_included: false` reworks the BOQ and the scope so
  nothing promises flooring. With **no** floored room the flooring section is
  deleted outright and the sections after it renumber — see the house rules
- Flooring build-up — 100 mm PUF panel + 18 mm marine plywood + **1.5 mm** MS
  chequered plate; override either thickness through `flooring`

Everything else in the document (panel construction, coving, control panel,
warranty, exclusions, payment terms) is boilerplate that stays as-is.

### Step 2 — write the spec

Create a JSON spec. Copy `examples/marza-group-chiller.json` and edit it — that
file is the exact input that reproduces the reference quotation.

```json
{
  "reference": "QUT/DCTS/SQ073/2026",
  "date": "12 August 2026",
  "client": { "name": "M/s. ABC Trading W.L.L.", "address": "Doha, Qatar", "attn": "Mr. Khalid" },
  "rooms": [
    { "type": "CHILLER", "qty": 1, "temperature": "0°C to +8°C",
      "length": "6.0", "width": "2.40", "height": "2.90",
      "panel_thickness": "100 mm", "floor_included": true }
  ],
  "door": { "qty": 1, "width_mm": 900, "height_mm": 1900 },
  "refrigeration": {
    "condensing_unit": "BITZER LH64/2DES-3Y", "cu_origin": "Germany",
    "evaporator": "HSE302-1DWEO", "refrigerant": "R404A",
    "capacity_kw": 5.60, "power_input_kw": 3.25, "current_a": 6.05
  },
  "total": 46800
}
```

**Write dimensions as strings.** `"2.40"` prints as `2.40`; the number `2.40`
prints as `2.4`, because JSON drops the trailing zero. The house style keeps it.

Full field reference: `references/spec-schema.md`.

### Step 3 — generate

```bash
python3 scripts/generate.py \
  --spec quote.json \
  --output ~/quotation_ABC_SQ073.docx \
  --print-summary
```

`--print-summary` prints the computed panel areas, volume and amount in words.
**Read it and sanity-check the numbers against the price before sending.**

The page fit runs automatically and prints a line for each picture it had to
shrink. It costs a PDF render per attempt, so a long quotation can take the
best part of a minute.

### Step 4 — check before delivering

```bash
python3 /mnt/skills/public/docx/scripts/office/validate.py <output>.docx
```

Then confirm by eye: client name and reference correct, room table matches what
was asked for, grand total and the words agree, no leftover text from the
reference quote.

For a PDF to send the client:

```bash
soffice --headless --convert-to pdf --outdir . <output>.docx
```

This needs `libreoffice-writer` installed, not just `libreoffice-core` —
without it every .docx fails to load with "source file could not be loaded".

## What the generator computes

Derived from the room dimensions — never type these by hand:

| Field | Formula |
|---|---|
| Wall coverage | 2(L×H) + 2(W×H), × room qty |
| Ceiling coverage | L × W, × room qty |
| Floor coverage | L × W if floor included, else "Not included in scope" |
| Total panel quantity | walls + ceiling + floor, summed over all rooms |
| Internal volume | L × W × H, × room qty |
| Amount in words | from the total, e.g. "Qatari Riyals Forty-Six Thousand Eight Hundred Only." |

These figures appear in several places (panel table, flooring table, capacity
table, scope of work, BOQ item 1). The generator keeps them consistent — which
the hand-edited source did not: its scope bullet said 85 sqm where the panel
table and BOQ both said 77.52 sqm. The generator writes the computed 77.52.

## House rules

**Never rebuild the document from scratch.** The cover page and section
photographs cannot be reproduced from code.

**Never change** the cover page, header strip, footer, brand colours
(dark blue `#1F3864`, panel blue `#D9E2F3`), the 13 sections or their order, or
the signature block (Farhan / Sales Engineer / The New Doha Kitchen Equipment
Services W.L.L & Doha Cooling Trading & Solutions W.L.L).

**No flooring means no flooring section.** When not one room in the quote has
an insulated floor, section 4 is deleted — heading, table and photograph — and
the sections after it renumber, 5 to 13 becoming 4 to 12. The Floor Coverage
row and the scope bullet go with it, and nothing written by hand should put
flooring back: no "not included" note in the BOQ, no "erected on the client's
existing floor". A section of "Not included" rows reads to the client as
something missing from the offer. A quote where only some rooms are floored
keeps the section and describes what is floored.

**Something the house tables have no line for** — a steel base frame under a
portable room, a ventilation set, a ramp — goes in as an extra row rather than
on top of a row that already means something else. Any `*_rows` key written as
`"+Label"` adds a row at the foot of that section's table. Retitle the section
through `text` when the addition changes what the section is about, and expect
the page to need help: the master's own photograph is the thing with slack, so
pair the new rows with a `resize`.

**The panel is PIR.** Every quotation goes out on polyisocyanurate unless a
client's own scope of works names polyurethane — then `panel_core: "PUF"`,
which restores the master's wording and its PU photograph. The core is
written into section 1, the flooring table, the scope and the bill of
quantities together, so the document never offers one core and illustrates
another.

**Reference numbers** run `QUT/DCTS/SQNNN/YYYY`. The last issued was
`QUT/DCTS/SQ072/2026`. Check the register before assuming the next number —
do not reuse one.

**Currency** is always QAR, written `QAR 46,800.00`, quoted as a lump sum
exclusive of VAT.

**Multiple rooms** are supported: add entries to `rooms` and the project table
grows a row each. When the rooms run on different machines, pass
`refrigeration` as a list — one entry per system, each with a `room` label.
Rows where the systems agree (brand, refrigerant) print once; rows that differ
(capacity) print one labelled line each. Coverage figures are then reported as summed totals across
all rooms rather than as a single arithmetic expression, and mixed panel
thicknesses print as `100 / 150 mm`. For a multi-room job where the client wants
a price per room, ask first — the BOQ carries one lump-sum grand total, so
splitting it means adding subtotal rows.

## Files

```
cold-room-quote/
├── SKILL.md
├── template/
│   ├── master.docx                   frozen master — do not edit
│   └── door.png                      house door photograph, section 2
├── scripts/
│   ├── generate.py                   spec JSON -> quotation .docx
│   └── number_to_words.py            QAR amount -> words
├── examples/
│   └── marza-group-chiller.json      reproduces QUT/DCTS/SQ072/2026 exactly
└── references/
    ├── spec-schema.md                every spec field
    ├── template-map.md               what lives where in the document
    └── pricing-guide.md              unit costs for estimating the total
```

## Related skills

`tndk-coldroom-quotation` is the earlier version of this, built on an older
master. This skill supersedes it — use this one for new quotations so every
cold room quote goes out in the same format.
