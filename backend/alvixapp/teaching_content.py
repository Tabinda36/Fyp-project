"""Slide content for students: explanation, key ideas, example, why it matters, takeaway and a
real picture for every point of a lesson. No instructions to the teacher.

Sources:
- `fallback_point_content`: built-in, subject-aware text (instant, no network). Every new deck
  starts with it.
- `ai_teaching_content`: Gemini writes point-specific explanations, key ideas and examples, plus a
  short picture search phrase for each point.
- `image_search.attach_web_images`: a licensed picture for each point, found on the web.

`enrich_lesson_deck` applies both to a saved admin deck, once. It runs in the background: for
every tier right after a course is generated (`start_level_enrichment`), and for a single lesson
after it is first shown (`start_ai_enrichment`). Nobody waits for it.
"""
import json
import logging
import os
import threading

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)

_SOFTWARE = {
    'noun': 'software',
    'examples': [
        "A food-delivery app: {p} decides whether an order is processed correctly when hundreds arrive at once.",
        "A school result portal: {p} keeps every student's marks correct when teachers edit them at the same time.",
        "A bank's mobile app: {p} is what stops a transfer from being applied twice.",
    ],
}

DOMAIN_TEACHING = {
    'web': {
        'noun': 'websites',
        'examples': [
            "An online shop's product page: {p} decides how fast and clearly the page works on a phone.",
            "A school website: {p} makes the timetable readable and easy to find.",
            "A news site: {p} affects how quickly readers reach the story they want.",
        ],
    },
    'mobile': {
        'noun': 'mobile apps',
        'examples': [
            "A ride-hailing app: {p} decides whether booking a car feels smooth or frustrating.",
            "A banking app: {p} keeps the screens clear and safe on a small display.",
            "A food-delivery app: {p} affects how the app behaves on a slow network.",
        ],
    },
    'ai': {
        'noun': 'AI systems',
        'examples': [
            "A spam filter: {p} decides how many real emails are wrongly blocked.",
            "A hospital's X-ray assistant: {p} affects whether doctors can trust its suggestions.",
            "A shop's product recommender: {p} changes what customers are shown next.",
        ],
    },
    'data': {
        'noun': 'data work',
        'examples': [
            "A school's exam results: {p} decides whether the class average shown to parents is correct.",
            "A shop's monthly sales sheet: {p} reveals which product really sells best.",
            "A cricket team's match data: {p} shows which batting order wins more often.",
        ],
    },
    'security': {
        'noun': 'security',
        'examples': [
            "A university login page: {p} decides whether an attacker can guess passwords.",
            "An online shop: {p} protects customers' card details.",
            "A company email system: {p} helps stop phishing messages from reaching staff.",
        ],
    },
    'design': {
        'noun': 'design',
        'examples': [
            "A café menu: {p} decides which dishes customers notice first.",
            "A concert poster: {p} makes the date and venue readable from across the street.",
            "A mobile banking screen: {p} guides the eye to the 'Send money' button.",
        ],
    },
    'software_design': {
        'noun': 'software design',
        'examples': [
            "A booking system: {p} decides whether adding a new payment method breaks other features.",
            "A school management system: {p} keeps attendance, fees and results separate and easy to change.",
            "An online shop: {p} lets the team change the delivery rules without touching checkout.",
        ],
    },
    'cs': _SOFTWARE,
}

GENERAL_TEACHING = {
    'noun': 'this subject',
    'examples': [
        "In daily life: {p} is what makes the result reliable instead of a lucky guess.",
        "At work: a professional uses {p} to get the same good result every time.",
        "At home: trying {p} step by step shows why each step matters.",
    ],
}


def teaching_templates(course_title):
    from .ai_services import is_software_course
    from .tier_curriculum import course_domain
    domain = course_domain(course_title)
    if domain in DOMAIN_TEACHING:
        return DOMAIN_TEACHING[domain]
    return _SOFTWARE if is_software_course(course_title) else GENERAL_TEACHING


def _lower_first(text):
    text = str(text).strip()
    return text[:1].lower() + text[1:] if text else text


