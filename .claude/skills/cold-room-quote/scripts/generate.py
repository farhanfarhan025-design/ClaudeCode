#!/usr/bin/env python3
"""Generate a TNDK cold room quotation from the saved master template.

The master (template/master.docx) is never rebuilt from scratch — it is copied
and edited in place, so the cover page, brand colours, header strip, footer and
all thirteen section illustrations survive untouched.

Usage:
    python3 generate.py --spec quote.json --output /path/to/quotation.docx
    python3 generate.py --spec quote.json --output out.docx --print-summary

See references/spec-schema.md for the full JSON shape and
references/template-map.md for what lives where inside the document.
"""

import argparse
import copy
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from number_to_words import amount_in_words  # noqa: E402

try:
    import docx
    from docx.oxml.ns import qn
except ImportError:
    sys.exit("python-docx is required:  pip install python-docx")

SKILL_DIR = Path(__file__).resolve().parent.parent
MASTER = SKILL_DIR / "template" / "master.docx"
# House photograph for section 2, used unless a quote supplies its own door
HOUSE_DOOR_PHOTO = SKILL_DIR / "template" / "door.png"
# The sliding-door sheets carry their opening in the artwork — "SIZE: 2000 mm
# (W) x 2500 mm (H)" — so each one goes in only on a job quoting that size
# The house panel is PIR. The master was drawn around PU, so a quote that
# leaves the core alone has its section 1 rows and its panel photograph
# switched to PIR; `panel_core: "PUF"` restores the master's own wording.
HOUSE_PIR_PHOTO = SKILL_DIR / "template" / "panel-pir-100mm.jpg"
PIR_ROWS = {
    "Panel Type": "Pre-insulated Polyisocyanurate (PIR) Sandwich Panel",
    "Insulation Core": "CFC-free injected polyisocyanurate foam, density 40 ± 2 kg/m³",
    "Thermal Conductivity (k)": "0.021 W/m·K (typical)",
    "Fire Rating": "B-s1 d0",
}

HOUSE_SLIDING_DOORS = {
    (900, 1900): SKILL_DIR / "template" / "door-sliding-900x1900.png",
    (1500, 2000): SKILL_DIR / "template" / "door-sliding-1500x2000.png",
    (2000, 2500): SKILL_DIR / "template" / "door-sliding.png",
    (3000, 3000): SKILL_DIR / "template" / "door-sliding-3000.png",
}

# Prose strings as they appear in the frozen master. Editing the master means
# updating these — nothing else in the script hardcodes document text.
MASTER_INTRO = (
    "Dear Sir, with reference to the above subject, we thank you for the "
    "opportunity to quote for your cold storage room project. Please find below "
    "our detailed technical and commercial offer for the supply, installation, "
    "testing and commissioning of inclusive of insulated flooring, refrigeration "
    "system and accessories."
)
AMOUNT_PREFIX = "Amount in Words:"

# Doha design ambient, used when a quote does not state one
DEFAULT_AMBIENT = "46°C"

# The house picture sizes, in inches, as Farhan set them by hand on
# QUT/DCTS/SQ088/2026 — every quotation is laid out to these. They are
# width × height in document order, and deliberately not the master's own
# proportions: the banners keep their full width and give up height instead,
# which is what makes them sit under the section they belong to.
#
# The cover image is left alone; this list starts at the installation banner
# under the project table and runs to the service banner under section 12.
HOUSE_PICTURES = [
    (7.42, 2.92),   # installation banner, under the project table
    (5.00, 4.00),   # 1. panel details
    (4.70, 4.69),   # 2. door details
    (3.33, 2.67),   # 3. angles, silicone & accessories
    (5.11, 2.80),   # 4. flooring details
    (1.11, 1.00),   # 5. condensing unit
    (1.11, 1.00),   # 5. evaporator
    (4.49, 1.79),   # 6. refrigeration schematic
    (1.86, 0.77),   # 7. digital temperature controller
    (1.67, 0.84),   # 7. typical wiring schematic
    (6.59, 2.26),   # 10. pricing banner, under the amount in words
    (7.24, 3.48),   # 12. service banner
]

# Heights for the service banner and the section 6 schematic. Both default to
# the house sizes above; set either to shrink that one picture further on a
# quotation whose pages run long.
BANNER_HEIGHT_IN = 0
SCHEMATIC_HEIGHT_IN = 0


# --------------------------------------------------------------------------
# low-level docx helpers — all of these preserve existing run formatting
# --------------------------------------------------------------------------

def para_text(p):
    return "".join(r.text for r in p.runs)


def set_para_text(p, text):
    """Replace a paragraph's text, keeping the first run's formatting."""
    runs = p.runs
    if not runs:
        p.add_run(text)
        return
    runs[0].text = text
    for r in runs[1:]:
        r._element.getparent().remove(r._element)


def replace_in_para(p, old, new):
    """Replace `old` inside a paragraph even when it spans several runs.

    The replacement inherits the formatting of the run the match starts in, so
    mixed-format lines (bold blue label + black value) keep their look.
    """
    runs = p.runs
    full = "".join(r.text for r in runs)
    if old not in full:
        return False
    start = full.index(old)
    end = start + len(old)
    pos = 0
    first = True
    for r in runs:
        r_start, r_end = pos, pos + len(r.text)
        pos = r_end
        if r_end <= start or r_start >= end:
            continue
        head = r.text[: max(0, start - r_start)]
        tail = r.text[max(0, end - r_start):]
        if first:
            r.text = head + new + tail
            first = False
        else:
            r.text = head + tail
    return True


def set_cell(cell, value):
    """Write `value` into a table cell, one paragraph per line."""
    lines = value.split("\n") if isinstance(value, str) else list(value)
    paras = cell.paragraphs
    for i, line in enumerate(lines):
        if i < len(paras):
            set_para_text(paras[i], line)
        else:
            new_p = copy.deepcopy(paras[0]._p)
            paras[0]._p.getparent().append(new_p)
            cell_para = cell.paragraphs[-1]
            set_para_text(cell_para, line)
    # blank out any surplus paragraphs the master had
    for p in cell.paragraphs[len(lines):]:
        set_para_text(p, "")


def row_cells(row):
    """Cells of a row, de-duplicated across horizontal merges."""
    out, seen = [], set()
    for c in row.cells:
        if id(c._tc) not in seen:
            seen.add(id(c._tc))
            out.append(c)
    return out


def find_table(doc, *labels):
    """Find the table whose first column contains all of `labels`."""
    for t in doc.tables:
        firsts = {row_cells(r)[0].text.strip() for r in t.rows}
        if all(lb in firsts for lb in labels):
            return t
    raise LookupError(f"no table with first-column labels {labels}")


def set_row(table, label, value):
    """Set the value cell of the row whose first cell is `label`."""
    for r in table.rows:
        cells = row_cells(r)
        if cells[0].text.strip() == label:
            set_cell(cells[-1], value)
            return True
    raise LookupError(f"row {label!r} not found")


def add_row(table, label, value):
    """Append a row the master does not carry, keeping the last row's styling.

    Some jobs sell something the house tables have no line for — a steel base
    frame under a portable room, a ventilation set, a ramp. Rather than
    overwrite a row that means something else, the spec writes `"+Label"` and
    the row is added at the foot of that section's table.
    """
    cells = row_cells(clone_row(table))
    set_cell(cells[0], label)
    set_cell(cells[-1], value)
    return cells


def clone_row(table, template_row_idx=-1):
    src = table.rows[template_row_idx]._tr
    new = copy.deepcopy(src)
    src.getparent().append(new)
    return table.rows[-1]


# --------------------------------------------------------------------------
# quantity calculations
# --------------------------------------------------------------------------

def fmt(n, dp=2):
    """3.0 -> '3', 14.4 -> '14.40' — matches how the master writes numbers."""
    n = float(n)
    if abs(n - round(n)) < 1e-9 and dp == 0:
        return str(int(round(n)))
    return f"{n:.{dp}f}"


def dim(n):
    """Dimension exactly as it should read on the page.

    Written as a string in the spec ("2.40") it is reproduced verbatim, because
    JSON numbers cannot carry a trailing zero and the master writes 2.40, not
    2.4. Plain numbers fall back to at most two decimals, at least one.
    """
    if isinstance(n, str):
        return n.strip()
    s = f"{float(n):.2f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def room_quantities(room):
    """Panel coverage, floor area and internal volume for one room."""
    L, W, H = float(room["length"]), float(room["width"]), float(room["height"])
    dL, dW, dH = dim(room["length"]), dim(room["width"]), dim(room["height"])
    qty = int(room.get("qty", 1))
    # a glazed front (a display chiller closed by a glass door) is not panel
    glazed = bool(room.get("glass_front"))
    # an existing room being cooled carries no panel at all — only its volume
    # counts, for sizing the machine
    panelled = room.get("panel_included", True)
    walls = ((2 * (L * H) + 2 * (W * H) - (L * H if glazed else 0)) * qty
             if panelled else 0.0)
    ceiling = L * W * qty if panelled else 0.0
    floor = (L * W * qty if panelled and room.get("floor_included", True) else 0.0)
    volume = L * W * H * qty
    return {
        "L": L, "W": W, "H": H, "qty": qty,
        "dL": dL, "dW": dW, "dH": dH,
        "walls": walls, "ceiling": ceiling, "floor": floor,
        "total_panel": walls + ceiling + floor,
        "volume": volume,
        "glazed": glazed, "panelled": panelled,
        "wall_expr": (f"({dL} × {dH}) + 2 × ({dW} × {dH})" if glazed
                      else f"2 × ({dL} × {dH}) + 2 × ({dW} × {dH})"),
        "area_expr": f"{dL} × {dW}",
        "vol_expr": f"{dL} × {dW} × {dH}",
        "dims": f"{dL} × {dW} × {dH} m",
    }


