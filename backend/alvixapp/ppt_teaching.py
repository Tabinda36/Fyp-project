"""PowerPoint layouts for the lecture decks built from a lesson's topic (`slide.layout == 'teaching'`).

Every slide type has its own layout, and every box is sized to its text, so slides have no empty
cards and no text running over other boxes. Web pictures keep their credit off the slide face: a
last "Image credits" slide lists them all, as their licences require.
"""
import math

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

GREEN = RGBColor(6, 78, 59)
GOLD = RGBColor(212, 175, 55)
DARK_GOLD = RGBColor(146, 106, 10)
CREAM = RGBColor(254, 249, 231)
MINT = RGBColor(236, 253, 245)
INK = RGBColor(30, 41, 59)
GREY = RGBColor(100, 116, 139)
LIGHT = RGBColor(248, 250, 252)
LINE = RGBColor(226, 232, 240)
RED = RGBColor(185, 28, 28)
PINK = RGBColor(254, 242, 242)
WHITE = RGBColor(255, 255, 255)

SLIDE_W = 13.333
LEFT = 0.8
RIGHT = SLIDE_W - 0.8
TOP = 1.45           # below the header
BOTTOM = 6.8         # above the footer
GAP = 0.15
PAD = 0.14


# ---------------------------------------------------------------------------
# Measuring and drawing
# ---------------------------------------------------------------------------

def text_height(text, width_in, size_pt, line_spacing=1.22):
    """Height (inches) that `text` needs at `size_pt` in a box `width_in` wide (Calibri-like)."""
    char_w = 0.50 * size_pt / 72.0
    per_line = max(8, int(width_in / char_w))
    lines = 0
    for para in str(text or '').split('\n'):
        lines += max(1, math.ceil(len(para) / per_line))
    return lines * size_pt * line_spacing / 72.0


def _box(slide, left, top, width, height, fill=None, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(left), Inches(top), Inches(width), Inches(height))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.25)
    s.shadow.inherit = False
    return s


def _text(slide, left, top, width, paragraphs, height=None):
    """paragraphs: [(text, size, colour, bold)]. Returns the height used (inches)."""
    paragraphs = [p for p in paragraphs if str(p[0] or '').strip()]
    if not paragraphs:
        return 0
    needed = sum(text_height(t, width, size) + 0.04 for t, size, _, _ in paragraphs)
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height or needed))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, (text, size, colour, bold) in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.text = str(text)
        para.font.size = Pt(size)
        para.font.bold = bold
        para.font.color.rgb = colour
        if i:
            para.space_before = Pt(3)
    return needed


def card(slide, left, top, width, label, body, fill, accent, size=12, bullet='•', min_height=0):
    """A labelled card sized to its content. `body` is text or a list of lines.
    Returns the bottom (inches), or `top` when there is nothing to show."""
    lines = [str(x) for x in body] if isinstance(body, (list, tuple)) else ([str(body)] if body else [])
    lines = [x for x in lines if x.strip()]
    if not lines:
        return top
    inner = width - 2 * PAD - 0.06
    paras = [(label.upper(), 9.5, accent, True)]
    paras += [((f"{bullet}  {x}" if isinstance(body, (list, tuple)) and bullet else x), size, INK, False)
              for x in lines]
    height = max(min_height, sum(text_height(t, inner, s) + 0.04 for t, s, _, _ in paras) + 2 * PAD)
    _box(slide, left, top, width, height, fill=fill)
    _box(slide, left, top, 0.06, height, fill=accent, radius=0, shape=MSO_SHAPE.RECTANGLE)
    _text(slide, left + PAD + 0.06, top + PAD, inner, paras)
    return top + height


def strip(slide, top, text, fill=GREEN, colour=CREAM, size=13, width=None):
    """A band across the slide (e.g. "Remember: ..."). Returns its bottom."""
    if not text:
        return top
    width = width or (RIGHT - LEFT)
    height = text_height(text, width - 0.4, size) + 0.24
    _box(slide, LEFT, top, width, height, fill=fill)
    _text(slide, LEFT + 0.2, top + 0.12, width - 0.4, [(text, size, colour, True)])
    return top + height