def fallback_point_content(point, index, ctx):
    """Built-in content for one point of the lesson (no network)."""
    from .image_search import image_query
    t = teaching_templates(ctx['course_title'])
    p = _lower_first(point)
    profile = ctx['profile']
    return {
        'explanation': (
            f"{point} is a building block of {ctx['topic']} in {ctx['course_title']}. "
            f"At {ctx['level']} level the focus is {profile['overview_focus']}."
        ),
        'key_ideas': [],
        'example': t['examples'][index % len(t['examples'])].format(p=p),
        'why_it_matters': (f"Good {t['noun']} depends on {p}: done well, results are clear and reliable; "
                           f"skipped, problems appear later and cost more to fix."),
        'takeaway': f"Apply {p} on purpose, and check your result against it.",
        'image_query': image_query(point, ctx['course_title']),
    }


# ---------------------------------------------------------------------------
# AI (Gemini)
# ---------------------------------------------------------------------------

_TEXT_FIELDS = ('explanation', 'example', 'why_it_matters', 'takeaway', 'image_query')


def _valid_ai_answer(data, points):
    if not isinstance(data, dict) or not isinstance(data.get('points'), list):
        return None
    out = []
    for item in data['points'][:len(points)]:
        if not isinstance(item, dict):
            return None
        row = {k: str(item.get(k) or '').strip() for k in _TEXT_FIELDS}
        ideas = item.get('key_ideas') if isinstance(item.get('key_ideas'), list) else []
        row['key_ideas'] = [str(i).strip() for i in ideas if str(i).strip()][:4]
        if not row['explanation'] or not row['example'] or len(row['explanation']) < 40:
            return None
        out.append(row)
    if len(out) != len(points):
        return None
    case = data.get('case') if isinstance(data.get('case'), dict) else {}
    case = {k: str(case.get(k) or '').strip() for k in ('context', 'problem', 'solution', 'result')}
    return {'points': out, 'case': case if all(case.values()) else None}


def ai_teaching_content(ctx, points):
    """Gemini's slide content for the lesson's points, or None."""
    from .ai_helpers import get_gemini_api_key
    api_key = get_gemini_api_key()
    if not api_key or not points:
        return None
    profile = ctx['profile']
    listed = "\n".join(f"{i}. {p}" for i, p in enumerate(points, start=1))
    prompt = f"""You write lecture slides for university students in Pakistan.
Course: "{ctx['course_title']}" — {ctx['level']} level, benchmarked to {profile['university']} ({profile['country']}).
Teaching style: {profile['approach']}
Today's topic: "{ctx['topic']}". Points of today's lecture:
{listed}

For EACH point, in the same order, write slide content for students (not instructions for the teacher):
- explanation: 2-3 clear, accurate sentences that teach the point itself (definitions, how it works).
- key_ideas: 3 short bullet facts a student should note down (max 12 words each).
- example: one concrete, realistic example (a named app, product, company or everyday situation, ideally familiar in Pakistan) showing the point.
- why_it_matters: one sentence on why this matters in real work.
- takeaway: one short sentence to remember.
- image_query: 2-5 words to search for a clear photo or diagram of this point (e.g. "MVVM architecture diagram").
Also write one real-world case about today's topic: context, problem, solution, result (one sentence each).
Use simple English. Stay strictly on this course's subject. Return ONLY JSON:
{{"points": [{{"explanation": "", "key_ideas": ["", "", ""], "example": "", "why_it_matters": "", "takeaway": "", "image_query": ""}}],
  "case": {{"context": "", "problem": "", "solution": "", "result": ""}}}}"""
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL, contents=prompt, config={'response_mime_type': 'application/json'})
        text = (response.text or '').strip().strip('`')
        if text.startswith('json'):
            text = text[4:]
        return _valid_ai_answer(json.loads(text), points)
    except Exception as exc:
        logger.warning("AI slide content failed for %s: %s", ctx['topic'], exc)
        return None


# ---------------------------------------------------------------------------
# Enriching saved decks (AI text + web pictures), in the background
# ---------------------------------------------------------------------------

def needs_enrichment(pdata):
    """True while a saved deck still has built-in text (and a key is set) or no web pictures yet."""
    from .ai_helpers import get_gemini_api_key
    if not isinstance(pdata, dict) or not pdata.get('slides_list') or pdata.get('source') == 'uploaded_ppt':
        return False
    from .image_search import IMAGES_VERSION
    wants_ai = _wants_ai(pdata) and bool(get_gemini_api_key())
    return wants_ai or pdata.get('images_version', 0) < IMAGES_VERSION


# Version of the AI slide content format (2: key ideas and "why it matters", no teacher tips).
TEACHING_SCHEMA = 2


def _wants_ai(pdata):
    """Built-in text, or AI text written in an older format (e.g. without key ideas)."""
    return pdata.get('teaching_source') == 'built-in' or (
        pdata.get('teaching_source') == 'ai' and pdata.get('teaching_schema', 1) < TEACHING_SCHEMA)


