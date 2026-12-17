"""Layout primitives for the results slides, in the deck's own visual system."""
from __future__ import annotations

import copy
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.util import Inches, Pt

sys.path.insert(0, str(Path("src").resolve()))
from learnloop.analysis import faithfulness as fa
from learnloop.analysis.metrics import session_metrics
from learnloop.analysis.study import STUDY_SESSIONS, by_group
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore

DECK = "Dissertation ppt.pptx"
EX = Path("data/export_study")

INK = RGBColor(0x00, 0x00, 0x00)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEAL = RGBColor(0x01, 0x8C, 0x6F)
TEAL_DK = RGBColor(0x0A, 0x71, 0x4E)
G_LIGHT = RGBColor(0xBF, 0xEC, 0xAC)
G_MID = RGBColor(0x7E, 0xD9, 0x57)
G_PALE = RGBColor(0xD9, 0xF4, 0xCD)
GREY = RGBColor(0x59, 0x59, 0x59)
RULE = RGBColor(0xD5, 0xD5, 0xD5)
PLATE = RGBColor(0xF4, 0xF7, 0xF5)

F_TITLE = "DM Sans Bold"
F_BOLD = "Public Sans Bold"
F_BODY = "Public Sans"

LEFT = 0.74
RIGHT = 18.87
TOP = 1.95


def tb(slide, x, y, w, h, lines, *, size=24.34, bold=False, colour=INK,
       font=None, align=PP_ALIGN.LEFT, space_after=6, line_spacing=None):
    """A plain text box in the deck's body style. ``lines`` is str or list."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    if isinstance(lines, str):
        lines = [lines]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        chunks = ln if isinstance(ln, list) else [(ln, bold)]
        for text, b in chunks:
            r = p.add_run()
            r.text = text
            r.font.size = Pt(size)
            r.font.bold = b
            r.font.name = font or (F_BOLD if b else F_BODY)
            r.font.color.rgb = colour
    return box


def title(slide, text, w=12.0):
    return tb(slide, LEFT, 0.19, w, 1.12, text, size=59.8, bold=True,
              font=F_TITLE)


def pill(slide, x, y, text, w=None, size=22.0):
    """The deck's teal capsule with a chevron and white bold text."""
    est = 0.95 + len(text) * size * 0.0088
    w = w or est
    cap = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                 Inches(x), Inches(y), Inches(w), Inches(0.66))
    cap.adjustments[0] = 0.5
    cap.fill.solid()
    cap.fill.fore_color.rgb = TEAL
    cap.line.fill.background()
    cap.shadow.inherit = False
    cap.text_frame.text = ""
    chev = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE,
                                  Inches(x + 0.34), Inches(y + 0.21),
                                  Inches(0.24), Inches(0.26))
    chev.rotation = 90
    chev.fill.solid()
    chev.fill.fore_color.rgb = WHITE
    chev.line.fill.background()
    chev.shadow.inherit = False
    t = tb(slide, x + 0.78, y + 0.13, w - 0.95, 0.42, text, size=size,
           bold=True, colour=WHITE)
    t.text_frame.word_wrap = False
    return cap


def plate(slide, x, y, w, h, fill=PLATE, line=None):
    r = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                               Inches(x), Inches(y), Inches(w), Inches(h))
    r.adjustments[0] = 0.04
    r.fill.solid()
    r.fill.fore_color.rgb = fill
    if line is None:
        r.line.fill.background()
    else:
        r.line.color.rgb = line
        r.line.width = Pt(1)
    r.shadow.inherit = False
    return r


def rect(slide, x, y, w, h, fill, line=INK, lw=0.75):
    r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                               Inches(w), Inches(max(h, 0.012)))
    r.fill.solid()
    r.fill.fore_color.rgb = fill
    if line is None:
        r.line.fill.background()
    else:
        r.line.color.rgb = line
        r.line.width = Pt(lw)
    r.shadow.inherit = False
    return r