def totals(rooms):
    qs = [room_quantities(r) for r in rooms]
    return qs, {
        "walls": sum(q["walls"] for q in qs),
        "ceiling": sum(q["ceiling"] for q in qs),
        "floor": sum(q["floor"] for q in qs),
        "total_panel": sum(q["total_panel"] for q in qs),
        "volume": sum(q["volume"] for q in qs),
    }


def multiplied(q, per_room_expr, value):
    """'2 × (6.0 × 2.90) + ... = 48.72 sqm', with a ×N when qty > 1."""
    suffix = f" × {q['qty']} = {fmt(value)} sqm" if q["qty"] > 1 else f" = {fmt(value)} sqm"
    return per_room_expr + suffix


# --------------------------------------------------------------------------
# document population
# --------------------------------------------------------------------------

def fill_reference_block(doc, spec):
    t = find_table(doc, "REFERENCE")
    cells = row_cells(t.rows[1])
    set_cell(cells[0], spec["reference"])
    set_cell(cells[1], spec["date"])
    set_cell(cells[2], spec.get("validity", "15 Days from quote date"))


def fill_client_block(doc, spec):
    t = find_table(doc, "TO")
    client = spec["client"]
    lines = [client["name"], ""]
    lines += [ln for ln in str(client.get("address", "")).split("\n") if ln]
    if client.get("attn"):
        lines.append(f"Attn: {client['attn']}")
    if client.get("phone"):
        lines.append(f"Tel: {client['phone']}")
    set_cell(row_cells(t.rows[1])[0], lines)


def fill_project_table(doc, spec, qs):
    t = find_table(doc, "ROOM TYPE")
    # master ships with exactly one data row; add more when quoting more rooms
    while len(t.rows) - 1 < len(spec["rooms"]):
        clone_row(t)
    for i, (room, q) in enumerate(zip(spec["rooms"], qs), start=1):
        cells = row_cells(t.rows[i])
        set_cell(cells[0], room["type"].upper())
        set_cell(cells[1], str(q["qty"]))
        set_cell(cells[2], room["temperature"])
        set_cell(cells[3], q["dims"])
        set_cell(cells[4], room.get("panel_thickness", "100 mm")
                 if room.get("panel_included", True) else "Not applicable")


def panel_core(spec):
    """'PIR' (the house panel) or 'PUF' when a job calls for the old core."""
    return "PUF" if str(spec.get("panel_core", "PIR")).strip().upper() in ("PUF", "PU") else "PIR"


def fill_panel_section(doc, spec, qs, tot):
    t = find_table(doc, "Panel Type", "Wall Coverage")
    if panel_core(spec) == "PIR":
        for label, value in PIR_ROWS.items():
            try:
                set_row(t, label, value)
            except LookupError:
                pass
    set_row(t, "Panel Thickness", thickness_label(spec))
    panelled = [q for q in qs if q["panelled"]]
    if len(panelled) == 1:
        q = panelled[0]
        wall_note = " — front face glazed (glass door)" if q["glazed"] else ""
        set_row(t, "Wall Coverage",
                multiplied(q, q["wall_expr"], q["walls"]) + wall_note)
        set_row(t, "Ceiling Coverage", multiplied(q, q["area_expr"], q["ceiling"]))
        set_row(t, "Floor Coverage",
                multiplied(q, q["area_expr"], q["floor"]) if q["floor"]
                else "Not included in scope")
    else:
        set_row(t, "Wall Coverage", f"{fmt(tot['walls'])} sqm (all rooms)")
        set_row(t, "Ceiling Coverage", f"{fmt(tot['ceiling'])} sqm (all rooms)")
        set_row(t, "Floor Coverage",
                f"{fmt(tot['floor'])} sqm (all rooms)" if tot["floor"]
                else "Not included in scope")
    set_row(t, "Total Panel Quantity", f"{fmt(tot['total_panel'])} sqm")


def door_kind(spec):
    """'hinged' or 'sliding' — the master is written for hinged doors."""
    return str(spec.get("door", {}).get("type", "hinged")).strip().lower()


def replace_body_text(doc, spec):
    """Literal text replacements across the body, section headings included.

    `row_labels` reaches a table's left-hand column, but a section heading is
    an ordinary paragraph. A job that puts something else where the master
    expects flooring — a ceiling suspension schedule, say — has to retitle the
    section or the page argues with itself.

    Entries are {from, to}, replaced wherever they occur.
    """
    for item in spec.get("text") or []:
        old, new = item["from"], item["to"]
        hit = False
        for p in doc.paragraphs:
            if old in para_text(p):
                replace_in_para(p, old, new)
                hit = True
        if not hit:
            print(f"  ! text {old!r} not found — skipped", file=sys.stderr)


def rename_row_labels(doc, spec):
    """Rewrite the label in the first column of any row carrying `from`.

    The master's section 5 is written around a remote condensing unit. A job
    that sells the compressor alone has to relabel the row, not merely restate
    its value, or the document contradicts itself in the left-hand column.

    Entries are {from, to}, matched on the label exactly. This runs last, so
    `machine_rows` and the rest still key on the master's own labels.
    """
    for item in spec.get("row_labels") or []:
        old, new = item["from"], item["to"]
        for t in doc.tables:
            for r in t.rows:
                cell = row_cells(r)[0]
                if cell.text.strip() == old:
                    _set_label(cell, new)


def _set_label(cell, text):
    """Write `text` into a cell without disturbing a picture it may hold.

    The section 5 header cells carry the photograph in their first paragraph
    and the caption in the second, so the caption is the first paragraph that
    is not a picture.
    """
    for para in cell.paragraphs:
        if para._p.find(".//" + qn("a:blip")) is None:
            set_para_text(para, text)
            return


def apply_row_overrides(doc, spec):
    """Write verbatim values into named rows of the specification tables.

    Some jobs describe a build-up the composed wording cannot express — a floor
    insulated with XPS board rather than PUF panel, say — and the honest fix is
    to state it rather than bend the calculation around it. Tendered work is
    the other case: the client's own BOQ dictates the panel core, the door
    hardware and what the control box must do, and those words have to be
    answered in the client's terms to be marked compliant.
    """
    for key, lookup in (("panel_rows", "Panel Type"),
                        ("accessory_rows", "Internal Coving"),
                        ("flooring_rows", "Insulated Floor Panel"),
                        ("door_rows", "Door Type"),
                        ("control_rows", "Controller"),
                        ("machine_rows", "Condensing Unit"),
                        ("warranty_rows", "Workmanship"),
                        ("capacity_rows", "Internal Volume")):
        rows = spec.get(key)
        if not rows:
            continue
        t = find_table(doc, lookup)
        for label, value in rows.items():
            if label.startswith("+"):
                add_row(t, label[1:].strip(), value)
                continue
            try:
                set_row(t, label, value)
            except LookupError:
                print(f"  ! {key}: row {label!r} not in the template — skipped",
                      file=sys.stderr)


def replace_pictures(doc, spec):
    """Swap a master photograph for a supplied one, in place.

    Entries are {after, before, path, height_in}. Use this when the master's
    illustration contradicts what is being quoted — a chequered-plate floor
    photograph on a job whose floor is insulated with XPS board, say.
    """
    for item in spec.get("replace") or []:
        path = Path(item["path"])
        if not path.is_file():
            print(f"  ! replace: {path} not found — skipped", file=sys.stderr)
            continue
        para = _picture_between(doc, item["after"].upper(), item["before"].upper())
        if para is None:
            print(f"  ! replace: no picture between {item['after']!r} and "
                  f"{item['before']!r} — skipped", file=sys.stderr)
            continue
        blip = para.find(".//" + qn("a:blip"))
        doc.part.related_parts[blip.get(qn("r:embed"))]._blob = path.read_bytes()

        _fit_new_image(para, path, item.get("height_in"))


def resize_pictures(doc, spec):
    """Scale a master photograph named by the text around it.

    Entries are {after, before, height_in}. Adding a picture to a section only
    works if something on that page gives up room, and the master's own section
    photograph is usually the thing with slack.
    """
    for item in spec.get("resize") or []:
        para = _picture_between(doc, item["after"].upper(), item["before"].upper())
        if para is None:
            print(f"  ! resize: no picture between {item['after']!r} and "
                  f"{item['before']!r} — skipped", file=sys.stderr)
            continue
        _scale_extent(para, item["height_in"])


def remove_pictures(doc, spec):
    """Delete a master photograph named by the text around it.

    Entries are {after, before}. The master's section photographs carry their
    own captions burnt into the artwork — the door illustration is labelled
    "SIZE: 90 x 190 cm" — so on a job quoting a different size the picture
    contradicts the table beneath it and there is nothing to swap in. Better an
    empty section than a wrong drawing.
    """
    for item in spec.get("remove") or []:
        para = _picture_between(doc, item["after"].upper(), item["before"].upper())
        if para is None:
            print(f"  ! remove: no picture between {item['after']!r} and "
                  f"{item['before']!r} — skipped", file=sys.stderr)
            continue
        _drop_caption(para)
        para.getparent().remove(para)
        _collapse_blanks(doc, item["after"].upper(), item["before"].upper())
        _collapse_blanks_before(doc, item["after"].upper())


def _drop_caption(para):
    """Remove the italic line sitting under a picture, before the picture goes.

    The master captions its photographs in a paragraph of their own. Deleting
    the picture alone leaves the caption describing nothing.
    """
    nxt = para.getnext()
    if nxt is None or nxt.tag != qn("w:p"):
        return
    runs = nxt.findall(".//" + qn("w:r"))
    text = "".join(t.text or "" for t in nxt.iter(qn("w:t"))).strip()
    if not runs or not text or len(text) > 150:
        return
    if nxt.find(".//" + qn("a:blip")) is not None:
        return
    if all(r.find(qn("w:rPr")) is not None
           and r.find(qn("w:rPr")).find(qn("w:i")) is not None for r in runs):
        nxt.getparent().remove(nxt)


