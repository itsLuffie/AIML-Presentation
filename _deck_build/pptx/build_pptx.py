"""Build an editable PowerPoint version of the group deck.

Layout is written in the same 1920x1080 px coordinates as the online deck
and converted to inches (1 px = 1/144 in, font px / 2 = pt).
"""
import math
import re
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt
from lxml import etree

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "fare-prediction" / "outputs" / "figures"
LOGO = HERE / "ysj_logo.png"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "deck.pptx"

NAVY, PAPER, YELLOW = "14213D", "FBFBF8", "F5B700"
INK, BODY, MUTED, RULE, TINT = "1A202C", "4A5568", "718096", "E2E2DC", "F1EFE6"
GOLD_TEXT, MARKER, HIGHLIGHT = "9A6F00", "C99500", "FFF4CC"
FONT = "Arial"

EMU_PER_PX = 914400 // 144  # 6350


def E(px):
    return Emu(int(round(px * EMU_PER_PX)))


def rgb(h):
    return RGBColor.from_string(h)


STYLES = {
    #        size px, bold, colour, line-height, space after px
    "kicker": dict(size=24, bold=True, color=GOLD_TEXT, lh=1.3, after=14, caps=True),
    "h1": dict(size=92, bold=True, color=INK, lh=1.05, after=0),
    "h2": dict(size=60, bold=True, color=INK, lh=1.1, after=0),
    "h3": dict(size=36, bold=True, color=INK, lh=1.2, after=12),
    "p": dict(size=30, bold=False, color=BODY, lh=1.45, after=0),
    "cp": dict(size=27, bold=False, color=BODY, lh=1.4, after=0),
    "li": dict(size=30, bold=False, color=BODY, lh=1.4, after=18, bullet=True),
    "note": dict(size=24, bold=False, color=MUTED, lh=1.4, after=0),
    "stat": dict(size=72, bold=True, color=INK, lh=1.05, after=12),
}


def para(style, text, **over):
    d = dict(STYLES[style])
    d.update(over)
    d["text"] = text
    return d