def hline(slide, x, y, w, colour=INK, pt=1.25):
    return rect(slide, x, y, w, 0.014, colour, line=None)


def centred(slide, cx, y, text, size=15, bold=False, colour=INK, w=3.0):
    return tb(slide, cx - w / 2, y, w, 0.36, text, size=size, bold=bold,
              colour=colour, align=PP_ALIGN.CENTER, space_after=0)


def shot(slide, x, y, w, h, heading, source, note):
    """A dashed drop-zone naming exactly which screenshot belongs here."""
    box = plate(slide, x, y, w, h, fill=RGBColor(0xFA, 0xFB, 0xFA), line=TEAL)
    box.line.width = Pt(1.5)
    box.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    tb(slide, x + 0.30, y + 0.20, w - 0.6, 0.32,
       "SCREENSHOT  -  paste over this box", size=14, bold=True, colour=TEAL,
       space_after=0)
    tb(slide, x + 0.30, y + 0.58, w - 0.6, 0.70, heading, size=19, bold=True,
       line_spacing=0.95, space_after=0)
    tb(slide, x + 0.30, y + h - 0.92, w - 0.6, 0.34, source, size=14,
       bold=True, colour=TEAL_DK, space_after=0)
    tb(slide, x + 0.30, y + h - 0.58, w - 0.6, 0.42, note, size=14, colour=GREY,
       line_spacing=0.92, space_after=0)
    return box


def _lines(text: str, w: float, size: float, bold: bool) -> int:
    """How many rendered lines ``text`` will take in a ``w``-inch box."""
    per_inch = (7.3 if bold else 7.7) * (20.0 / size)
    return max(1, math.ceil(len(text) / (w * per_inch)))


def bullets(slide, x, y, w, items, size=21.0, gap=0.14):
    """Lead-in bold phrase + body, one block per item, stacked."""
    lh = size / 61.0
    cy = y
    for lead, body in items:
        h_lead = lh * _lines(lead, w, size, True)
        tb(slide, x, cy, w, h_lead, lead, size=size, bold=True, colour=TEAL_DK,
           line_spacing=0.95, space_after=0)
        cy += h_lead + 0.02
        h_body = lh * _lines(body, w, size, False)
        tb(slide, x, cy, w, h_body, body, size=size, colour=INK,
           line_spacing=0.95, space_after=0)
        cy += h_body + gap
    return cy


def bar_chart(slide, x, y, w, h, cats, series, *, ymax, yticks, ylab,
              val_fmt=lambda v: f"{v:g}", sub=None, tag=None, legend=None):
    """Grouped column chart from native shapes, in the deck's greens."""
    ax_l, ax_b = x + 0.86, y + h - (0.95 if sub else 0.66)
    pw, ph = w - 1.0, ax_b - y - 0.30
    for frac, lab in yticks:
        ty = ax_b - ph * frac
        hline(slide, ax_l, ty, pw, RULE)
        tb(slide, ax_l - 0.82, ty - 0.16, 0.70, 0.3, lab, size=14,
           colour=GREY, align=PP_ALIGN.RIGHT, space_after=0)
    hline(slide, ax_l, ax_b, pw, INK, 1.5)
    rect(slide, ax_l - 0.012, y + 0.30, 0.012, ph, INK, line=None)

    slot = pw / len(cats)
    ns = len(series)
    bw = min(slot * 0.72 / ns, 0.95)
    bars = []
    for i, cat in enumerate(cats):
        cx = ax_l + slot * (i + 0.5)
        for j, (_n, col, vals) in enumerate(series):
            v = vals[i]
            bh = ph * (v / ymax)
            bx = cx - (ns * bw) / 2 + j * bw
            bars.append(rect(slide, bx, ax_b - bh, bw, bh, col))
            centred(slide, bx + bw / 2, ax_b - bh - 0.36, val_fmt(v),
                    size=15, bold=True, w=bw + 0.7)
        centred(slide, cx, ax_b + 0.08, cat, size=17, bold=True, w=slot)
        if sub:
            centred(slide, cx, ax_b + 0.42, sub[i], size=14, colour=GREY,
                    w=slot)
        if tag and tag[i]:
            centred(slide, cx, ax_b + 0.74, tag[i], size=14, bold=True,
                    colour=TEAL_DK, w=slot)
    lab_cx, lab_cy = ax_l - 1.12, (y + 0.30 + ax_b) / 2
    lab = tb(slide, lab_cx - 1.60, lab_cy - 0.17, 3.2, 0.34, ylab, size=14,
             colour=GREY, align=PP_ALIGN.CENTER, space_after=0)
    lab.text_frame.word_wrap = False
    lab.rotation = 270

    if legend:
        lx = ax_l
        for name, col in legend:
            rect(slide, lx, y + h + 0.06, 0.24, 0.24, col)
            tb(slide, lx + 0.34, y + h + 0.02, 4.0, 0.32, name, size=15,
               colour=INK, space_after=0)
            lx += 0.44 + len(name) * 0.108
    return bars