def _collapse_blanks_before(doc, anchor):
    """Drop the blank paragraphs sitting immediately above a section heading.

    The master pads each section with empty paragraphs, sized so the page
    breaks where its photograph wants it. Take the photograph out and that
    padding is left over — and, landing at the top of a fresh page, it pushes
    the heading down an inch for no reason.
    """
    els = list(doc.element.body.iterchildren())
    text = [" ".join(t.text or "" for t in e.iter(qn("w:t"))).upper() for e in els]
    start = next((i for i, s in enumerate(text) if anchor in s), None)
    if start is None:
        return
    i = start - 1
    while i >= 0 and els[i].tag == qn("w:p") and not text[i].strip() \
            and els[i].find(".//" + qn("a:blip")) is None:
        els[i].getparent().remove(els[i])
        i -= 1


def _collapse_blanks(doc, after, before, keep=1):
    """Drop the empty paragraphs a deleted picture leaves behind.

    The master pads its photographs with blank paragraphs. Deleting the picture
    alone leaves the hole where it stood, so the section below does not move up
    and nothing is gained by removing it.
    """
    els = list(doc.element.body.iterchildren())
    text = [" ".join(t.text or "" for t in e.iter(qn("w:t"))).upper() for e in els]
    start = next((i for i, s in enumerate(text) if after in s), None)
    if start is None:
        return
    end = next((i for i in range(start + 1, len(text)) if before in text[i]), None)
    if end is None:
        return
    blanks = [els[i] for i in range(start + 1, end)
              if els[i].tag == qn("w:p") and not text[i].strip()
              and els[i].find(".//" + qn("a:blip")) is None]
    for p in blanks[keep:]:
        p.getparent().remove(p)


def insert_pictures(doc, spec):
    """Drop extra photographs into the document after a named anchor.

    Each entry is {after, path, caption, height_in}: `after` is text inside the
    paragraph or table the picture should follow, so it keeps its place when
    the rows above it change. `space_before_in` pushes it down the page — a
    picture closing a short section otherwise sits tight under the last line
    with the rest of the sheet blank beneath it.
    """
    from docx.shared import Inches, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    added = []
    for item in spec.get("images") or []:
        path = Path(item["path"])
        if not path.is_file():
            print(f"  ! image {path} not found — skipped", file=sys.stderr)
            continue
        anchor = item["after"].upper()
        target = None
        for child in doc.element.body.iterchildren():
            text = "".join(t.text or "" for t in child.iter(qn("w:t"))).upper()
            if anchor in text:
                target = child
                break
        if target is None:
            print(f"  ! anchor {item['after']!r} not found — image skipped",
                  file=sys.stderr)
            continue

        blocks = []
        if item.get("caption"):
            cap = doc.add_paragraph()
            run = cap.add_run(item["caption"])
            run.italic = True
            run.font.size = Pt(9)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            blocks.append(cap._p)
        pic = doc.add_paragraph()
        pic.add_run().add_picture(str(path), height=Inches(item.get("height_in", 2.0)))
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if item.get("space_before_in"):
            pic.paragraph_format.space_before = Inches(item["space_before_in"])
        blocks.append(pic._p)
        added.append(pic._p)
        # inserted in reverse so they end up in caption-under-picture order
        for block in blocks:
            target.addnext(block)
    return added


def fill_door_section(doc, spec):
    t = find_table(doc, "Door Type")
    door = spec.get("door", {})
    w = door.get("width_mm", 900)
    h = door.get("height_mm", 1900)
    kind = door_kind(spec)
    set_row(t, "Clear Opening Size",
            door.get("opening_text") or f"{w} mm (W) × {h} mm (H)")
    if kind != "glass":
        set_row(t, "Door Thickness", f"{thickness_label(spec)} — matching wall panel")
    set_row(t, "Quantity", door.get("quantity_text") or str(door.get("qty", 1)))
    if kind == "glass":
        glass = door.get("glass", {})
        set_row(t, "Door Type", "Frameless Glass Cold Room Door")
        set_row(t, "Door Thickness",
                glass.get("thickness", "10 mm toughened glass"))
        set_row(t, "Frame", glass.get("frame", "Aluminium / PVC surround (optional)"))
        set_row(t, "Gasket", glass.get("gasket", "Magnetic gasket seal"))
        set_row(t, "Handle / Lock",
                glass.get("handle", "Stainless steel 304 handle, gold finish"))
        for r in t.rows:
            cells = row_cells(r)
            if cells[0].text.strip() == "Hinges":
                set_cell(cells[0], "Hinge Type")
                set_cell(cells[-1], glass.get(
                    "hinges", "Top pivot & bottom pivot, with floor spring"))
                break
    elif kind == "sliding":
        # the master describes a hinged leaf; a sliding door hangs on a track
        # and has no hinges, so those rows would otherwise be plainly wrong
        set_row(t, "Door Type", "Sliding Cold Room Door (single leaf)")
        for r in t.rows:
            cells = row_cells(r)
            if cells[0].text.strip() == "Hinges":
                set_cell(cells[0], "Track & Rollers")
                set_cell(cells[-1], "Heavy-duty overhead track with nylon rollers, "
                                    "guide and end stops")
                break
        set_row(t, "Handle / Lock",
                "Recessed sliding handle with internal safety release (anti-trap)")
    else:
        set_row(t, "Door Type", "Hinged Cold Room Door (single leaf)")


NO_FLOOR = "Not included in this offer"

# House flooring build-up, overridable per quote through spec["flooring"].
# The plate is 1.5 mm as standard; the reference quotation predates that and
# pins 3 mm in its own spec so it still reproduces its source document.
FLOORING = {"plywood": "18 mm", "plate": "1.5 mm"}


def flooring_spec(spec):
    """Plywood and chequered-plate thicknesses, as written on the page."""
    out = dict(FLOORING)
    out.update(spec.get("flooring") or {})
    return out


def replace_door_image(doc, spec):
    """Swap the section 2 photograph for a picture of the door being quoted.

    The house door photograph (`template/door.png`) goes into every quotation.
    It replaces the master's own, which is labelled "SIZE: 90 x 190 cm" in the
    artwork and so contradicts any job quoting a different size. Pass
    `"image": <path>` to show the actual door instead — a glass door, say —
    or `"image": false` to keep whatever the master ships with.

    A sliding door gets the sliding artwork for its opening. Each sheet has
    its size printed in the picture, so there is one per size quoted; at any
    other size neither house photograph tells the truth, so none goes in and
    the quote has to supply one or `remove` it.
    """
    door = spec.get("door", {})
    path = door.get("image")
    if path is False:
        return
    if not path and door_kind(spec) == "sliding":
        size = (door.get("width_mm"), door.get("height_mm"))
        path = HOUSE_SLIDING_DOORS.get(size)
        if path is None:
            print(f"  ! sliding door {size[0]} x {size[1]} mm — no house "
                  "artwork is drawn at that size, so no door photo was "
                  "placed; supply `door.image` or `remove` the picture",
                  file=sys.stderr)
            return
    path = Path(path) if path else HOUSE_DOOR_PHOTO
    if not path.is_file():
        print(f"  ! door image {path} not found — keeping the master photo",
              file=sys.stderr)
        return

    # the photo sits in the paragraph that follows the "2. DOOR DETAILS" heading
    body, seen, target = doc.element.body, False, None
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            text = "".join(t.text or "" for t in child.iter(qn("w:t")))
            if "DOOR DETAILS" in text:
                seen = True
                continue
            if seen and child.find(".//" + qn("a:blip")) is not None:
                target = child
                break
    if target is None:
        print("  ! could not locate the door photo — keeping the master image",
              file=sys.stderr)
        return

    blip = target.find(".//" + qn("a:blip"))
    rid = blip.get(qn("r:embed"))
    part = doc.part.related_parts[rid]

    part._blob = path.read_bytes()

    # resize the frame to the new picture's shape, keeping the master's height
    extent = target.find(".//" + qn("wp:extent"))
    if extent is not None:
        try:
            from PIL import Image
            with Image.open(path) as im:
                ratio = im.size[0] / im.size[1]
            cy = int(extent.get("cy"))
            cx = int(cy * ratio)
            extent.set("cx", str(cx))
            for ext in target.iter(qn("a:ext")):
                if ext.get("cx") is not None:
                    ext.set("cx", str(cx))
                    ext.set("cy", str(cy))
        except Exception:
            pass                                       # keep the master framing


def floorless(spec, tot):
    """True when no room in the quote has an insulated floor.

    A whole section headed FLOORING DETAILS whose every row reads "Not
    included" reads to the client as something missing from the offer, so on
    such a job the section comes out of the document altogether and the
    sections after it renumber. Pass `"flooring_section": true` to keep it.
    """
    return not tot["floor"] and spec.get("flooring_section") is not True


def drop_flooring_section(doc):
    """Delete the flooring section — heading, table and anything between.

    Its photograph goes out ahead of this, through the same `remove` path as
    any other deleted master picture, so the page fit keeps its indices
    aligned. What is left here is the heading, the table and the blank
    paragraphs the picture left behind.
    """
    tbl = find_table(doc, "Insulated Floor Panel")._tbl
    head = next((p._p for p in doc.paragraphs
                 if re.match(r"^\d+\.\s+FLOORING DETAILS",
                             para_text(p).strip(), re.I)), None)
    if head is None:
        print("  ! flooring section: heading not found — left as it is",
              file=sys.stderr)
        return
    el = head
    while el is not None:
        nxt = el.getnext()
        el.getparent().remove(el)
        if el is tbl:
            break
        el = nxt
    renumber_sections(doc)
    drop_row(find_table(doc, "Panel Type", "Wall Coverage"), "Floor Coverage")


def renumber_sections(doc):
    """Close the gap a dropped section leaves in the numbering.

    The thirteen headings run in order down the body, so their position is
    their number — no need to parse what each one says.
    """
    n = 0
    for p in doc.paragraphs:
        text = para_text(p).strip()
        if not SECTION_HEADING.match(text):
            continue
        n += 1
        if int(text.split(".", 1)[0]) != n:
            _renumber(p, n)