def picture(slide, url, left, top, max_w, max_h, frame=True):
    """The slide picture fitted in the box. Returns (bottom, drawn)."""
    from .ppt_generator import _add_picture_fit, _slide_picture_stream
    stream = _slide_picture_stream(url)
    if not stream:
        return top, False
    if frame:
        _box(slide, left, top, max_w, max_h, fill=LIGHT, line=LINE)
        _add_picture_fit(slide, stream, Inches(left + 0.1), Inches(top + 0.1), Inches(max_w - 0.2), Inches(max_h - 0.2))
    else:
        _add_picture_fit(slide, stream, Inches(left), Inches(top), Inches(max_w), Inches(max_h))
    return top + max_h, True


def header(slide, badge, title):
    _box(slide, 0, 0, SLIDE_W, 0.12, fill=GOLD, radius=0, shape=MSO_SHAPE.RECTANGLE)
    _text(slide, LEFT, 0.38, RIGHT - LEFT, [(str(badge or '').upper(), 10, DARK_GOLD, True)])
    _text(slide, LEFT, 0.62, RIGHT - LEFT, [(title, 24 if len(str(title)) < 60 else 20, GREEN, True)])


def footer(slide, day, topic):
    _text(slide, LEFT, 7.0, RIGHT - LEFT, [(f"ALVIX AI ACADEMY  |  Day {day}: {topic}", 9, GREY, False)])


def _fit(fn, *args):
    """Lays a slide out at normal text size; if it would run past the footer, uses smaller text."""
    for size in (13, 12, 11, 10):
        bottom = fn(*args, size=size, dry=True)
        if bottom <= BOTTOM:
            break
    return fn(*args, size=size, dry=False)


# ---------------------------------------------------------------------------
# Slide layouts
# ---------------------------------------------------------------------------