def runs_of(text):
    """Split '**bold**' and '_italic_' markup into runs."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|_[^_]+?_)", text):
        if not part:
            continue
        if part.startswith("**"):
            out.append((part[2:-2], "b"))
        elif part.startswith("_") and part.endswith("_") and len(part) > 2:
            out.append((part[1:-1], "i"))
        else:
            out.append((part, ""))
    return out


def plain(text):
    return "".join(t for t, _ in runs_of(text))


def est_lines(p, width_px):
    size = p["size"]
    k = 0.6 if p.get("caps") else (0.56 if p.get("bold") else 0.5)
    avail = width_px - (44 if p.get("bullet") else 0)
    per = (k * size) + (3 if p.get("caps") else 0)
    words = plain(p["text"]).split()
    lines, cur = 1, 0.0
    for w in words:
        wl = (len(w) + 1) * per
        if cur + wl > avail and cur > 0:
            lines += 1
            cur = wl
        else:
            cur += wl
    return lines


def est_height(paras, width_px):
    h = 0
    for i, p in enumerate(paras):
        h += est_lines(p, width_px) * p["size"] * p["lh"]
        h += p.get("before", 0)
        if i < len(paras) - 1:
            h += p.get("after", 0)
    return h


def add_bullet(pg, color):
    pPr = pg._p.get_or_add_pPr()
    pPr.set("marL", str(E(44)))
    pPr.set("indent", str(-E(44)))
    for tag in ("a:buClr", "a:buSzPct", "a:buFont", "a:buChar", "a:buNone"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    buClr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(buClr, qn("a:srgbClr")).set("val", color)
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", FONT)
    etree.SubElement(pPr, qn("a:buChar")).set("char", "•")


def no_bullet(pg):
    pPr = pg._p.get_or_add_pPr()
    etree.SubElement(pPr, qn("a:buNone"))


def text_box(slide, x, y, w, paras, h=None, anchor=MSO_ANCHOR.TOP, name=None, dark=False):
    if h is None:
        h = est_height(paras, w) + 6
    tb = slide.shapes.add_textbox(E(x), E(y), E(w), E(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, p in enumerate(paras):
        pg = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pg.alignment = p.get("align", PP_ALIGN.LEFT)
        pg.line_spacing = Pt(p["size"] / 2 * p["lh"])
        pg.space_after = Pt(p.get("after", 0) / 2) if i < len(paras) - 1 else Pt(0)
        pg.space_before = Pt(p.get("before", 0) / 2)
        if p.get("bullet"):
            add_bullet(pg, p.get("marker", MARKER))
        else:
            no_bullet(pg)
        text = p["text"].upper() if p.get("caps") else p["text"]
        for t, kind in runs_of(text):
            r = pg.add_run()
            r.text = t
            f = r.font
            f.name = FONT
            f.size = Pt(p["size"] / 2)
            bold = p.get("bold") or kind == "b"
            f.bold = bool(bold)
            f.italic = kind == "i" or p.get("italic", False)
            col = p["color"]
            if kind == "b" and not p.get("bold"):
                col = p.get("bcolor", "FFFFFF" if dark else INK)
            f.color.rgb = rgb(col)
            if p.get("caps"):
                rPr = r._r.get_or_add_rPr()
                rPr.set("spc", "300")
    return y + h


def rect(slide, x, y, w, h, fill, line=None, rounded=False, radius=12, name=None, line_px=2):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, E(x), E(y), E(w), E(h)
    )
    if name:
        shp.name = name
    if rounded:
        shp.adjustments[0] = min(0.5, radius / min(w, h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_px / 2)
    else:
        shp.line.fill.background()
    style = shp._element.find(qn("p:style"))
    if style is not None:  # drop the theme style (it adds a drop shadow)
        shp._element.remove(style)
    shp.text_frame.text = ""
    return shp


def card(slide, x, y, w, h, accent=False, fill="FFFFFF", line=RULE):
    if accent:
        rect(slide, x, y, w, h, YELLOW, None, rounded=True)
        rect(slide, x, y + 8, w, h - 8, fill, line, rounded=True)
    else:
        rect(slide, x, y, w, h, fill, line, rounded=True)


PADX, PADY = 36, 32


def card_height(paras, w):
    return est_height(paras, w - 2 * PADX) + 2 * PADY


def card_row(slide, y, cards, x=128, w=1664, gap=32, h=None, dark=False):
    n = len(cards)
    cw = (w - gap * (n - 1)) / n
    if h is None:
        h = max(card_height(c["paras"], cw) + (8 if c.get("accent") else 0) for c in cards)
    for i, c in enumerate(cards):
        cx = x + i * (cw + gap)
        card(slide, cx, y, cw, h, accent=c.get("accent", False),
             fill=c.get("fill", "FFFFFF"), line=c.get("line", RULE))
        top = y + PADY + (8 if c.get("accent") else 0)
        text_box(slide, cx + PADX, top, cw - 2 * PADX, c["paras"], h=h - (top - y) - PADY, dark=dark)
    return y + h


def picture(slide, name, x, y, w, h, align="center"):
    path = FIG / name if not str(name).startswith("/") else Path(name)
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    px = x + (w - pw) / 2 if align == "center" else x
    pic = slide.shapes.add_picture(str(path), E(px), E(y), E(pw), E(ph))
    return pic, y + ph


def table(slide, x, y, w, rows, colw, num_cols=(), highlight=None, size=26):
    nr, nc = len(rows), len(rows[0])
    heights = []
    for r in rows:
        lines = max(
            est_lines(dict(size=size, text=str(c), bold=False), colw[j] * w - 24) for j, c in enumerate(r)
        )
        heights.append(lines * size * 1.3 + 26)
    th = sum(heights)
    gt = slide.shapes.add_table(nr, nc, E(x), E(y), E(w), E(th))
    tbl = gt.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None:
        sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # No Style, Table Grid
    for j in range(nc):
        tbl.columns[j].width = E(colw[j] * w)
    for i, r in enumerate(rows):
        tbl.rows[i].height = E(heights[i])
        for j, val in enumerate(r):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = E(12)
            cell.margin_top = cell.margin_bottom = E(10)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill = TINT if i == 0 else (HIGHLIGHT if i == highlight else "FFFFFF")
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(fill)
            tf = cell.text_frame
            tf.word_wrap = True
            pg = tf.paragraphs[0]
            pg.alignment = PP_ALIGN.RIGHT if j in num_cols else PP_ALIGN.LEFT
            run = pg.add_run()
            run.text = str(val)
            run.font.name = FONT
            run.font.size = Pt(size / 2)
            run.font.bold = i == 0 or i == highlight
            run.font.color.rgb = rgb(INK)
            tcPr = cell._tc.get_or_add_tcPr()
            for side in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                ln = etree.SubElement(tcPr, qn(side))
                ln.set("w", str(E(2)))
                sf = etree.SubElement(ln, qn("a:solidFill"))
                etree.SubElement(sf, qn("a:srgbClr")).set("val", "D4D2C8")
            # schema order: borders must precede the fill element
            fill_el = tcPr.find(qn("a:solidFill"))
            if fill_el is not None:
                tcPr.remove(fill_el)
                tcPr.append(fill_el)
    return y + th


# ---------------------------------------------------------------- deck
prs = Presentation()
prs.slide_width = E(1920)
prs.slide_height = E(1080)
BLANK = prs.slide_layouts[6]
prs.core_properties.title = "Predicting NYC taxi fares: LDS7003M group presentation"
prs.core_properties.author = "LDS7003M group"


def new_slide(notes, dark=False):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY if dark else PAPER)
    s.notes_slide.notes_text_frame.text = notes
    return s


def header(s, kicker, title, dark=False, title_w=1664):
    text_box(s, 128, 112, 1664, [para("kicker", kicker, color=YELLOW if dark else GOLD_TEXT)])
    t = para("h2", title, color="FFFFFF" if dark else INK)
    lines = est_lines(t, title_w)
    h = lines * 60 * 1.1
    text_box(s, 128, 160, title_w, [t], h=h + 6, name="Title")
    return 160 + h + 44


BOTTOM = 984  # 1080 - 96 bottom padding

# 1 cover --------------------------------------------------------------
s = new_slide("Speaker: Pawan. Introduce the group and the question: can we predict a taxi fare from "
              "information that is available when the trip is booked? Say who will present each part (next slide).")
rect(s, 1240, 0, 680, 1080, NAVY)
rect(s, 1240, 0, 16, 1080, YELLOW)
s.shapes.add_picture(str(LOGO), E(112), E(72), E(340), E(340 * 1193 / 2257))
y = text_box(s, 128, 330, 1040, [para("kicker", "LDS7003M Artificial Intelligence & Machine Learning")])
y = text_box(s, 128, y + 8, 1040, [para("h1", "Predicting NYC taxi fares before the trip starts")], name="Title")
text_box(s, 128, y + 36, 1040, [para("p", "A regression study on 2.7 million yellow-cab trips, January 2025", size=34)])
text_box(s, 128, 880, 1040, [para("note", "Group presentation · December 2026")])
y = text_box(s, 1340, 330, 480, [para("kicker", "Group members", color=YELLOW)])
names = ["Pawan Kumar Tharu Chaudhary", "Hari Om Pandey", "Utsav Koirala", "Mohammad Anas Shayed"]
text_box(s, 1340, y + 24, 480,
         [para("p", n, size=34, color="FFFFFF", lh=1.3, after=28) for n in names])

# 2 agenda -------------------------------------------------------------
s = new_slide("Speaker: Pawan. Each member presents one part (about 3 to 4 minutes each) and everyone takes "
              "questions. Individual contribution and reflection slides are at the end of each member's own copy of the deck.")
y = header(s, "Running order", "Four parts, four speakers")
parts = [
    ("01", "Problem and data", "Business question, the TLC trip records, data quality and cleaning", names[0]),
    ("02", "Exploration and features", "What drives a fare, feature engineering, leakage control, the time-based split", names[1]),
    ("03", "Modelling", "Three regression models, cross-validation, feature selection, tuning", names[2]),
    ("04", "Results and impact", "Test-week results, error analysis, ethics, limitations, conclusion", names[3]),
]
card_row(s, y, [dict(accent=True, paras=[para("stat", n, size=56), para("h3", t), para("cp", d, after=28),
                                         para("note", f"**{who}**")]) for n, t, d, who in parts],
         h=BOTTOM - y)

# 3 problem ------------------------------------------------------------
s = new_slide("Speaker: Pawan. A supervised regression problem, as the brief requires: the target is continuous. "
              "The tariff on the right is our naive benchmark; a model is only useful if it beats it. Key point for "
              "questions: trip_distance in the data is the metered distance; at booking an app would use the routing "
              "distance, which is very close for most trips. Trip duration is NOT used as a feature because it is only "
              "known once the trip ends.")
y = header(s, "01 · The problem", "Can we quote a fair price before the taxi moves?")
text_box(s, 128, y, 1664 - 520 - 64, [
    para("li", "Ride-hailing apps show an up-front price; a metered yellow cab does not. Riders, dispatchers and the regulator all benefit from a reliable estimate."),
    para("li", "**Target:** **fare_amount**, the metered fare in US dollars (a continuous variable), before tips, tolls and surcharges."),
    para("li", "**Inputs:** only what is known at booking: pickup and drop-off zones, route distance, pickup time, rate code, passengers."),
    para("li", "**Success:** beat the published meter tariff on unseen trips, measured by RMSE, MAE and R²."),
])
cx = 1792 - 520
yy = card_row(s, y, [dict(accent=True, paras=[para("note", "Meter tariff (standard rate)"),
                                              para("stat", "$3 + $3.50/mi", size=56, before=8),
                                              para("cp", "plus $0.70 per minute when the cab is slow or stopped in traffic")])],
              x=cx, w=520)
card_row(s, yy + 32, [dict(paras=[para("note", "Flat airport fare"), para("stat", "$70", size=56, before=8),
                                  para("cp", "JFK to or from Manhattan")])], x=cx, w=520)

# 4 data ---------------------------------------------------------------
s = new_slide("Speaker: Pawan. Source: NYC TLC Trip Record Data (yellow taxi, January 2025) and the Taxi Zone Lookup "
              "table, downloaded by download_data.py in our repository. There are no names in the data: location is "
              "recorded as one of 265 zones, not exact coordinates. We loaded only the 10 columns we need, which keeps "
              "memory low and makes it clear which fields we never touch (tips, tolls, total amount).")
y = header(s, "01 · The data", "NYC TLC yellow-taxi trip records, January 2025")
y = card_row(s, y, [
    dict(accent=True, paras=[para("stat", "3,475,226"), para("cp", "raw trips in one month (Parquet, 19 columns)")]),
    dict(accent=True, paras=[para("stat", "265"), para("cp", "taxi zones, joined to borough and service zone")]),
    dict(accent=True, paras=[para("stat", "10"), para("cp", "columns used: no trip outcome other than the fare")]),
])
y += 48
text_box(s, 128, y, 800, [para("h3", "Provenance"), para("p", "Published by the NYC Taxi & Limousine Commission from meter and GPS systems supplied by the vendors. Free public data, with a data dictionary and user guide.")])
text_box(s, 128 + 800 + 64, y, 800, [para("h3", "Why this dataset"), para("p", "Large and real, with a continuous target, mixed numeric and categorical inputs, and genuine quality problems to clean: an honest test of a regression workflow.")])


def narrow_and_figure(s, y, paras, fig, fig_h, narrow_w=560, extra=None):
    yb = text_box(s, 128, y, narrow_w, paras)
    if extra:
        text_box(s, 128, yb + 20, narrow_w, [extra])
    fx = 128 + narrow_w + 64
    picture(s, fig, fx, y, 1792 - fx, min(fig_h, BOTTOM - y))


# 5 cleaning -----------------------------------------------------------
s = new_slide("Speaker: Pawan. 3,475,226 raw trips became 2,710,672 clean trips. The biggest cut is payment type: in "
              "the 2025 data dictionary payment type 0 is a Flex Fare trip, priced up front, so its fare_amount is not a "
              "metered fare. The remaining rules remove refunds (negative fares), meter errors (zero distance), timestamp "
              "errors and unknown zones (264 and 265). The last rule removes only 177 standard-rate trips whose fare per "
              "mile is impossible under the tariff. Full log: outputs/tables/t02_cleaning_log.csv.")
y = header(s, "01 · Data quality", "Cleaning kept 78% of trips, with a reason for every cut")
narrow_and_figure(s, y, [
    para("li", "**Payment type:** Flex Fare, no-charge, disputed and voided trips do not carry a metered fare (18.4% of rows)."),
    para("li", "**Rate code:** kept the four metered tariffs; negotiated and unknown codes removed."),
    para("li", "**Plausibility:** fare $3 to $500, distance up to 100 miles, duration 1 to 180 minutes, known zones, and a fare per mile the meter could produce."),
], "fig01_cleaning_steps.png", 620,
    extra=para("note", "Rules were fixed from the data dictionary before modelling, not tuned to the results."))

# 6 target -------------------------------------------------------------
s = new_slide("Speaker: Hari Om. This plot motivated two design choices. First, a model must handle a non-linear "
              "pattern (the $70 band), which favours tree-based models. Second, the rate code and airport flags are "
              "needed as features. We kept fares above the IQR fence ($33): they are real airport and long trips, not "
              "errors, so removing them would make the model fail exactly where fares are highest.")
y = header(s, "02 · Exploration", "Distance sets the floor; time in traffic adds the rest")
narrow_and_figure(s, y, [
    para("li", "Fares are right-skewed: median $12.10, mean $17.13, a long tail of airport and out-of-city trips."),
    para("li", "Almost every trip sits on or above the distance-only tariff line. The gap above the line is the per-minute charge in slow traffic."),
    para("li", "The horizontal band at **$70** is the JFK flat fare: distance is irrelevant there, so a straight line cannot fit it."),
], "fig03_fare_vs_distance.png", 680)

# 7 time ---------------------------------------------------------------
s = new_slide("Speaker: Hari Om. Median fare per mile goes from about $5.46 at 4 a.m. to about $7.76 at 11 a.m. "
              "(table t04). The meter charges by time when the cab is slow, so busy hours cost more per mile. The "
              "rate-code panel shows why one linear formula cannot serve every trip.")
y = header(s, "02 · Exploration", "The same mile costs 42% more at noon than at 4 a.m.")
cards = [
    dict(paras=[para("cp", "**Hour of day** changes fare per mile through congestion: we encoded it as sine and cosine so 23:00 and 00:00 are neighbours, plus rush-hour and night flags.")]),
    dict(paras=[para("cp", "**Rate code** separates whole price regimes. JFK is flat, Newark and Nassau/Westchester are far higher, so it enters the model as a category.")]),
]
ch = max(card_height(c["paras"], 816) for c in cards)
fig_h = BOTTOM - y - 36 - ch
_, yb = picture(s, "fig04_hour_and_ratecode.png", 128, y, 1664, fig_h)
card_row(s, BOTTOM - ch, cards, h=ch)

# 8 features -----------------------------------------------------------
s = new_slide("Speaker: Hari Om. There are 22 raw features, which become 40 model inputs after one-hot encoding. Zone "
              "IDs have more than 250 levels, so one-hot encoding would be wide and sparse; target encoding replaces "
              "each zone with its average fare, cross-fitted inside the pipeline so a trip never sees its own fare. "
              "Category levels were fixed from training days only, with rare levels grouped as Other. Passenger count 0 "
              "is treated as missing and imputed.")
y = header(s, "02 · Feature engineering", "22 inputs, all known before the trip starts")
tw = (1664 - 56) * 1.6 / 2.6
table(s, 128, y, tw, [
    ["Group", "Features", "Encoding"],
    ["Distance", "trip_distance", "scaled"],
    ["Time", "hour (sin, cos), day of week, weekend, rush hour, night", "numeric flags"],
    ["Place", "pickup and drop-off zone", "target encoding"],
    ["Place", "borough, service zone, airport, same zone, cross-borough", "one-hot and flags"],
    ["Tariff", "rate code", "one-hot"],
    ["Other", "passengers, vendor", "imputed, one-hot"],
], [0.22, 0.50, 0.28])
cx = 128 + tw + 56
yy = card_row(s, y, [dict(accent=True, paras=[para("h3", "Left out on purpose"), para("cp", "Trip duration, tip, tolls, surcharges and total amount are only known after the trip, or are computed from the fare itself. Using them would be **target leakage**.")])],
              x=cx, w=1792 - cx)
text_box(s, cx, yy + 28, 1792 - cx, [para("note", "All encoders sit inside a scikit-learn Pipeline, so they are fitted on training folds only.")])

# 9 split --------------------------------------------------------------
s = new_slide("Speaker: Hari Om. A random split would put trips from the same hour, with the same traffic, in both "
              "training and test sets, which flatters the model. A chronological split mimics real use: train on the "
              "past, predict the future. Mean fare is $17.23 in training and $16.81 in the test week, so the test week "
              "is similar but not identical. Samples are used because cross-validating a Random Forest on 2 million rows "
              "is too slow for our laptops; the samples are random and large.")
y = header(s, "02 · Evaluation design", "Train on the past, test on a week the model never saw")
narrow_and_figure(s, y, [
    para("li", "**Training period** 1 to 24 January: 2,071,617 trips."),
    para("li", "**Test period** 25 to 31 January: 639,055 trips, opened once, at the end."),
    para("li", "Model comparison, feature selection and tuning use 5-fold cross-validation on a 100,000-trip sample of the training period."),
    para("li", "The chosen model is refitted on a 250,000-trip sample, then on the full training period."),
], "fig06_chronological_split.png", 560)

# 10 models ------------------------------------------------------------
s = new_slide("Speaker: Utsav. We chose one linear model and two ensembles of trees, so we compare an interpretable "
              "model with flexible ones. The tariff formula is the important baseline: if a model cannot beat the "
              "published rule, it adds no value. All models share the same preprocessing pipeline and the same "
              "cross-validation folds, so the comparison is fair.")
y = header(s, "03 · Modelling", "Two baselines and three regression models")
y = card_row(s, y, [
    dict(accent=True, paras=[para("h3", "Ridge regression"), para("cp", "A straight-line model with an L2 penalty that shrinks coefficients. Fast and easy to explain, but it cannot bend to fit the airport flat fares.")]),
    dict(accent=True, paras=[para("h3", "Random Forest"), para("cp", "Hundreds of decision trees, each grown on a bootstrap sample with random feature subsets. Their average is stable and captures interactions.")]),
    dict(accent=True, paras=[para("h3", "Gradient Boosting"), para("cp", "Shallow trees added one at a time, each correcting the errors left by the previous ones (scikit-learn's histogram version).")]),
])
card_row(s, y + 40, [
    dict(paras=[para("cp", "**Baseline 1, mean fare:** predicts $17 for every trip. Any model must beat it.")]),
    dict(paras=[para("cp", "**Baseline 2, tariff formula:** $3 + $3.50 per mile, $70 for JFK. The rule a passenger could apply by hand.")]),
])

# 11 cv ----------------------------------------------------------------
s = new_slide("Speaker: Utsav. RMSE is in dollars and punishes large misses; MAE is the typical miss; R² is the share "
              "of fare variation explained. The fold-to-fold spread is small (standard deviation under 8 cents), so the "
              "ranking is reliable, though Random Forest and Gradient Boosting are close. Both tree models beat the "
              "tariff formula by about half.")
y = header(s, "03 · Model comparison", "Tree ensembles halve the tariff formula's error")
tw = 800
yb = table(s, 128, y, tw, [
    ["5-fold CV, 100k trips", "RMSE", "MAE", "R²"],
    ["Mean fare", "$15.11", "$9.89", "0.000"],
    ["Tariff formula", "$4.64", "$3.43", "0.906"],
    ["Ridge", "$3.16", "$2.01", "0.956"],
    ["Random Forest", "$2.34", "$1.52", "0.976"],
    ["Gradient Boosting", "$2.27", "$1.50", "0.977"],
], [0.46, 0.18, 0.18, 0.18], num_cols=(1, 2, 3), highlight=5)
text_box(s, 128, yb + 28, tw, [para("note", "Default settings. Gradient Boosting also trained about 8 times faster than the Random Forest (5 s against 39 s per fit).")])
picture(s, "fig07_cv_default_models.png", 128 + tw + 64, y, 1664 - tw - 64, min(520, BOTTOM - y))

# 12 rfecv -------------------------------------------------------------
s = new_slide("Speaker: Utsav. The ranking model is a Random Forest (60 trees, depth 14) on a 30,000-trip sample, so "
              "the run stays affordable: one RFECV fit is 38 rounds of 5-fold CV. Why not keep all 40? Fewer inputs "
              "means a simpler model that is easier to explain and to supply at booking time, at a cost of under 1% in "
              "this check. Recursive feature elimination: Guyon et al. (2002).")
y = header(s, "03 · Feature selection", "Nine inputs do almost all the work")
narrow_and_figure(s, y, [
    para("li", "**RFECV** drops the weakest input, re-scores with 5-fold CV, and repeats from 40 inputs down to 3.", size=28),
    para("li", "The error curve is flat after about 9 inputs. We kept the **smallest set within 1% of the best**.", size=28),
    para("li", "Kept: distance, both zones, standard and JFK rate codes, hour (sin, cos), Newark drop-off, day of week.", size=28),
    para("li", "Dropped: passengers, vendor, boroughs, weekend and rush-hour flags. Their information is already carried by zone and hour.", size=28),
], "fig08_rfecv.png", 600)

# 13 tuning ------------------------------------------------------------
s = new_slide("Speaker: Utsav. Three bars per model: default settings with all 40 inputs, default with the 9 selected "
              "inputs, tuned with the 9 inputs. Being honest: for Gradient Boosting the 9-input tuned model ($2.31) is "
              "still about 2% (4 cents) behind the default model on all 40 inputs ($2.27). We accepted that small cost "
              "for a model with a quarter of the inputs. Tuning helped the Random Forest most; Ridge has no flexibility "
              "to gain. All searches used the same 5 folds and RMSE as the refit metric.")
y = header(s, "03 · Hyperparameter tuning", "Grid search recovered most of the cost of dropping 31 inputs")
tw = 900
yb = table(s, 128, y, tw, [
    ["Model", "Grid", "Best settings (5-fold CV)", "CV RMSE"],
    ["Ridge", "6", "alpha 0.1", "$3.23"],
    ["Random Forest", "12", "no depth limit, 50% of features per split, leaf 3", "$2.33"],
    ["Gradient Boosting", "32", "learning rate 0.05, 300 trees, 63 leaves, L2 1.0", "$2.31"],
], [0.27, 0.11, 0.44, 0.18], num_cols=(3,), highlight=3)
text_box(s, 128, yb + 28, tw, [para("note", "Gradient Boosting is chosen: lowest CV error, and faster to train than the Random Forest.")])
picture(s, "fig09_tuning_effect.png", 128 + tw + 64, y, 1664 - tw - 64, min(440, BOTTOM - y))

# 14 results -----------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. 639,055 trips from 25 to 31 January, used once. Confidence intervals come from "
              "300 bootstrap resamples of the test trips. Gradient Boosting and Random Forest are effectively tied (their "
              "intervals overlap); we prefer Gradient Boosting because it trains about twice as fast. Test RMSE ($2.20) "
              "is close to the CV estimate ($2.31), so the model generalises to a later week. Refitting on all 2.07 "
              "million training trips improves RMSE further, to $2.15 (table t13).")
y = header(s, "04 · Test-week results", "On unseen trips, the model halves the tariff formula's error")
y = card_row(s, y, [
    dict(accent=True, paras=[para("note", "Gradient Boosting RMSE"), para("stat", "$2.20", before=8), para("cp", "95% CI $2.18 to $2.24. Tariff formula: $4.72")]),
    dict(accent=True, paras=[para("note", "Typical miss (MAE)"), para("stat", "$1.45", before=8), para("cp", "on an average fare of $16.81")]),
    dict(accent=True, paras=[para("note", "Variance explained (R²)"), para("stat", "0.976", before=8), para("cp", "tariff formula 0.891, Ridge 0.952")]),
])
picture(s, "fig10_test_results.png", 128, y + 40, 1664, BOTTOM - y - 40)

# 15 predicted ---------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. The $70 JFK point sits exactly on the diagonal: the model learned the flat fare "
              "from the rate code. The small cluster of over-predictions near 22 miles is worth investigating further; "
              "Newark trips, for example, are over-predicted by $1.88 on average. Mean error by distance band ranges "
              "from 7 to 37 cents (table t14).")
y = header(s, "04 · Error analysis", "Predictions follow the diagonal, airport fares included")
cards = [
    dict(paras=[para("cp", "**Residuals are centred on zero** at every distance: no systematic over- or under-charging (mean error under 40 cents in every distance band).")]),
    dict(paras=[para("cp", "**The spread is the traffic we cannot see.** Two trips of the same length and time can differ by $5 or more because one sat in congestion.")]),
]
ch = max(card_height(c["paras"], 816) for c in cards)
picture(s, "fig11_pred_vs_actual.png", 128, y, 1664, BOTTOM - y - 36 - ch)
card_row(s, BOTTOM - ch, cards, h=ch)

# 16 subgroups ---------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. Errors in dollars grow with distance, but as a share of the fare they shrink: "
              "13.6% for trips under a mile, about 3% for trips over 10 miles. Card and cash payers are served almost "
              "equally. The Nassau/Westchester result is the clearest case of a group the model serves badly; in "
              "deployment those trips should fall back to the tariff rule or a human quote. Full table: t14.")
y = header(s, "04 · Error analysis", "Who gets a worse estimate?")
cards = [
    dict(paras=[para("cp", "**Midday and morning** trips have the largest errors, most likely because traffic is least predictable then.")]),
    dict(paras=[para("cp", "**Outer-borough pickups** miss by $1.67 against $1.42 in Manhattan's Yellow Zone, although as a share of their higher fares the error is smaller (8% against 10%).")]),
    dict(accent=True, paras=[para("cp", "**Rare tariffs fail:** 117 Nassau/Westchester trips miss by $22.78 on average. Too few examples to learn from.")]),
]
cw = (1664 - 64) / 3
ch = max(card_height(c["paras"], cw) + (8 if c.get("accent") else 0) for c in cards)
picture(s, "fig12_errors_by_group.png", 128, y, 1664, BOTTOM - y - 36 - ch)
card_row(s, BOTTOM - ch, cards, h=ch)

# 17 importance --------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. Permutation importance is measured on the test week, so it shows what matters "
              "for new trips. Fields at $0.00 were removed by feature selection and are not used by the model. The "
              "duration model is NOT deployable: it uses information from after the trip. We show it only to measure "
              "how much error is due to unpredictable traffic. That is the strongest argument for adding a live traffic "
              "or routing-time estimate in future.")
y = header(s, "04 · What drives the prediction", "Distance and tariff dominate; the missing piece is traffic")
fw = (1664 - 64) * 1.15 / 2.15
picture(s, "fig13_permutation_importance.png", 128, y, fw, min(600, BOTTOM - y))
cx = 128 + fw + 64
yy = text_box(s, cx, y, 1792 - cx, [para("p", "Shuffling one field at a time and re-scoring shows what the model relies on: **distance** first, then the **rate code**, then time and place.")])
card_row(s, yy + 36, [dict(accent=True, paras=[
    para("h3", "Upper-bound check"),
    para("cp", "Adding the **actual trip duration**, which is unknown at booking, cuts test RMSE from **$2.20 to $0.88**."),
    para("note", "Knowing how long the trip takes would cut the error by 60%: time in traffic is the missing piece.", before=16),
])], x=cx, w=1792 - cx)

# 18 application -------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. An estimate with a typical miss of $1.45 is useful to a passenger. A flagged trip "
              "is only a lead, not proof of wrongdoing: a long fare can have a legitimate cause such as a road closure. "
              "Monthly retraining matters because the model learns January 2025 prices and traffic.")
y = header(s, "04 · Real-world use", "How the model could be used")
y = card_row(s, y, [
    dict(accent=True, paras=[para("h3", "Passenger app"), para("cp", "Show an estimated fare range at booking, such as \"$16 to $19\", from pickup, destination and time.")]),
    dict(accent=True, paras=[para("h3", "Regulator"), para("cp", "Flag trips whose metered fare is far above the estimate, as a lead for overcharging checks.")]),
    dict(accent=True, paras=[para("h3", "Fleet planning"), para("cp", "Estimate expected revenue by zone and hour to decide where drivers should wait.")]),
])
card_row(s, y + 44, [dict(paras=[para("cp", "**Guardrails:** show an estimate, never a binding price. Fall back to the tariff rule for rare rate codes (Nassau/Westchester). Retrain monthly, because tariffs and traffic patterns change.")])])

# 19 ethics ------------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. The brief asks for privacy, informed consent, consequences of decisions and "
              "bias. Link the bias point to the error-by-group slide (Figure 12 and table t14). Since 2016 the TLC has "
              "published taxi zones rather than exact coordinates, which lowers the risk of re-identifying a passenger.")
y = header(s, "04 · Ethics", "Ethical considerations")
row_h = (BOTTOM - y - 32) / 2
card_row(s, y, [
    dict(accent=True, paras=[para("h3", "Privacy"), para("cp", "No names, card numbers or GPS points: location is one of 265 zones. But pickup time plus a rare zone pair can still single out a person, so we publish only aggregates, never trip rows.")]),
    dict(accent=True, paras=[para("h3", "Informed consent"), para("cp", "Passengers did not consent to this analysis. The data is released by a public body for public use, which permits it; using it only for aggregate fare modelling respects that purpose.")]),
], h=row_h)
card_row(s, y + row_h + 32, [
    dict(accent=True, paras=[para("h3", "Bias and fairness"), para("cp", "Most trips start in Manhattan, so outer-borough pickups have fewer examples and larger errors ($1.67 against $1.42). Rare out-of-city tariffs fare worst. A quote that is worse for some neighbourhoods would be unfair to their residents.")]),
    dict(accent=True, paras=[para("h3", "Consequences of errors"), para("cp", "An under-quote leaves a rider with a surprise bill; an over-quote may drive them away. The quote must be shown as an estimate, with the error range stated.")]),
], h=row_h)

# 20 limitations -------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas. Be ready to defend the choices: why a chronological split, why RMSE as the main "
              "metric (fares are in dollars and large misses matter most), and why Gradient Boosting over a tied Random "
              "Forest (faster to train).")
y = header(s, "04 · Critical evaluation", "Limitations and next steps")
cw = 800
text_box(s, 128, y, cw, [para("h3", "Limitations"),
    para("li", "**One month of data.** No seasons, holidays or tariff changes; the test week is only seven days later.", size=28),
    para("li", "**Metered distance, not planned distance.** At booking an app would use a routing estimate, which adds some error.", size=28),
    para("li", "**Samples for tuning.** CV and grid search used 100,000 trips to fit our laptops; larger grids might do slightly better.", size=28),
    para("li", "**Feature selection cost 2%** of CV accuracy for a model a quarter the size: a judgement call.", size=28),
])
text_box(s, 128 + cw + 64, y, cw, [para("h3", "Next steps"),
    para("li", "Add a **predicted travel time** from a routing service: the duration check shows this is the largest remaining gain.", size=28),
    para("li", "Train on **12 months** and test on a later month to check stability across seasons.", size=28),
    para("li", "Predict a **range**, not one number, using quantile regression.", size=28),
    para("li", "Handle rare tariffs with rules, or collect more examples.", size=28),
])

# 21 conclusion --------------------------------------------------------
s = new_slide("Speaker: Mohammad Anas, then invite questions from the whole group. 53% = 1 - 2.2047/4.7228. "
              "60% = 1 - 0.8795/2.2047.", dark=True)
y = header(s, "Conclusion", "A pre-trip fare estimate within $1.45 on average, using only nine inputs", dark=True, title_w=1500)
y = card_row(s, y + 20, [
    dict(fill="1E2D4F", line="2C3E66", paras=[para("stat", "53%", color=YELLOW), para("cp", "lower RMSE than the published tariff formula on the unseen test week ($2.20 against $4.72)", color="D5DBE6")]),
    dict(fill="1E2D4F", line="2C3E66", paras=[para("stat", "0.976", color=YELLOW), para("cp", "R²: tuned Gradient Boosting, with a chronological split and leakage-safe pipeline", color="D5DBE6")]),
    dict(fill="1E2D4F", line="2C3E66", paras=[para("stat", "60%", color=YELLOW), para("cp", "lower RMSE again if trip duration were known: traffic time is the main remaining error", color="D5DBE6")]),
], dark=True)
text_box(s, 128, y + 56, 1664, [para("p", "Fit for a passenger estimate and for flagging unusual fares; not for binding prices or rare out-of-city tariffs.", size=32, color="D5DBE6")], dark=True)

# 22 repo --------------------------------------------------------------
s = new_slide("Repository: https://github.com/itsLuffie/AIML-Presentation (the code is in the fare-prediction folder). "
              "The data files are not committed (too large, and freely downloadable).")
y = header(s, "Code repository", "Reproduce every number in this deck")
lw = 1664 - 600 - 64
pill = rect(s, 128, y, 600, 48, YELLOW, rounded=True, radius=24, name="Repository link")
tf = pill.text_frame
tf.margin_left = tf.margin_right = E(18)
tf.margin_top = tf.margin_bottom = 0
tf.vertical_anchor = MSO_ANCHOR.MIDDLE
r = tf.paragraphs[0].add_run()
r.text = "github.com/itsLuffie/AIML-Presentation"
pill.click_action.hyperlink.address = "https://github.com/itsLuffie/AIML-Presentation"
r.font.name, r.font.size, r.font.bold = FONT, Pt(12), True
r.font.color.rgb = rgb(INK)
yy = text_box(s, 128, y + 48 + 24, lw, [para("h3", "How to run"),
    para("li", "Python 3.11 or later; **pip install -r requirements.txt**", size=28),
    para("li", "**python download_data.py** fetches the January 2025 trips and the zone table from the TLC site (about 60 MB)", size=28),
    para("li", "Open **fare_prediction.ipynb** and run all cells. Figures and tables are written to outputs/", size=28),
])
text_box(s, 128, yy + 16, lw, [para("note", "Fixed random seed (42). A full run takes about 15 minutes on a laptop with 16 GB of memory; the README explains each section.")])
card_row(s, y, [dict(paras=[para("h3", "Repository contents"),
    para("cp", "**README.md**: setup, data source, results", size=26, before=8),
    para("cp", "**fare_prediction.ipynb**: the full analysis, run in order", size=26, before=16),
    para("cp", "**download_data.py**: data download", size=26, before=16),
    para("cp", "**requirements.txt**: package versions", size=26, before=16),
    para("cp", "**outputs/**: 13 figures, 17 tables, summary.json", size=26, before=16),
])], x=1792 - 600, w=600)

# 23 references --------------------------------------------------------
s = new_slide("Harvard style. Check the access date matches the day you downloaded the data.")
y = header(s, "References", "Sources")
refs = [
    "Breiman, L. (2001) 'Random forests', _Machine Learning_, 45(1), pp. 5–32.",
    "Friedman, J.H. (2001) 'Greedy function approximation: a gradient boosting machine', _Annals of Statistics_, 29(5), pp. 1189–1232.",
    "Guyon, I., Weston, J., Barnhill, S. and Vapnik, V. (2002) 'Gene selection for cancer classification using support vector machines', _Machine Learning_, 46, pp. 389–422.",
    "Hastie, T., Tibshirani, R. and Friedman, J. (2009) _The Elements of Statistical Learning_. 2nd edn. New York: Springer.",
    "Hoerl, A.E. and Kennard, R.W. (1970) 'Ridge regression: biased estimation for nonorthogonal problems', _Technometrics_, 12(1), pp. 55–67.",
    "NYC Taxi & Limousine Commission (2025) _TLC Trip Record Data: Yellow Taxi, January 2025_ and _Data Dictionary: Yellow Taxi Trip Records_. Available at: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page (Accessed: 6 December 2026).",
    "Pedregosa, F. et al. (2011) 'Scikit-learn: machine learning in Python', _Journal of Machine Learning Research_, 12, pp. 2825–2830.",
]
text_box(s, 128, y, 1664, [para("p", t, size=26, lh=1.35, after=22) for t in refs])

# 24 individual --------------------------------------------------------
s = new_slide("Template only. Each member keeps one copy of this slide in their own submission and writes it "
              "themselves; it must be unique to each student.")
y = header(s, "Individual contribution and reflection", "[Your name], [student number]")
card_row(s, y, [
    dict(paras=[para("h3", "My contribution"), para("p", "[Write in your own words what you did: which parts of the analysis, code, slides or presentation you led, and what you decided.]")]),
    dict(paras=[para("h3", "My reflection"), para("p", "[Write in your own words what you learned, what was difficult, what you would do differently, and how the team worked together.]")]),
], gap=64, h=BOTTOM - y)

prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