def _renumber(para, n):
    for run in para.runs:
        if re.match(r"^\s*\d+\.", run.text):
            run.text = re.sub(r"^(\s*)\d+\.", rf"\g<1>{n}.", run.text, count=1)
            return
    set_para_text(para, re.sub(r"^\d+\.", f"{n}.",
                               para_text(para).strip(), count=1))


def drop_row(table, label):
    """Remove the row carrying that first-column label, if it is there."""
    for row in table.rows:
        if row_cells(row)[0].text.strip().lower().startswith(label.lower()):
            row._tr.getparent().remove(row._tr)
            return


def fill_flooring_section(doc, spec, tot):
    t = find_table(doc, "Insulated Floor Panel")
    if not tot["floor"]:
        set_row(t, "Insulated Floor Panel",
                f"{NO_FLOOR} — room erected on the client's existing finished floor")
        set_row(t, "Plywood Layer", NO_FLOOR)
        set_row(t, "Top Finish", NO_FLOOR)
        set_row(t, "Edge Sealing",
                "Silicone seal between the wall panels and the existing floor")
        return
    area = f"{fmt(tot['floor'])} sqm"
    floored = [r for r in spec["rooms"] if r.get("floor_included", True)]
    thickness = thickness_label({"rooms": floored or spec["rooms"]})
    set_row(t, "Insulated Floor Panel",
            f"{thickness} {panel_core(spec)} panel, same specification as wall panels — {area}")
    fl = flooring_spec(spec)
    set_row(t, "Plywood Layer",
            f"{fl['plywood']} Marine-grade plywood laid over the floor panel — {area}")
    set_row(t, "Top Finish",
            f"{fl['plate']} Mild Steel Chequered (Checkered) Plate, slip-resistant "
            f"— {area}")


def ref_entries(spec):
    """Refrigeration as a list — one entry per system, however it was written.

    A single-system quote may pass one object; a job with a different machine
    per room passes a list, each entry optionally carrying a `room` label that
    prefixes its line in the tables.
    """
    ref = spec.get("refrigeration")
    if not ref:
        return []
    return list(ref) if isinstance(ref, list) else [ref]


def _tag(entry):
    return f"{entry['room']}: " if entry.get("room") else ""


def _origin(entry, key):
    return f" ({entry[key]})" if entry.get(key) else ""


def cu_text(entry):
    kind = entry.get("cu_type", "semi-hermetic").strip()
    # "BITZER LH64/2DES-3Y, semi-hermetic condensing unit" reads with a comma;
    # a bare brand does not — "Copeland condensing unit"
    head = (f"{entry['condensing_unit']}, {kind} condensing unit" if kind
            else f"{entry['condensing_unit']} condensing unit")
    return head + (f", {entry['cu_origin']}" if entry.get("cu_origin") else "")


def compressor_text(entry):
    brand = entry.get("compressor_brand") or entry["condensing_unit"].split()[0]
    # the model is quoted without repeating the brand that already precedes it
    model = re.sub(rf"^{re.escape(brand)}\s*", "", entry["condensing_unit"]).strip()
    kind = entry.get("cu_type", "semi-hermetic").strip()
    text = f"{brand}{_origin(entry, 'cu_origin')}"
    if kind:
        text += f" — {kind} compressor"
    if model:
        text += f"{',' if kind else ' —'} model {model}"
    return text


def evaporator_text(entry):
    parts = [f"{entry['evaporator']} evaporating unit"]
    if entry.get("evap_note"):
        parts.append(entry["evap_note"])
    if entry.get("evap_origin"):
        parts.append(entry["evap_origin"])
    return ", ".join(parts)


def capacity_of(entry):
    """'5.60 kW', or whatever capacity_label says when a unit is sold by HP."""
    if entry.get("capacity_label"):
        return entry["capacity_label"]
    return f"{fmt(entry['capacity_kw'])} kW"


def capacity_text(entry):
    basis = entry.get("selection_basis") or (
        entry.get("compressor_brand")
        or entry.get("condensing_unit", "").split()[0] if entry.get("condensing_unit") else "")
    at = f"{entry['sst']} SST / {entry['ambient']}" if entry.get("sst") else entry.get("ambient", "")
    note = f" (per {basis} selection at {at} ambient)" if basis and at else ""
    return f"Cooling capacity {capacity_of(entry)}{note}"


def selected_text(entry):
    bits = [f"{capacity_of(entry)} cooling capacity"]
    if entry.get("power_input_kw"):
        bits.append(f"{fmt(entry['power_input_kw'])} kW power input")
    if entry.get("current_a"):
        supply = entry.get("power_supply", "400V-3-50Hz")
        bits.append(f"{fmt(entry['current_a'])} A @ {supply}")
    head = entry.get("condensing_unit", "")
    return (f"{head} — " if head else "") + ", ".join(bits)


def joined(entries, fn, force_tag=False):
    """One labelled line per system — collapsed to one line when they agree.

    Two rooms sharing a brand should not print that brand twice; two rooms with
    different capacities should print both, each tagged with its room.
    force_tag keeps the labels even on a single line, for rows that describe
    only some of the systems — an untagged capacity beside two rooms would
    leave the reader guessing which room it belongs to.
    """
    texts = [fn(e) for e in entries]
    if len(set(texts)) == 1 and not force_tag:
        return texts[0]
    return "\n".join(_tag(e) + t for e, t in zip(entries, texts))


def fill_refrigeration_section(doc, spec):
    entries = ref_entries(spec)
    if not entries:
        return
    t = find_table(doc, "System Type")
    if spec.get("system_type"):
        set_row(t, "System Type", spec["system_type"])
    else:
        sets_ = spec.get("sets") or entries[0].get("sets") or len(entries)
        set_row(t, "System Type", f"Split-type refrigeration system "
                f"({sets_} set{'s' if sets_ > 1 else ''})")
    if all(e.get("condensing_unit_text") for e in entries):
        set_row(t, "Condensing Unit", joined(entries, lambda e: e["condensing_unit_text"]))
    elif all(e.get("condensing_unit") for e in entries):
        set_row(t, "Condensing Unit", joined(entries, cu_text))
    if all(e.get("compressor_text") for e in entries):
        set_row(t, "Compressor Brand", joined(entries, lambda e: e["compressor_text"]))
    elif all(e.get("condensing_unit") for e in entries):
        set_row(t, "Compressor Brand", joined(entries, compressor_text))
    refrigerants = []
    for e in entries:
        if e.get("refrigerant") and e["refrigerant"] not in refrigerants:
            refrigerants.append(e["refrigerant"])
    if refrigerants:
        set_row(t, "Refrigerant", " / ".join(refrigerants))
    if all(e.get("evaporator_text") for e in entries):
        set_row(t, "Evaporator (Air Cooler)",
                joined(entries, lambda e: e["evaporator_text"]))
    elif all(e.get("evaporator") for e in entries):
        set_row(t, "Evaporator (Air Cooler)", joined(entries, evaporator_text))
    set_row(t, "Operating Temperature", operating_temp(spec))
    defrosts = [e["defrost"] for e in entries if e.get("defrost")]
    if defrosts:
        set_row(t, "Defrost", defrosts[0])


def operating_temp(spec):
    """'0°C to +8°C (Chiller)', grouping rooms that share a temperature.

    Six areas held at one temperature should read as a single clause naming
    them all, not as six near-identical clauses.
    """
    order, groups = [], {}
    for room in spec["rooms"]:
        temp = room["temperature"]
        if temp not in groups:
            groups[temp] = []
            order.append(temp)
        name = room["type"].title()
        if name not in groups[temp]:
            groups[temp].append(name)
    return " / ".join(f"{t} ({', '.join(groups[t])})" for t in order)


def _title(text):
    """Title-case a room type, leaving its drawing reference alone.

    "CHILLER" should read "Chiller", but a room tagged "RD.05" off the client's
    equipment schedule must keep its capitals — `str.title` writes "Rd.05".
    """
    return " ".join(w if any(c.isdigit() or c == "." for c in w) else w.title()
                    for w in text.split())


def room_labels(spec):
    """['Freezer', 'Chiller'], or ['Chiller 01', 'Chiller 02'] when a type repeats.

    Two rooms of the same type both labelled "Chiller" leaves the reader unable
    to tell which figure belongs to which room.
    """
    types = [_title(r["type"]) for r in spec["rooms"]]
    out, seen = [], {}
    for t in types:
        if types.count(t) == 1:
            out.append(t)
        else:
            seen[t] = seen.get(t, 0) + 1
            out.append(f"{t} {seen[t]:02d}")
    return out


def thickness_label(spec):
    """'100 mm', or '100 / 150 mm' when rooms use different panels."""
    seen = []
    for room in spec["rooms"]:
        if not room.get("panel_included", True):
            continue
        t = str(room.get("panel_thickness", "100 mm")).strip()
        if t not in seen:
            seen.append(t)
    if len(seen) == 1:
        return seen[0]
    numbers = [t.replace("mm", "").strip() for t in seen]
    return " / ".join(numbers) + " mm"


def fill_capacity_section(doc, spec, tot, qs):
    t = find_table(doc, "Internal Volume")
    entries = ref_entries(spec)
    if len(qs) == 1:
        vol = f"{qs[0]['vol_expr']} = {fmt(tot['volume'])} m³"
    else:
        vol = "\n".join(
            f"{label}: {q['vol_expr']} = {fmt(q['volume'])} m³"
            for label, q in zip(room_labels(spec), qs)
        ) + f"\nTotal: {fmt(tot['volume'])} m³"
    set_row(t, "Internal Volume", vol)
    set_row(t, "Design Room Temp.", operating_temp(spec))

    rated = [e for e in entries if e.get("capacity_kw") or e.get("capacity_label")]
    if rated:
        partial = len(rated) < len(entries)      # some rooms have no new machine
        set_row(t, "Estimated Heat Load", joined(rated, capacity_text, partial))
        set_row(t, "Selected Capacity", joined(rated, selected_text, partial))
    if entries:
        ambients = []
        for e in entries:
            if e.get("ambient") and e["ambient"] not in ambients:
                ambients.append(e["ambient"])
        # Always rewrite this row once machines are quoted: leaving the master's
        # value would carry the reference quote's ambient and its brand into a
        # quotation selected on entirely different equipment.
        basis = entries[0].get("selection_basis") if len(entries) == 1 else None
        note = f"per {basis} selection, " if basis else ""
        set_row(t, "Design Ambient",
                f"+{(ambients[0] if ambients else DEFAULT_AMBIENT).lstrip('+')} "
                f"({note}Doha ambient design)")