def enrich_lesson_deck(lesson_id, use_ai=True):
    """Improves one admin lesson's saved deck: Gemini's text (once) and real web pictures (once).
    Builds the deck first when the lesson has none. Returns True when something changed."""
    from .image_search import attach_web_images
    from .lecture_deck import apply_teaching_content, build_topic_deck, deck_is_current, lesson_context
    from .models import DailyLesson
    from .ppt_service import _audio_path
    lesson = DailyLesson.objects.select_related('course_level__parent_course', 'generated_course').get(pk=lesson_id)
    pdata = lesson.presentation_data
    if not deck_is_current(pdata):
        pdata = build_topic_deck(lesson)
    if pdata.get('source') == 'uploaded_ppt':
        return False
    ctx = lesson_context(lesson)
    changed_slides, changed = [], False
    if use_ai and _wants_ai(pdata):
        point_slides = [s for s in pdata['slides_list'] if s.get('point')]
        answer = ai_teaching_content(ctx, [s['point'] for s in point_slides])
        if answer:
            changed_slides += apply_teaching_content(pdata, answer, ctx)
            pdata['teaching_source'] = 'ai'
            pdata['teaching_schema'] = TEACHING_SCHEMA
            changed = True
    from .image_search import IMAGES_VERSION, reset_web_images
    if pdata.get('images_version', 0) < IMAGES_VERSION:
        before = {s.get('slide_number'): s.get('image_url') for s in pdata['slides_list']}
        reset_web_images(pdata['slides_list'])  # pictures found under older, looser rules
        attach_web_images(pdata['slides_list'], ctx['course_title'])
        updated = [s for s in pdata['slides_list'] if s.get('image_url') != before.get(s.get('slide_number'))]
        if updated:
            from .lecture_deck import attach_lecture_narration
            attach_lecture_narration(updated, ctx)  # the spoken line about the picture
            changed_slides += [s.get('slide_number') for s in updated]
        pdata['images_searched'] = True
        pdata['images_version'] = IMAGES_VERSION
        changed = True
    if not changed:
        return False
    DailyLesson.objects.filter(pk=lesson.pk).update(presentation_data=pdata)
    for number in set(changed_slides):  # their narration changed: drop the old audio
        try:
            os.remove(_audio_path(lesson.pk, number))
        except OSError:
            pass
    return True


# Old name, kept for callers.
def enrich_deck_with_ai(lesson_id):
    return enrich_lesson_deck(lesson_id, use_ai=True)


_RUNNING = set()
_LOCK = threading.Lock()


def _run_in_background(key, work):
    if getattr(settings, 'RUNNING_TESTS', False):
        return False  # tests run the work directly
    with _LOCK:
        if key in _RUNNING:
            return False
        _RUNNING.add(key)

    def run():
        try:
            work()
        except Exception as exc:
            logger.warning("Slide enrichment %s failed: %s", key, exc)
        finally:
            with _LOCK:
                _RUNNING.discard(key)
            close_old_connections()

    threading.Thread(target=run, daemon=True, name=f"alvix-slides-{key}").start()
    return True


def start_ai_enrichment(lesson):
    """Improves one lesson's deck in the background (after it is first shown)."""
    if not needs_enrichment(lesson.presentation_data):
        return False
    return _run_in_background(f"lesson-{lesson.pk}", lambda: enrich_lesson_deck(lesson.pk))


def enrich_level_decks(course_level, use_ai=True):
    """Builds and improves the deck of every admin lesson of a tier. Returns how many changed."""
    from .models import DailyLesson
    count = 0
    for lesson_id in DailyLesson.objects.filter(course_level=course_level, generated_course__isnull=True
                                                ).order_by('day_number').values_list('id', flat=True):
        try:
            count += bool(enrich_lesson_deck(lesson_id, use_ai=use_ai))
        except Exception as exc:
            logger.warning("Deck for lesson %s could not be prepared: %s", lesson_id, exc)
    return count


def start_level_enrichment(levels, use_ai=True):
    """Right after a course is generated: prepare every tier's slides (text and pictures) in the
    background, so they are ready before students open them."""
    levels = list(levels)
    if not levels:
        return False
    key = "levels-" + "-".join(str(level.pk) for level in levels)
    return _run_in_background(key, lambda: [enrich_level_decks(level, use_ai=use_ai) for level in levels])