def load():
    store = JsonlTraceStore(get_settings().traces_dir)
    sess = {s.session_id: store.load(s.session_id) for s in STUDY_SESSIONS}
    met = {s.session_id: session_metrics(sess[s.session_id])["session"]
           for s in STUDY_SESSIONS}

    rows = list(csv.DictReader(open(EX / "faithfulness.csv", encoding="utf-8")))
    by, meta = defaultdict(dict), {}
    for r in rows:
        k = (r["session_id"], r["event_id"])
        by[k][r["rater"]] = r["label"]
        meta[k] = r
    resolved = {k: (v.get("A") if v.get("A") == v.get("B") else "UNRESOLVED")
                for k, v in by.items()}
    score = {k: v for k, v in resolved.items() if v in fa.LABELS}

    role = defaultdict(lambda: {"grounded": [0, 0], "ungrounded": [0, 0]})
    for k, lab in score.items():
        m = meta[k]
        key = "grounded" if m["grounded"] == "True" else "ungrounded"
        role[m["agent"]][key][1] += 1
        if fa.unfaithful(lab):
            role[m["agent"]][key][0] += 1

    bins = []
    for lo, hi, name in fa.CALIBRATION_BINS:
        got = [(meta[k], l) for k, l in score.items()
               if meta[k]["confidence"] not in ("", None)
               and lo <= float(meta[k]["confidence"]) < hi]
        if not got:
            continue
        bins.append({
            "name": name, "n": len(got),
            "conf": sum(float(m["confidence"]) for m, _ in got) / len(got),
            "acc": sum(1 for _, l in got if l == "SUPPORTED") / len(got)})
    tot = sum(b["n"] for b in bins)
    ece = sum(b["n"] / tot * abs(b["acc"] - b["conf"]) for b in bins)
    return sess, met, role, bins, ece, tot, len(score), resolved


def clone(prs, src):
    """A new slide holding a deep copy of ``src``'s shapes."""
    new = prs.slides.add_slide(src.slide_layout)
    for sh in list(new.shapes):
        sh._element.getparent().remove(sh._element)

    remap = {}
    for rid, rel in src.part.rels.items():
        if rel.reltype == RT.IMAGE:
            remap[rid] = new.part.rels._add_relationship(rel.reltype, rel._target)

    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    for sh in src.shapes:
        el = copy.deepcopy(sh._element)
        for node in el.iter():
            for attr in ("embed", "link"):
                old = node.get(R + attr)
                if old in remap:
                    node.set(R + attr, remap[old])
        new.shapes._spTree.append(el)
    return new


def reorder(prs, order):
    lst = prs.slides._sldIdLst
    ids = list(lst)
    for e in ids:
        lst.remove(e)
    for i in order:
        lst.append(ids[i])