def fill_scope(doc, spec, tot):
    """Rewrite the scope bullets whose wording depends on the quoted sizes."""
    thickness = thickness_label(spec)
    fl = flooring_spec(spec)
    door = spec.get("door", {})
    entries = ref_entries(spec)
    sets_ = spec.get("sets") or (entries[0].get("sets") if entries else None) \
        or max(len(entries), 1)
    n_words = {1: "one (1)", 2: "two (2)", 3: "three (3)", 4: "four (4)"}
    door_qty = door.get("qty", 1)
    kind = door_kind(spec)
    fl = flooring_spec(spec)
    core = panel_core(spec)
    surfaces = "walls, ceiling and floor" if tot["floor"] else "walls and ceiling"
    floor_bullet = (
        f"Supply and installation of insulated floor system: {thickness} {core} floor "
        f"panel + {fl['plywood']} marine plywood + {fl['plate']} MS chequered plate."
        if tot["floor"] else
        "Insulated flooring is not included in this offer — the room will be "
        "erected on the client's existing finished floor.")
    over = spec.get("scope", {})
    rules = [
        (r"^Supply of .* sandwich panels for walls.*$",
         f"Supply of {thickness} {core} sandwich panels for {surfaces} "
         f"(total {fmt(tot['total_panel'])} sqm)."),
        (r"^Supply and installation of .* hinged cold room door.*$",
         f"Supply and installation of {n_words.get(door_qty, str(door_qty))} No. "
         f"{'frameless glass' if kind == 'glass' else kind} cold room "
         f"door{'s' if door_qty > 1 else ''} "
         f"({door.get('width_mm', 900)} × "
         f"{door.get('height_mm', 1900)} mm)."),
        (r"^Supply and installation of insulated floor system.*$", floor_bullet),
        (r"^Supply and installation of condensing unit.*$",
         f"Supply and installation of condensing unit and matching evaporator "
         f"({sets_} set{'s' if sets_ > 1 else ''})."),
    ]
    keys = ["panels", "doors", "floor", "machines"]
    rules = [(pat, over.get(key, rep)) for (pat, rep), key in zip(rules, keys)]
    # nothing is floored and the flooring section is going — then the bullet
    # saying so goes too, rather than leaving the one mention of flooring in
    # the document sitting in the scope of work
    drop = floorless(spec, tot) and "floor" not in over
    for p in list(doc.paragraphs):
        text = para_text(p).strip()
        for key, (pattern, replacement) in zip(keys, rules):
            if re.match(pattern, text):
                if drop and key == "floor":
                    p._p.getparent().remove(p._p)
                else:
                    set_para_text(p, replacement)
                break


def fill_boq(doc, spec, qs, tot):
    t = find_table(doc, "SL#")
    items = spec.get("boq")
    if not items:
        items = default_boq(spec, qs, tot)

    # A client buying several identical rooms wants to see the rate and the
    # count behind the figure, not just the figure
    priced = any(isinstance(it, dict) and it.get("rate") for it in items)
    if priced:
        add_boq_rate_columns(t)
        header = row_cells(t.rows[0])
        set_cell(header[2], "Qty")
        set_cell(header[3], "Unit Price (QAR)")

    while len(t.rows) - 1 < len(items):
        clone_row(t)
    for i, item in enumerate(items, start=1):
        cells = row_cells(t.rows[i])
        item = item if isinstance(item, dict) else {"description": str(item)}
        set_cell(cells[0], str(i))
        set_cell(cells[1], item["description"])
        qty, rate = item.get("qty"), item.get("rate")
        amount = item.get("amount")
        if amount is None and rate:
            amount = float(rate) * float(qty or 1)
        if priced:
            set_cell(cells[2], f"{float(qty):g}" if qty else ("1" if rate else ""))
            set_cell(cells[3], f"{float(rate):,.2f}" if rate else "")
        set_cell(cells[-1], f"{float(amount):,.2f}" if amount else "")
    # drop any rows the master had beyond what this quote needs — blanking
    # them leaves banded empty rows hanging under the last item
    for r in list(t.rows[len(items) + 1:]):
        r._tr.getparent().remove(r._tr)


def add_boq_rate_columns(t):
    """Give the bill of quantities a Qty and a Unit Price column.

    The master prices a job as a lump sum — one amount per line. The two new
    columns are cloned from the Amount column so they carry its alignment and
    shading, and their width comes out of the description.
    """
    QTY_W, RATE_W = 700, 1500
    grid = t._tbl.find(qn("w:tblGrid"))
    cols = list(grid)
    desc_w = int(cols[1].get(qn("w:w"))) - QTY_W - RATE_W
    cols[1].set(qn("w:w"), str(desc_w))
    for n, w in enumerate((QTY_W, RATE_W)):
        col = copy.deepcopy(cols[-1])
        col.set(qn("w:w"), str(w))
        grid.insert(2 + n, col)
    for row in t.rows:
        cells = row_cells(row)
        _set_cell_width(cells[1], desc_w)
        last = cells[-1]._tc
        for w in (QTY_W, RATE_W):
            new = copy.deepcopy(last)
            _set_cell_width(new, w)
            last.addprevious(new)


def _set_cell_width(cell, w):
    tc = cell if hasattr(cell, "find") else cell._tc
    pr = tc.find(qn("w:tcPr"))
    if pr is None:
        return
    tcw = pr.find(qn("w:tcW"))
    if tcw is not None:
        tcw.set(qn("w:w"), str(w))


def default_boq(spec, qs, tot):
    thickness = thickness_label(spec)
    fl = flooring_spec(spec)
    door = spec.get("door", {})
    entries = ref_entries(spec)
    q = qs[0]
    if len(qs) == 1:
        size = (f"internal size {q['dL']} m (L) × {q['dW']} m (W) × "
                f"{q['dH']} m (H) ({fmt(q['volume'])} m³)")
    else:
        size = " and ".join(
            f"{label.lower()} {x['dims']} ({fmt(x['volume'])} m³)"
            for label, x in zip(room_labels(spec), qs))

    def one_system(e):
        if e.get("condensing_unit_text"):
            text = e["condensing_unit_text"]
        else:
            kind = e.get("cu_type", "semi-hermetic").strip()
            text = e["condensing_unit"]
            text += f" {kind} condensing unit" if kind else " condensing unit"
            text += _origin(e, "cu_origin")
        if e.get("evaporator_text"):
            text += f" + {e['evaporator_text']}"
        elif e.get("evaporator"):
            text += f" + {e['evaporator']} evaporating unit{_origin(e, 'evap_origin')}"
        if e.get("refrigerant"):
            text += f", {e['refrigerant']}"
        if e.get("capacity_kw") or e.get("capacity_label"):
            text += f", cooling capacity {capacity_of(e)}"
        return _tag(e) + text

    fridge = ""
    if entries and all(e.get("condensing_unit") or e.get("condensing_unit_text")
                       for e in entries):
        fridge = "; ".join(one_system(e) for e in entries)
        fridge += (", including refrigeration copper piping, armaflex insulation "
                   "and insulated drain line")
    n_words = {1: "one (1)", 2: "two (2)", 3: "three (3)", 4: "four (4)"}
    door_qty = door.get("qty", 1)
    door_plural = "s" if door_qty > 1 else ""
    kind = door_kind(spec)
    glass = door.get("glass", {})
    if kind == "glass":
        gear = (f"{glass.get('thickness', '10 mm toughened glass')} with "
                f"{glass.get('hardware', 'gold-finish SS 304 hardware')}, top and "
                f"bottom pivot hinges, floor spring, magnetic gasket seal and "
                f"stainless steel handle")
    elif kind == "sliding":
        gear = "heavy-duty track, rollers and safety handle with inside release"
    else:
        gear = "heavy-duty hinges, safety latch handle and inside release"
    core = panel_core(spec)
    panel_area = (f" (total panel area incl. floor: {fmt(tot['total_panel'])} sqm)"
                  if tot["floor"] else
                  f" (total panel area: {fmt(tot['total_panel'])} sqm)")
    items = [
        {"description":
            f"Supply, fabrication & installation of cold room — {size}, complete with "
            f"{thickness} {core} sandwich panels for walls & ceiling{panel_area}, all "
            f"aluminum coving, corner angles, silicone sealing, fasteners and "
            f"accessories."},
        {"description":
            f"Supply & installation of {n_words.get(door_qty, str(door_qty))} No. "
            f"{'frameless glass' if kind == 'glass' else kind} cold room "
            f"door{door_plural}, clear opening size {door.get('width_mm', 900)} × "
            f"{door.get('height_mm', 1900)} mm, "
            + (f"{gear}." if kind == "glass" else f"{thickness} thick, with {gear}.")},
    ]
    if tot["floor"]:
        items.append({"description":
            f"Supply & installation of insulated floor system: {thickness} {core} floor panel "
            f"+ {fl['plywood']} marine plywood + {fl['plate']} MS chequered plate "
            f"({fmt(tot['floor'])} sqm)."})
    items += [
        {"description": f"Supply & installation of refrigeration system: {fridge}."},
        {"description":
            "Supply & installation of digital control panel with all safeties, internal LED "
            "light, door frame heater and complete electrical works from control panel onward."},
        {"description":
            "Testing, commissioning, transportation, mobilization, lifting at site and "
            "handover with operation training."},
    ]
    return items