def _cover(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    _box(slide, 0, 0, SLIDE_W, 7.5, fill=GREEN, radius=0, shape=MSO_SHAPE.RECTANGLE)
    has_pic = bool(s.get('image_url'))
    text_w = 7.0 if has_pic else 11.7
    _box(slide, LEFT, 1.0, 2.9, 0.38, fill=GOLD, radius=0.3)
    _text(slide, LEFT + 0.15, 1.07, 2.7, [(s.get('badge', ''), 11, GREEN, True)])
    y = 1.65
    y += _text(slide, LEFT, y, text_w, [(s.get('title', ''), 36, WHITE, True)]) + 0.15
    y += _text(slide, LEFT, y, text_w, [(s.get('course_name', ''), 16, CREAM, True)]) + 0.08
    y += _text(slide, LEFT, y, text_w, [(s.get('subtitle', ''), 12, RGBColor(167, 199, 186), False)]) + 0.3
    points = s.get('key_points') or []
    if points:
        _text(slide, LEFT, y, text_w, [("TODAY WE LEARN", 11, GOLD, True)])
        y += 0.35
        for p in points[:4]:
            h = text_height(p, text_w - 0.5, 14) + 0.16
            _box(slide, LEFT, y, text_w, h, fill=RGBColor(18, 98, 76), radius=0.25)
            _text(slide, LEFT + 0.25, y + 0.08, text_w - 0.5, [(f"✓  {p}", 14, WHITE, False)])
            y += h + 0.1
    if has_pic:
        picture(slide, s['image_url'], 8.25, 0.9, 4.4, 5.7, frame=False)
    _text(slide, LEFT, 7.0, 11.7, [("ALVIX AI ACADEMY", 9, RGBColor(167, 199, 186), True)])
    return slide


def _overview(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    width = RIGHT - LEFT
    y = TOP + _text(slide, LEFT, TOP, width, [(s.get('teacher_briefing', ''), 15, INK, False)]) + 0.3
    objectives = s.get('learning_objectives') or []
    col_w = (width - 0.25) / 2
    rows = max(1, math.ceil(len(objectives) / 2))
    room = (BOTTOM - 1.0 - y) / rows - 0.15
    for row in range(0, len(objectives), 2):
        pair = objectives[row:row + 2]
        h = max(max(text_height(o, col_w - 0.9, 16) for o in pair) + 0.4, min(room, 1.3))
        for i, obj in enumerate(pair):
            x = LEFT + i * (col_w + 0.25)
            _box(slide, x, y, col_w, h, fill=WHITE, line=LINE)
            _text(slide, x + 0.2, y + 0.18, 0.6, [(f"{row + i + 1:02d}", 22, GOLD, True)])
            _text(slide, x + 0.85, y + 0.22, col_w - 1.0, [(obj, 16, INK, False)])
        y += h + 0.15
    strip(slide, y + 0.15, f"Rule of thumb: {s.get('teacher_core_rule', '')}",
          fill=CREAM, colour=DARK_GOLD, size=13)
    return slide


def _point_layout(slide, s, size, dry):
    t = s.get('teaching') or {}
    has_pic = bool(s.get('image_url'))
    left_w = 7.25 if has_pic else RIGHT - LEFT
    y = TOP
    explanation = t.get('explanation', '')
    if not dry:
        _text(slide, LEFT, y, left_w, [(explanation, size + 2, INK, False)])
    y += text_height(explanation, left_w, size + 2) + 0.04 + 0.2
    ideas = [i for i in t.get('key_ideas') or [] if str(i).strip()]
    why = t.get('why_it_matters') or ''
    blocks = []
    if ideas:
        blocks.append(("Key ideas", ideas, MINT, GREEN, '✓'))
    elif why:
        blocks.append(("Why it matters", why, MINT, GREEN, None))
    blocks.append(("Example", t.get('example', ''), CREAM, DARK_GOLD, None))
    if not ideas and not why and s.get('watch_out'):
        blocks.append(("Watch out", s['watch_out'], PINK, RED, None))
    for label, body, fill, accent, bullet in blocks:
        if dry:
            lines = body if isinstance(body, list) else [body]
            if any(str(x).strip() for x in lines):
                inner = left_w - 2 * PAD - 0.06
                y += sum(text_height((f"{bullet}  {x}" if bullet else x), inner, size) + 0.04 for x in lines) \
                    + text_height(label, inner, 9.5) + 0.04 + 2 * PAD + GAP
        else:
            y = card(slide, LEFT, y, left_w, label, body, fill, accent, size=size, bullet=bullet or '') + GAP
    right_bottom = TOP
    if has_pic:
        x = LEFT + left_w + 0.3
        w = RIGHT - x
        pic_h = 3.3 if (ideas and why) else 3.9
        if not dry:
            right_bottom, _ = picture(slide, s['image_url'], x, TOP, w, pic_h)
        else:
            right_bottom = TOP + pic_h
        right_bottom += GAP
        if ideas and why:
            if dry:
                right_bottom += text_height(why, w - 2 * PAD - 0.06, size - 1) + 0.5 + GAP
            else:
                right_bottom = card(slide, x, right_bottom, w, "Why it matters", why, LIGHT, GREY, size=size - 1) + GAP
    bottom = max(y, right_bottom)
    remember = f"Remember: {t['takeaway']}" if t.get('takeaway') else ''
    if dry:
        return bottom + (text_height(remember, RIGHT - LEFT - 0.4, size) + 0.24 if remember else 0)
    strip(slide, bottom, remember, size=size)
    return bottom


def _point(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    _fit(_point_layout, slide, s)
    return slide


def _topic_map(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    has_pic = bool(s.get('image_url'))
    width = (7.6 if has_pic else RIGHT - LEFT)
    half = (BOTTOM - TOP - 0.3) / 2
    y = card(slide, LEFT, TOP, width, "Today's lesson", s.get('today_points') or [], MINT, GREEN,
             size=20, bullet='★', min_height=half) + 0.3
    card(slide, LEFT, y, width, "Coming in the other lessons of this topic", s.get('other_points') or [],
         LIGHT, GREY, size=18, bullet='→', min_height=half)
    if has_pic:
        picture(slide, s['image_url'], LEFT + width + 0.35, TOP, RIGHT - LEFT - width - 0.35, BOTTOM - TOP)
    return slide


def _workflow(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    steps = s.get('visual_steps') or []
    n = max(1, len(steps))
    arrow = 0.35
    w = (RIGHT - LEFT - arrow * (n - 1)) / n
    h = max(text_height(st, w - 0.3, 14) for st in steps) + 1.1 if steps else 1.5
    y = 2.1
    for i, step in enumerate(steps):
        x = LEFT + i * (w + arrow)
        fill, num_fill, num_col = (MINT, GREEN, WHITE) if i % 2 == 0 else (CREAM, GOLD, GREEN)
        _box(slide, x, y, w, h, fill=fill, line=LINE)
        _box(slide, x + w / 2 - 0.3, y + 0.18, 0.6, 0.6, fill=num_fill, shape=MSO_SHAPE.OVAL)
        num = slide.shapes.add_textbox(Inches(x + w / 2 - 0.3), Inches(y + 0.18), Inches(0.6), Inches(0.6))
        num.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = num.text_frame.paragraphs[0]
        p.text = str(i + 1)
        p.font.size = Pt(18)
        p.font.bold = True
        p.font.color.rgb = num_col
        p.alignment = PP_ALIGN.CENTER
        _text(slide, x + 0.15, y + 0.95, w - 0.3, [(step, 14, INK, True)])
        if i < n - 1:
            ar = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + w + 0.05), Inches(y + h / 2 - 0.15),
                                        Inches(arrow - 0.1), Inches(0.3))
            ar.fill.solid()
            ar.fill.fore_color.rgb = GOLD
            ar.line.fill.background()
    rule = (s.get('key_invariants') or [''])[0]
    strip(slide, y + h + 0.5, f"Rule to remember: {rule}" if rule else '', fill=CREAM, colour=DARK_GOLD)
    return slide


def _case(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    has_pic = bool(s.get('image_url'))
    width = 7.6 if has_pic else RIGHT - LEFT
    col = (width - 0.2) / 2
    items = [("Situation", s.get('company_context'), LIGHT, GREY), ("Problem", s.get('problem_statement'), PINK, RED),
             ("What they did", s.get('solution_architecture'), MINT, GREEN),
             ("Result", s.get('key_metric_impact'), CREAM, DARK_GOLD)]
    y = TOP
    half = (BOTTOM - TOP - 0.2) / 2
    for row in (items[:2], items[2:]):
        bottoms = [card(slide, LEFT + i * (col + 0.2), y, col, *item, size=16, min_height=half)
                   for i, item in enumerate(row)]
        y = max(bottoms) + 0.2
    if has_pic:
        picture(slide, s['image_url'], LEFT + width + 0.35, TOP, RIGHT - LEFT - width - 0.35, BOTTOM - TOP)
    return slide


def _tips(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    col = (RIGHT - LEFT - 0.3) / 2
    full = BOTTOM - TOP
    card(slide, LEFT, TOP, col, "Common mistakes", s.get('common_mistakes') or [], PINK, RED, size=17, bullet='✗',
         min_height=full)
    card(slide, LEFT + col + 0.3, TOP, col, "Good habits", s.get('pro_tips') or [], MINT, GREEN, size=17, bullet='✓',
         min_height=full)
    return slide


def _code(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    code = str(s.get('code_snippet') or '')
    w = 7.9
    h = min(BOTTOM - TOP, text_height(code, w - 0.4, 12) + 0.5)
    _box(slide, LEFT, TOP, w, h, fill=RGBColor(15, 23, 42))
    box = slide.shapes.add_textbox(Inches(LEFT + 0.2), Inches(TOP + 0.2), Inches(w - 0.4), Inches(h - 0.4))
    box.text_frame.word_wrap = True
    for i, line in enumerate(code.split('\n')[:24]):
        para = box.text_frame.paragraphs[0] if i == 0 else box.text_frame.add_paragraph()
        para.text = line
        para.font.size = Pt(12)
        para.font.name = 'Consolas'
        para.font.color.rgb = RGBColor(226, 232, 240)
    card(slide, LEFT + w + 0.3, TOP, RIGHT - LEFT - w - 0.3, "What to notice",
         " ".join(s.get('teacher_observations') or []), MINT, GREEN, size=13)
    return slide


def _assignment(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    left_w = 7.2
    tasks = s.get('assignment_tasks') or []
    tall = BOTTOM - TOP - 0.85
    y = card(slide, LEFT, TOP, left_w, "Tasks", [f"{i}. {t}" for i, t in enumerate(tasks, start=1)], MINT, GREEN,
             size=16, bullet='', min_height=tall)
    y2 = card(slide, LEFT + left_w + 0.3, TOP, RIGHT - LEFT - left_w - 0.3, "Before you submit",
              s.get('success_checklist') or [], LIGHT, GREY, size=15, bullet='☐', min_height=tall)
    strip(slide, max(y, y2) + 0.2, s.get('next_day_preview', ''), fill=CREAM, colour=DARK_GOLD, size=15)
    return slide


def _quiz(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    letters = 'ABCDE'
    y = TOP
    width = RIGHT - LEFT
    questions = [q for q in s.get('questions') or [] if isinstance(q, dict)]
    size = 13 if len(questions) <= 3 else 11
    for i, q in enumerate(questions[:4], start=1):
        options = [f"{letters[j] if j < 5 else j + 1}. {o}" for j, o in enumerate(q.get('options') or [])]
        qh = text_height(f"Q{i}. {q.get('question', '')}", width - 0.4, size) + 0.05
        col = (width - 0.5) / 2
        oh = sum(max(text_height(options[k], col, size - 1),
                     text_height(options[k + 1], col, size - 1) if k + 1 < len(options) else 0) + 0.05
                 for k in range(0, len(options), 2))
        h = qh + oh + 0.3
        _box(slide, LEFT, y, width, h, fill=WHITE, line=LINE)
        _text(slide, LEFT + 0.2, y + 0.12, width - 0.4, [(f"Q{i}. {q.get('question', '')}", size, GREEN, True)])
        oy = y + 0.15 + qh
        for k in range(0, len(options), 2):
            row_h = 0
            for j, opt in enumerate(options[k:k + 2]):
                row_h = max(row_h, _text(slide, LEFT + 0.2 + j * (col + 0.1), oy, col, [(opt, size - 1, INK, False)]))
            oy += row_h + 0.05
        y += h + 0.15
    return slide


def _summary(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    has_pic = bool(s.get('image_url'))
    width = 7.6 if has_pic else RIGHT - LEFT
    y = card(slide, LEFT, TOP, width, "By now you can", s.get('checklist') or [], MINT, GREEN, size=19, bullet='✓',
             min_height=BOTTOM - TOP - 1.1)
    strip(slide, y + 0.25, s.get('next_milestone', ''), size=16, width=width)
    if has_pic:
        picture(slide, s['image_url'], LEFT + width + 0.35, TOP, RIGHT - LEFT - width - 0.35, BOTTOM - TOP)
    return slide


def _tools(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    tools = s.get('tools') or []
    has_pic = bool(s.get('image_url'))
    area_w = 8.6 if has_pic else RIGHT - LEFT
    col = (area_w - 0.25) / 2
    rows = max(1, math.ceil(len(tools) / 2))
    row_h = min(2.4, (BOTTOM - TOP - 0.2 * (rows - 1)) / rows)
    price_colour = {'Free': (MINT, GREEN), 'Free plan': (RGBColor(224, 242, 254), RGBColor(7, 89, 133)),
                    'Paid': (CREAM, DARK_GOLD)}
    for i, tool in enumerate(tools):
        x = LEFT + (i % 2) * (col + 0.25)
        y = TOP + (i // 2) * (row_h + 0.2)
        _box(slide, x, y, col, row_h, fill=WHITE, line=LINE)
        _box(slide, x, y, 0.08, row_h, fill=GREEN if i % 2 == 0 else GOLD, radius=0, shape=MSO_SHAPE.RECTANGLE)
        fill, colour = price_colour.get(tool.get('price'), (LIGHT, GREY))
        _box(slide, x + col - 1.3, y + 0.18, 1.1, 0.34, fill=fill, radius=0.4)
        _text(slide, x + col - 1.25, y + 0.22, 1.0, [(tool.get('price', ''), 10, colour, True)])
        _text(slide, x + 0.3, y + 0.18, col - 1.7, [(tool.get('name', ''), 17, GREEN, True)])
        _text(slide, x + 0.3, y + 0.72, col - 0.5, [(tool.get('use', ''), 14, INK, False)])
    if has_pic:
        picture(slide, s['image_url'], LEFT + area_w + 0.3, TOP, RIGHT - LEFT - area_w - 0.3, 3.4)
    return slide


def _explained(prs, layout, s, day, topic):
    """The lecture's important points, each with a short explanation."""
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    items = s.get('explained_points') or []
    width = RIGHT - LEFT
    for size in (14, 13, 12, 11):
        heights = [text_height(i.get('point', ''), width - 1.0, size + 1) + text_height(i.get('detail', ''), width - 1.0, size)
                   + 0.35 for i in items]
        if TOP + sum(heights) + 0.12 * len(items) <= BOTTOM:
            break
    y = TOP
    for n, (item, h) in enumerate(zip(items, heights), start=1):
        _box(slide, LEFT, y, width, h, fill=WHITE, line=LINE)
        _box(slide, LEFT + 0.15, y + 0.15, 0.45, 0.45, fill=GREEN, shape=MSO_SHAPE.OVAL)
        num = slide.shapes.add_textbox(Inches(LEFT + 0.15), Inches(y + 0.15), Inches(0.45), Inches(0.45))
        num.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = num.text_frame.paragraphs[0]
        para.text = str(n)
        para.font.size = Pt(14)
        para.font.bold = True
        para.font.color.rgb = GOLD
        para.alignment = PP_ALIGN.CENTER
        _text(slide, LEFT + 0.8, y + 0.15, width - 1.0,
              [(item.get('point', ''), size + 1, GREEN, True), (item.get('detail', ''), size, INK, False)])
        y += h + 0.12
    return slide


def _generic(prs, layout, s, day, topic):
    slide = prs.slides.add_slide(layout)
    header(slide, s.get('badge'), s.get('title'))
    footer(slide, day, topic)
    card(slide, LEFT, TOP, RIGHT - LEFT, "Key points", s.get('key_points') or [], LIGHT, GREEN, size=14)
    return slide


def render_teaching_slide(prs, layout, s, day, topic):
    kind = str(s.get('type', '')).lower()
    if kind == 'cover':
        return _cover(prs, layout, s, day, topic)
    if kind == 'overview':
        return _overview(prs, layout, s, day, topic)
    if kind == 'tools':
        return _tools(prs, layout, s, day, topic)
    if s.get('teaching'):
        return _point(prs, layout, s, day, topic)
    if s.get('explained_points'):
        return _explained(prs, layout, s, day, topic)
    if s.get('today_points') or s.get('other_points'):
        return _topic_map(prs, layout, s, day, topic)
    if s.get('visual_steps'):
        return _workflow(prs, layout, s, day, topic)
    if kind == 'case_study':
        return _case(prs, layout, s, day, topic)
    if kind == 'tips_and_pitfalls':
        return _tips(prs, layout, s, day, topic)
    if kind == 'code':
        return _code(prs, layout, s, day, topic)
    if kind == 'assignment':
        return _assignment(prs, layout, s, day, topic)
    if kind == 'quiz':
        return _quiz(prs, layout, s, day, topic)
    if kind == 'verification':
        return _summary(prs, layout, s, day, topic)
    return _generic(prs, layout, s, day, topic)


def render_image_credits(prs, layout, slides_list, day, topic):
    """Last slide: who made each web picture and its licence."""
    credits = [(s.get('slide_number'), s.get('image_alt', ''), s['image_credit'], (s.get('web_image') or {}).get('source', ''))
               for s in slides_list if s.get('image_credit')]
    if not credits:
        return None
    slide = prs.slides.add_slide(layout)
    header(slide, "SOURCES", "Image credits")
    footer(slide, day, topic)
    lines = [f"Slide {n}: {alt} — {credit}" + (f" ({src})" if src else '') for n, alt, credit, src in credits]
    card(slide, LEFT, TOP, RIGHT - LEFT, "Pictures used in this lecture", lines, LIGHT, GREY, size=11, bullet='•')
    return slide