def fill_total(doc, spec):
    from docx.shared import Pt
    t = find_table(doc, "GRAND TOTAL (Lump Sum)")
    total = float(spec["total"])

    # A discount has to be shown, not folded into the price — the client is
    # being told what the work is worth and what he is being let off.
    lines = [("GRAND TOTAL (Lump Sum)", total)]
    disc = spec.get("discount")
    if disc:
        cut = float(disc["amount"]) if disc.get("amount") is not None \
            else float(disc["gross"]) - total
        gross = float(disc["gross"]) if disc.get("gross") is not None \
            else total + cut
        lines = [
            (disc.get("gross_label", "SUB-TOTAL (Lump Sum)"), gross),
            (disc.get("label", "LESS: SPECIAL DISCOUNT"), cut),
            (disc.get("net_label", "GRAND TOTAL AFTER DISCOUNT (Lump Sum)"),
             total),
        ]
        while len(t.rows) < len(lines):
            clone_row(t, 0)

    for row, (label, value) in zip(t.rows, lines):
        cells = row_cells(row)
        set_cell(cells[0], label)
        amount = f"QAR {value:,.2f}"
        set_cell(cells[-1], amount)
        # the cell is 1.39 in wide; a seven-figure total at the master's 12 pt
        # wraps mid-number ("1,190,000.0" / "0"), so step the type down
        if len(amount) > 13:
            for para in cells[-1].paragraphs:
                for run in para.runs:
                    run.font.size = Pt(10)

    words = spec.get("total_words") or amount_in_words(total)
    for p in doc.paragraphs:
        if para_text(p).strip().startswith(AMOUNT_PREFIX):
            current = para_text(p)[len(AMOUNT_PREFIX):].strip()
            replace_in_para(p, current, " " + words if not current else words)
            break


def fill_delivery(doc, spec):
    delivery = spec.get("delivery")
    if not delivery:
        return
    t = find_table(doc, "Material Delivery")
    for label, value in delivery.items():
        try:
            set_row(t, label, value)
        except LookupError:
            print(f"  ! delivery row {label!r} not in template — skipped",
                  file=sys.stderr)


def fit_banner(doc, spec):
    """Shrink the service banner so it sits under section 12 instead of
    stranding itself on a page of its own.

    The master ships the banner at 7.27 x 5.45 in, which is a shade taller than
    the space left below the delivery table — so it flows to the next page and
    the quotation gains a near-empty sheet. Scaling it to fit closes that gap.
    Set `banner_height_in` to 0 to leave the master's size alone.
    """
    target_h = spec.get("banner_height_in", BANNER_HEIGHT_IN)
    if not target_h:
        return
    body = doc.element.body
    # The master parks the banner in the delivery table's own trailing row, but
    # a revised master could just as well put it in a paragraph underneath.
    candidates, seen_delivery = [], False
    for child in body.iterchildren():
        if child.tag == qn("w:tbl"):
            # joined, because Word may split a label across several runs
            texts = "".join(t.text or "" for t in child.iter(qn("w:t")))
            if "Material Delivery" in texts:
                seen_delivery = True
                candidates.append(child)
            continue
        if seen_delivery and child.tag == qn("w:p"):
            candidates.append(child)

    for child in candidates:
        extent = child.find(".//" + qn("wp:extent"))
        if extent is None:
            continue
        cx, cy = int(extent.get("cx")), int(extent.get("cy"))
        target_cy = int(target_h * 914400)
        if cy <= target_cy:
            return
        target_cx = int(cx * target_cy / cy)
        extent.set("cx", str(target_cx))
        extent.set("cy", str(target_cy))
        for ext in child.iter(qn("a:ext")):
            # a:ext also names the extension-list element, which carries a uri
            # and rejects cx/cy — only the a:xfrm one describes a size
            if ext.get("cx") is None:
                continue
            ext.set("cx", str(target_cx))
            ext.set("cy", str(target_cy))
        return


def fit_control_panel(doc, spec):
    """Scale the two section 7 photographs to a given height, in inches.

    They share a page with the scope and exclusions, so trimming them is the
    way to pull spilled bullets back when the lists are already tight.
    """
    target_h = spec.get("control_panel_height_in")
    if target_h:
        _scale_table_pictures(find_table(doc, "Controller"), target_h)


def fit_table_photos(doc, spec):
    """Scale the photographs inside any named specification table.

    Entries are {table, height_in}, `table` being a first-column label of the
    table to find. The master's section photographs live inside the tables they
    illustrate, out of reach of `resize`, which only walks body paragraphs — and
    a quote listing several rooms pushes every table down the page.
    """
    for item in spec.get("table_photos") or []:
        try:
            t = find_table(doc, item["table"])
        except LookupError:
            print(f"  ! table_photos: no table with row {item['table']!r}"
                  " — skipped", file=sys.stderr)
            continue
        _scale_table_pictures(t, item["height_in"])


def _scale_table_pictures(table, target_h):
    """Scale every picture in `table` down to `target_h` inches, keeping ratio."""
    target_cy = int(target_h * 914400)
    for extent in table._tbl.iter(qn("wp:extent")):
        cx, cy = int(extent.get("cx")), int(extent.get("cy"))
        if cy <= target_cy:
            continue
        target_cx = int(cx * target_cy / cy)
        extent.set("cx", str(target_cx))
        extent.set("cy", str(target_cy))
        parent = extent.getparent().getparent()
        for ext in parent.iter(qn("a:ext")):
            if ext.get("cx") is not None:
                ext.set("cx", str(target_cx))
                ext.set("cy", str(target_cy))


def replace_table_images(doc, spec):
    """Swap the photographs inside a named specification table.

    Entries are {table, images}, `table` being a first-column label and
    `images` a list matching the table's pictures in document order — each one
    a {path, caption, height_in}, or null to leave that picture alone. The
    master illustrates section 5 with a separate condensing unit and
    evaporator; a monoblock is one casing doing both jobs, so the pictures and
    the captions beneath them have to change together.
    """
    for item in spec.get("table_images") or []:
        try:
            t = find_table(doc, item["table"])
        except LookupError:
            print(f"  ! table_images: no table with row {item['table']!r}"
                  " — skipped", file=sys.stderr)
            continue
        shots = [(c, p) for r in t.rows for c in row_cells(r)
                 for p in c.paragraphs
                 if p._p.find(".//" + qn("a:blip")) is not None]
        for (cell, para), entry in zip(shots, item.get("images") or []):
            if not entry:
                continue
            if entry.get("path"):
                path = Path(entry["path"])
                if not path.is_file():
                    print(f"  ! table_images: {path} not found — skipped",
                          file=sys.stderr)
                    continue
                blip = para._p.find(".//" + qn("a:blip"))
                doc.part.related_parts[blip.get(qn("r:embed"))]._blob = \
                    path.read_bytes()
                _fit_new_image(para._p, path, entry.get("height_in"))
            if entry.get("caption") is not None:
                below = [p for p in cell.paragraphs
                         if p._p.find(".//" + qn("a:blip")) is None]
                if below:
                    set_para_text(below[0], entry["caption"])


def _fit_new_image(el, path, height_in=None):
    """Size a swapped-in picture, keeping ITS aspect ratio.

    The house geometry writes both cx and cy, so a replacement whose shape
    differs from the master's comes out stretched unless the width is
    recomputed from the new file.
    """
    extent = el.find(".//" + qn("wp:extent"))
    if extent is None:
        return
    try:
        from PIL import Image
        with Image.open(path) as im:
            ratio = im.size[0] / im.size[1]
    except Exception:
        return                             # keep the master's framing
    cy = int((height_in or int(extent.get("cy")) / 914400) * 914400)
    cx = int(cy * ratio)
    extent.set("cx", str(cx))
    extent.set("cy", str(cy))
    for ext in el.iter(qn("a:ext")):
        if ext.get("cx") is not None:
            ext.set("cx", str(cx))
            ext.set("cy", str(cy))


def tighten_lists(doc, spec):
    """Set the space after each numbered bullet, in points.

    The master leaves 2 pt after every list item. Across the twenty-odd bullets
    of the scope and exclusions that is most of an inch, which is enough to
    push the last exclusions onto a page of their own once a quote carries a
    longer scope. Setting this to 0 pulls them back without touching type size
    or the section order.
    """
    pts = spec.get("list_spacing_pt")
    if pts is None:
        return
    from docx.shared import Pt
    for p in doc.paragraphs:
        if p.style.name == "List Paragraph":
            p.paragraph_format.space_after = Pt(pts)


def _scale_extent(para, target_h):
    """Scale the picture in `para` to `target_h` inches, keeping its shape."""
    extent = para.find(".//" + qn("wp:extent"))
    if extent is None:
        return False
    cx, cy = int(extent.get("cx")), int(extent.get("cy"))
    target_cy = int(target_h * 914400)
    if cy <= target_cy:
        return False
    target_cx = int(cx * target_cy / cy)
    extent.set("cx", str(target_cx))
    extent.set("cy", str(target_cy))
    for ext in para.iter(qn("a:ext")):
        if ext.get("cx") is not None:
            ext.set("cx", str(target_cx))
            ext.set("cy", str(target_cy))
    return True


def set_payment_terms(doc, spec):
    """Replace the numbered terms under section 13.

    The house terms are 75/20/5, but a staged project is paid against
    milestones and the client's own schedule governs. Each supplied line
    becomes one numbered item; the list grows or shrinks to fit.
    """
    lines = spec.get("payment_terms")
    if not lines:
        return
    body, seen, items = doc.element.body, False, []
    for child in body.iterchildren():
        if child.tag != qn("w:p"):
            continue
        text = "".join(x.text or "" for x in child.iter(qn("w:t")))
        if not seen:
            if "PAYMENT & COMMERCIAL TERMS" in text.upper():
                seen = True
            continue
        if child.find(".//" + qn("w:numPr")) is None:
            break
        items.append(child)
    if not items:
        print("  ! payment terms list not found — skipped", file=sys.stderr)
        return
    while len(items) < len(lines):
        clone = copy.deepcopy(items[-1])
        items[-1].addnext(clone)
        items.append(clone)
    for para, line in zip(items, lines):
        set_para_text(docx.text.paragraph.Paragraph(para, None), line)
        # the master highlights the payment stages and leaves the general
        # terms plain; a line opening with a percentage is a stage
        _highlight(para, bool(re.match(r"\s*\d+\s*%", line)))
    for para in items[len(lines):]:
        para.getparent().remove(para)


def _highlight(para, on):
    """Turn the yellow highlight on or off for every run in a paragraph."""
    for run in para.iter(qn("w:r")):
        rPr = run.find(qn("w:rPr"))
        if rPr is None:
            if not on:
                continue
            rPr = run.makeelement(qn("w:rPr"), {})
            run.insert(0, rPr)
        existing = rPr.find(qn("w:highlight"))
        if on:
            if existing is None:
                existing = rPr.makeelement(qn("w:highlight"), {})
                rPr.append(existing)
            existing.set(qn("w:val"), "yellow")
        elif existing is not None:
            rPr.remove(existing)


def sections_new_page(doc, spec):
    """Start the named sections on a fresh page.

    A section that has grown — shelving written into the accessories table, a
    steel frame written into the flooring one — splits across two sheets and
    leaves the second half marooned in white space. `new_page` lists the
    headings that should open their own page instead, matched on the heading
    text without its number, e.g. ["FLOORING"].
    """
    wanted = [w.upper() for w in (spec.get("new_page") or [])]
    if not wanted:
        return
    for child in doc.element.body.iterchildren():
        if child.tag != qn("w:p"):
            continue
        text = "".join(x.text or "" for x in child.iter(qn("w:t"))).strip().upper()
        if not re.match(r"^\d+\.\s", text):
            continue
        if not any(w in text for w in wanted):
            continue
        pPr = child.find(qn("w:pPr"))
        if pPr is None:
            pPr = child.makeelement(qn("w:pPr"), {})
            child.insert(0, pPr)
        if pPr.find(qn("w:pageBreakBefore")) is None:
            pPr.insert(0, pPr.makeelement(qn("w:pageBreakBefore"), {}))


def warranty_new_page(doc, spec):
    """Start section 11 on a fresh page.

    On a short quotation the bill of quantities leaves room underneath, so the
    warranty table starts on the pricing page and its last rows spill onto the
    next one — a table split across two sheets for no reason. Section 11 opens
    its own page instead, as sections 7 and 10 already do.
    """
    if spec.get("warranty_new_page") is False:
        return
    for child in doc.element.body.iterchildren():
        if child.tag != qn("w:p"):
            continue
        text = "".join(x.text or "" for x in child.iter(qn("w:t")))
        if "WARRANTY" not in text.upper() or "EXCLUSIONS" in text.upper():
            continue
        pPr = child.find(qn("w:pPr"))
        if pPr is None:
            pPr = child.makeelement(qn("w:pPr"), {})
            child.insert(0, pPr)
        if pPr.find(qn("w:pageBreakBefore")) is None:
            pPr.insert(0, pPr.makeelement(qn("w:pageBreakBefore"), {}))
        # the master pads the pricing banner with blank paragraphs; left alone
        # they fill the page the break just started and push section 11 again
        _collapse_blanks(doc, "AMOUNT IN WORDS", "WARRANTY")
        return


def apply_house_pictures(doc, spec, scales=None):
    """Set every picture to the house size, in document order.

    The master's own proportions strand pictures on pages of their own; these
    are the sizes Farhan settled on by hand. Width and height are both written,
    so a banner keeps its full width and loses height instead of shrinking
    away from the margins.
    """
    if spec.get("house_pictures") is False:
        return                      # keep the master's own sizes
    pictures = []
    for child in doc.element.body.iterchildren():
        pictures.extend(child.iter(qn("wp:extent")))
    for i, (extent, (w, h)) in enumerate(zip(pictures[1:], HOUSE_PICTURES)):
        # [0] is the cover, left alone
        f = (scales or {}).get(i, 1.0)
        cx, cy = int(w * f * 914400), int(h * f * 914400)
        extent.set("cx", str(cx))
        extent.set("cy", str(cy))
        # the drawing's own frame, two levels up from the extent
        for ext in extent.getparent().getparent().iter(qn("a:ext")):
            # a:ext also names the extension-list element, which carries a uri
            # and rejects cx/cy — only the a:xfrm one describes a size
            if ext.get("cx") is not None:
                ext.set("cx", str(cx))
                ext.set("cy", str(cy))


def _picture_between(doc, after, before):
    """The first picture paragraph following `after`, stopping at `before`.

    Both are matched on text, so this survives the rows above them changing.
    """
    seen = False
    for child in doc.element.body.iterchildren():
        text = "".join(t.text or "" for t in child.iter(qn("w:t"))).upper()
        if not seen:
            if after in text:
                seen = True
            continue
        if before in text:
            return None
        if child.tag == qn("w:p") and child.find(".//" + qn("wp:extent")) is not None:
            return child
    return None


def fit_project_banner(doc, spec):
    """Shrink the installation banner so it stays with the project table.

    The master sizes it 7.46 x 2.91 in. A quote listing several rooms pushes
    the project table down far enough that the banner no longer fits beneath
    it, and it flows onto the next page ahead of section 1.
    """
    target_h = spec.get("project_banner_height_in")
    if not target_h:
        return
    para = _picture_between(doc, "ROOM TYPE", "PANEL DETAILS")
    if para is not None:
        _scale_extent(para, target_h)


def fit_pricing_banner(doc, spec):
    """Shrink the pricing banner so it stays with the BOQ.

    The master sizes it 6.62 x 3.83 in, below the amount in words. A long bill
    of quantities leaves less room and pushes it onto the warranty page.
    """
    target_h = spec.get("pricing_banner_height_in")
    if not target_h:
        return
    para = _picture_between(doc, "AMOUNT IN WORDS", "WARRANTY")
    if para is not None:
        _scale_extent(para, target_h)


def fit_schematic(doc, spec):
    """Shrink the section 6 schematic so it lands under the capacity table.

    The master sizes it 2.34 x 1.52 in, which with its caption is a shade
    taller than the space left below section 6, so it flows onto the next page
    — where the master's page break before section 7 leaves it alone on an
    otherwise blank sheet. Scaling it down keeps it with the section it
    belongs to and lets section 7 still open its own page.
    Set schematic_height_in to 0 to keep the master's size.
    """
    target_h = spec.get("schematic_height_in", SCHEMATIC_HEIGHT_IN)
    if not target_h:
        return
    body, seen, target = doc.element.body, False, None
    for child in body.iterchildren():
        if child.tag == qn("w:tbl"):
            texts = "".join(t.text or "" for t in child.iter(qn("w:t")))
            if "Internal Volume" in texts:
                seen = True
            continue
        if child.tag != qn("w:p"):
            continue
        text = "".join(t.text or "" for t in child.iter(qn("w:t")))
        if "CONTROL PANEL" in text.upper():
            break
        if seen and child.find(".//" + qn("wp:extent")) is not None:
            target = child
            break
    if target is None:
        return
    extent = target.find(".//" + qn("wp:extent"))
    cx, cy = int(extent.get("cx")), int(extent.get("cy"))
    target_cy = int(target_h * 914400)
    if cy <= target_cy:
        return
    target_cx = int(cx * target_cy / cy)
    extent.set("cx", str(target_cx))
    extent.set("cy", str(target_cy))
    for ext in target.iter(qn("a:ext")):
        if ext.get("cx") is not None:
            ext.set("cx", str(target_cx))
            ext.set("cy", str(target_cy))


def fill_subject(doc, spec, tot=None):
    subject = spec.get("subject")
    intro = spec.get("intro")
    if not intro and tot is not None and not tot["floor"]:
        # the master's wording promises insulated flooring, which is not supplied here
        # also repairs the master's "commissioning of inclusive of" slip
        intro = MASTER_INTRO.replace("of inclusive of insulated flooring, "
                                     "refrigeration system and accessories",
                                     "of the cold storage room, inclusive of the "
                                     "refrigeration system and accessories")
    for p in doc.paragraphs:
        text = para_text(p).strip()
        if subject and text.startswith("Subject:"):
            replace_in_para(p, text[len("Subject:"):].strip(), subject)
        elif intro and text == MASTER_INTRO:
            set_para_text(p, intro)


# --------------------------------------------------------------------------

def validate(spec):
    missing = [k for k in ("reference", "date", "client", "rooms", "total")
               if k not in spec]
    if missing:
        sys.exit(f"spec is missing required field(s): {', '.join(missing)}")
    if not spec["rooms"]:
        sys.exit("spec needs at least one room")
    for i, room in enumerate(spec["rooms"], 1):
        for k in ("type", "temperature", "length", "width", "height"):
            if k not in room:
                sys.exit(f"room {i} is missing '{k}'")
    if "name" not in spec["client"]:
        sys.exit("client needs a 'name'")
    if not re.match(r"^QUT/DCTS/[A-Z]{0,2}\d+/\d{4}$", spec["reference"]):
        print(f"  ! reference {spec['reference']!r} does not match "
              f"QUT/DCTS/[SQ]NNN/YYYY — continuing anyway", file=sys.stderr)


def generate(spec, output, scales=None):
    validate(spec)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(MASTER, output)
    doc = docx.Document(output)

    qs, tot = totals(spec["rooms"])

    fill_reference_block(doc, spec)
    fill_client_block(doc, spec)
    fill_subject(doc, spec, tot)
    fill_project_table(doc, spec, qs)
    fill_panel_section(doc, spec, qs, tot)
    if panel_core(spec) == "PIR" and HOUSE_PIR_PHOTO.is_file():
        # the master's panel artwork has "PU INSULATED" burnt into it, so on
        # the house panel it would contradict the table beneath it
        swaps = spec.setdefault("replace", [])
        if not any("panel details" in (r.get("after") or "").lower() for r in swaps):
            swaps.append({"after": "PANEL DETAILS", "before": "Panel Type",
                          "path": str(HOUSE_PIR_PHOTO), "height_in": 2.4})
    fill_door_section(doc, spec)
    no_floor = floorless(spec, tot)
    if no_floor:
        # the section photograph leaves through the ordinary `remove` path, so
        # surviving_pictures() and the page fit stay in step
        removals = spec.setdefault("remove", [])
        if not any("flooring" in (r.get("after") or "").lower() for r in removals):
            removals.append({"after": "FLOORING DETAILS",
                             "before": "Insulated Floor Panel"})
    else:
        fill_flooring_section(doc, spec, tot)
    fill_refrigeration_section(doc, spec)
    fill_capacity_section(doc, spec, tot, qs)
    fill_scope(doc, spec, tot)
    fill_boq(doc, spec, qs, tot)
    fill_total(doc, spec)
    fill_delivery(doc, spec)
    set_payment_terms(doc, spec)
    warranty_new_page(doc, spec)
    sections_new_page(doc, spec)
    apply_house_pictures(doc, spec, scales)
    # after the house sizes, so a door photo supplied with the quote keeps its
    # own proportions at the house height rather than being squashed to fit
    replace_door_image(doc, spec)
    # everything below is an override on top of the house layout
    fit_banner(doc, spec)
    fit_schematic(doc, spec)
    fit_project_banner(doc, spec)
    fit_pricing_banner(doc, spec)
    fit_control_panel(doc, spec)
    fit_table_photos(doc, spec)
    apply_row_overrides(doc, spec)
    replace_table_images(doc, spec)
    replace_pictures(doc, spec)
    remove_pictures(doc, spec)
    if no_floor:
        drop_flooring_section(doc)
    resize_pictures(doc, spec)
    inserted = insert_pictures(doc, spec)
    tighten_lists(doc, spec)
    spec["_picture_map"] = picture_map(doc, spec, inserted)
    rename_row_labels(doc, spec)
    replace_body_text(doc, spec)

    doc.save(output)
    return output, tot


SCHEMATIC_CAPTION = "schematic"


# Each picture belongs to a section, and has to stay on that section's page.
# The anchor is text that only appears where the section starts, matched
# case-insensitively against each rendered page.
PICTURE_ANCHORS = [
    "room type",                        # installation banner
    "panel details",
    "door details",
    "angles, silicone",
    "flooring details",
    "refrigeration machine details",    # condensing unit
    "refrigeration machine details",    # evaporator
    "machine capacity",                 # schematic
    "control panel details",            # controller
    "control panel details",            # wiring schematic
    "amount in words",                  # pricing banner
    "delivery & work completion",       # service banner
]


# "2.  DOOR DETAILS" opens a section; "8. Lifting equipment / cranes ..." is
# the tail of a numbered list that overflowed. The capitals tell them apart.
SECTION_HEADING = re.compile(r"^\d+\.\s+[A-Z][A-Z0-9 &,/()\-.']{3,}")


def _picture_pages(pdf):
    """Page number of each picture, in document order, from `pdfimages -list`."""
    import subprocess
    out = subprocess.run(["pdfimages", "-list", str(pdf)],
                         capture_output=True, text=True).stdout.splitlines()
    return [int(line.split()[0]) for line in out[2:] if line.split()]


def _page_texts(pdf):
    """The text of each page, whitespace-collapsed, in document order."""
    import subprocess
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                         capture_output=True, text=True).stdout
    return [" ".join(page.split()) for page in out.split("\f")]


def _render(output, tmp):
    import subprocess
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf",
                    "--outdir", tmp, str(output)], capture_output=True, timeout=600)
    pdf = Path(tmp) / (Path(output).stem + ".pdf")
    return pdf if pdf.is_file() else None


def picture_map(doc, spec, inserted=()):
    """Which HOUSE_PICTURES position each picture in the finished document is.

    The page fit reads the rendered document, but its scales are keyed on the
    house layout. `remove` deletes house pictures and `images` adds ones that
    were never in the layout, so after either the two numberings diverge and a
    check made on position alone shrinks the wrong photograph. Walking the
    finished body gives the honest mapping: a house index, or None for a
    picture the house layout does not know about.
    """
    survivors = surviving_pictures(spec)[1]
    added = {id(el) for el in inserted}
    out, nxt = [], 0
    for el in doc.element.body.iter(qn("w:p")):
        if el.find(".//" + qn("a:blip")) is None:
            continue
        if id(el) in added:
            out.append(None)
            continue
        if not out:                        # the cover, which has no section
            out.append(None)
            continue
        out.append(survivors[nxt] if nxt < len(survivors) else None)
        nxt += 1
    return out


def surviving_pictures(spec):
    """The anchors, and the HOUSE_PICTURES positions, this quote still has.

    `remove` deletes a master photograph outright, so every picture after it
    shifts up one in the rendered document. Both the anchor list and the
    `scales` keys — which are positions in HOUSE_PICTURES — have to skip the
    gap, or the page fit shrinks the wrong photograph.
    """
    anchors = list(PICTURE_ANCHORS)
    keep = list(range(len(PICTURE_ANCHORS)))
    for item in spec.get("remove") or []:
        after = (item.get("after") or "").lower()
        for i, anchor in enumerate(anchors):
            if anchor in after or after in anchor:
                del anchors[i]
                del keep[i]
                break
    return anchors, keep


def drifted_pictures(pdf, pmap):
    """Pictures that did not land on the page of the section they illustrate.

    Returns [(house picture index, its page, the section's page)]. The four
    banners are the ones that drift: they sit under a table whose length moves
    with the number of rooms and the amount of text above it.
    """
    pages, texts = _picture_pages(pdf), _page_texts(pdf)
    out = []
    for i, house in enumerate(pmap):
        if house is None or i >= len(pages):
            continue
        anchor = PICTURE_ANCHORS[house]
        want = next((n for n, text in enumerate(texts, 1)
                     if anchor in text.lower()), None)
        got = pages[i]
        if want and got != want:
            out.append((house, got, want))
    return out


def sparse_page(pdf, pmap):
    """The first page carrying almost nothing, and the pictures before it.

    A page holding only a caption, or the last bullet of a list, means the page
    before it overflowed by a line or two. Taking that page's pictures down a
    notch is what pulls the overflow back — all of them, because two sitting
    side by side in one table row are only as short as the taller of the pair.
    """
    pages, texts = _picture_pages(pdf), _page_texts(pdf)
    for n, text in enumerate(texts, 1):
        if n == 1 or not text:                      # page 1 is the cover
            continue
        if len(text) >= 500:          # a full page of this document runs 700+
            continue
        if SECTION_HEADING.match(text):
            continue                  # a short section, not somebody's overflow
        before = [pmap[i] for i, page in enumerate(pages)
                  if page == n - 1 and i < len(pmap) and pmap[i] is not None]
        if before:
            return n, before
    return None


def fit_pages(spec, output, scales=None):
    """Shrink any picture that slipped off its section's page, and only that one.

    Each photograph is assigned to a section and has to stay with it — a banner
    that flows onto the next page reads as belonging to the wrong section. How
    much room is left under a table depends on the number of rooms and the
    length of the text above it, so no fixed size suits every quotation: render,
    see which picture drifted, take 10% off that one and look again.
    """
    import shutil as _shutil, subprocess, tempfile
    if spec.get("house_pictures") is False:
        return scales or {}         # nothing to scale — the master's own sizes
    for tool in ("soffice", "pdfimages", "pdftotext"):
        if not _shutil.which(tool):
            print(f"  ! {tool} not found — skipping the page fit", file=sys.stderr)
            return scales or {}
    scales = dict(scales or {})
    for _ in range(40):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = _render(output, tmp)
            if pdf is None:
                print("  ! PDF conversion failed — skipping the page fit",
                      file=sys.stderr)
                return scales
            pmap = spec.get("_picture_map") or (
                [None] + list(range(len(PICTURE_ANCHORS))))
            bad = drifted_pictures(pdf, pmap)
            thin = None if bad else sparse_page(pdf, pmap)
        if not bad and not thin:
            return scales
        if bad:
            i, got, want = bad[0]
            why = f"landed on page {got}, belongs on {want}"
            shrink = [i]
        else:
            page, shrink = thin
            why = f"leave page {page} nearly empty"
        if not shrink:
            return scales
        for j in shrink:
            scales[j] = round(scales.get(j, 1.0) * 0.9, 3)
        worst = min(scales[j] for j in shrink)
        names = ", ".join(str(j + 1) for j in shrink)
        if worst < 0.25:
            print(f"  ! picture(s) {names} {why} and will not shrink further — "
                  "check the layout by hand", file=sys.stderr)
            return scales
        print(f"  picture(s) {names} {why} — retrying at "
              f"{int(worst * 100)}% of the house size")
        generate(spec, output, scales)
    return scales


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True, help="JSON spec file (see references/spec-schema.md)")
    ap.add_argument("--output", required=True, help="path for the generated .docx")
    ap.add_argument("--print-summary", action="store_true",
                    help="print computed quantities for cross-checking")
    ap.add_argument("--no-fit-pages", action="store_true",
                    help="skip the page fit — leave every picture at the house "
                         "size even if one lands on the wrong page")
    args = ap.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    output, tot = generate(spec, args.output)
    if not args.no_fit_pages:
        fit_pages(spec, output)

    print(f"Written: {output}")
    if args.print_summary:
        print(f"  Reference   : {spec['reference']}")
        print(f"  Client      : {spec['client']['name']}")
        print(f"  Wall panel  : {fmt(tot['walls'])} sqm")
        print(f"  Ceiling     : {fmt(tot['ceiling'])} sqm")
        print(f"  Floor       : {fmt(tot['floor'])} sqm")
        print(f"  Total panel : {fmt(tot['total_panel'])} sqm")
        print(f"  Volume      : {fmt(tot['volume'])} m³")
        print(f"  Grand total : QAR {float(spec['total']):,.2f}")
        print(f"  In words    : {spec.get('total_words') or amount_in_words(spec['total'])}")


if __name__ == "__main__":
    main()
