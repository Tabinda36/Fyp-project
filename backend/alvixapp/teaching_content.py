"""Teaching content for lecture slides: explanation, example, class activity, discussion question,
teacher tip and takeaway for every point of a lesson.

Two sources:
- `fallback_point_content`: built-in, subject-aware text (instant, no network). Every new deck
  starts with it.
- `ai_teaching_content`: Gemini writes point-specific explanations and examples. It runs once per
  admin lesson in a background thread after the deck is first shown (`start_ai_enrichment`), so
  nobody waits for it; the next view shows the richer deck. Without a Gemini key, or when the
  answer is invalid, the built-in text stays.
"""
import json
import logging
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
    'activities': [
        "Pairs write a tiny program (10-15 lines) that shows {p}, then swap and test each other's code.",
        "Trace a short example on the board step by step; students predict each output before you run it.",
        "Give a buggy snippet; students find where {p} was ignored and fix it.",
    ],
    'questions': [
        "Where would a real app break if a developer ignored {p}?",
        "How would you explain {p} to a friend who has never programmed?",
        "Which everyday app do you think relies on {p}, and how?",
    ],
    'tips': [
        "Live-code a small example; make one deliberate mistake and let students catch it.",
        "Draw the idea on the board before showing any code.",
        "Ask students to predict the result first, then run the code to check.",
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
        'activities': [
            "Open any website with the browser developer tools and find where {p} is used.",
            "Build a one-section HTML page that shows {p}; compare results in pairs.",
            "Show a badly built page; students list three fixes related to {p}.",
        ],
        'questions': [
            "Which website you use daily does {p} well, and which does it badly?",
            "What would a user notice first if {p} was missing?",
            "How would you test {p} on a phone and on a laptop?",
        ],
        'tips': [
            "Keep a live page open and change one thing at a time while students watch.",
            "Compare a good and a bad real website side by side before naming the rule.",
            "Let students inspect real pages with developer tools; it makes the idea concrete.",
        ],
    },
    'mobile': {
        'noun': 'mobile apps',
        'examples': [
            "A ride-hailing app: {p} decides whether booking a car feels smooth or frustrating.",
            "A banking app: {p} keeps the screens clear and safe on a small display.",
            "A food-delivery app: {p} affects how the app behaves on a slow network.",
        ],
        'activities': [
            "Students open two apps on their phones and compare how each handles {p}.",
            "Sketch three screens on paper that apply {p}, then review them in pairs.",
            "Run a small app in the emulator; change one setting related to {p} and observe.",
        ],
        'questions': [
            "Which app on your phone handles {p} best? Why?",
            "What happens to users when an app ignores {p}?",
            "How would {p} differ on Android and iOS?",
        ],
        'tips': [
            "Use students' own phones as live examples.",
            "Show the same screen on a small and a large device.",
            "Ask students to rate real apps against today's point.",
        ],
    },
    'ai': {
        'noun': 'AI systems',
        'examples': [
            "A spam filter: {p} decides how many real emails are wrongly blocked.",
            "A hospital's X-ray assistant: {p} affects whether doctors can trust its suggestions.",
            "A shop's product recommender: {p} changes what customers are shown next.",
        ],
        'activities': [
            "Give a small labelled dataset on paper; groups apply {p} by hand before using any tool.",
            "Run a ready-made notebook, change one setting related to {p}, and compare the results.",
            "Students list where {p} could go wrong in a real AI product and how to check it.",
        ],
        'questions': [
            "Where have you met an AI system that got {p} wrong?",
            "How would you check that {p} was done correctly?",
            "What risks appear if {p} is ignored in a real product?",
        ],
        'tips': [
            "Start with a tiny example students can work by hand, then scale up with tools.",
            "Show one failure case; it explains the idea faster than a success.",
            "Connect the point to an AI tool students already use.",
        ],
    },
    'data': {
        'noun': 'data work',
        'examples': [
            "A school's exam results: {p} decides whether the class average shown to parents is correct.",
            "A shop's monthly sales sheet: {p} reveals which product really sells best.",
            "A cricket team's match data: {p} shows which batting order wins more often.",
        ],
        'activities': [
            "Give a 15-row table (e.g. class marks); groups apply {p} and share one finding.",
            "Show a misleading chart; students explain what {p} would fix.",
            "Students collect a small dataset from the class (e.g. travel time) and apply {p}.",
        ],
        'questions': [
            "What wrong decision could someone make if {p} was skipped?",
            "Which number or chart in the news could you check using {p}?",
            "How would you explain the result of {p} to a manager in one sentence?",
        ],
        'tips': [
            "Use data from the students' own lives; it keeps attention high.",
            "Do one example by hand before using Excel or Python.",
            "Show the same data as a good and a bad chart.",
        ],
    },
    'security': {
        'noun': 'security',
        'examples': [
            "A university login page: {p} decides whether an attacker can guess passwords.",
            "An online shop: {p} protects customers' card details.",
            "A company email system: {p} helps stop phishing messages from reaching staff.",
        ],
        'activities': [
            "In a safe practice lab, groups find where {p} is missing in a sample setup.",
            "Show a real (public) breach story; students identify how {p} could have prevented it.",
            "Students write a checklist for {p} and review a classmate's setup with it.",
        ],
        'questions': [
            "Which real breach do you know that involved {p}?",
            "How would a defender notice a problem with {p}?",
            "Why must we only test {p} on systems we have permission for?",
        ],
        'tips': [
            "Always state the legal and ethical rules before any hands-on demo.",
            "Use real breach stories from the news; students remember them.",
            "Pair every attack idea with its defence.",
        ],
    },
    'design': {
        'noun': 'design',
        'examples': [
            "A café menu: {p} decides which dishes customers notice first.",
            "A concert poster: {p} makes the date and venue readable from across the street.",
            "A mobile banking screen: {p} guides the eye to the 'Send money' button.",
        ],
        'activities': [
            "Students find two posters or ads; mark where {p} works and where it fails.",
            "In 10 minutes, sketch a simple poster that uses {p}; pin them up and compare.",
            "Redesign a cluttered flyer by fixing only {p}; show before and after.",
        ],
        'questions': [
            "Which brand or poster around you uses {p} really well?",
            "What would change in this design if we removed {p}?",
            "How does {p} change the message for a different audience?",
        ],
        'tips': [
            "Show a good and a bad example side by side; let students spot the difference first.",
            "Use real local posters, menus or packaging as examples.",
            "Ask students to critique before they create.",
        ],
    },
    'software_design': {
        'noun': 'software design',
        'examples': [
            "A booking system: {p} decides whether adding a new payment method breaks other features.",
            "A school management system: {p} keeps attendance, fees and results separate and easy to change.",
            "An online shop: {p} lets the team change the delivery rules without touching checkout.",
        ],
        'activities': [
            "Groups draw a simple class or component diagram that applies {p}.",
            "Show a messy design; students point out where {p} is broken and propose a fix.",
            "Role-play: one student is the 'client' changing a requirement; others check how {p} helps.",
        ],
        'questions': [
            "What would happen to this system in a year if {p} was ignored?",
            "Which trade-off does {p} bring?",
            "How would you explain {p} with a non-software example (a kitchen, a school)?",
        ],
        'tips': [
            "Draw the design before showing code.",
            "Use a system students know (their school or a shop).",
            "Change a requirement mid-lesson to show why the design matters.",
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
    'activities': [
        "In pairs, students explain {p} to each other in their own words, then share one example.",
        "Demonstrate {p} once, then students try it themselves and compare results.",
        "Students write one question about {p} and swap with a partner to answer.",
    ],
    'questions': [
        "Where have you seen {p} in your own life?",
        "What goes wrong when someone skips {p}?",
        "How would you teach {p} to a younger student?",
    ],
    'tips': [
        "Start with a real object or situation before the theory.",
        "Let students try first, then explain.",
        "Check understanding with one quick question before moving on.",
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
    """Built-in teaching text for one point of the lesson."""
    t = teaching_templates(ctx['course_title'])
    p = _lower_first(point)
    profile = ctx['profile']
    pick = lambda items: items[index % len(items)].format(p=p)  # noqa: E731
    return {
        'explanation': (
            f"{point} is a building block of {ctx['topic']}. Learn what it means, see it in a real "
            f"{t['noun']} example, then practise it yourself ({ctx['level']} level, "
            f"{profile['university']} standard)."
        ),
        'example': pick(t['examples']),
        'activity': pick(t['activities']),
        'question': pick(t['questions']),
        'teacher_tip': t['tips'][index % len(t['tips'])],
        'takeaway': f"Apply {p} on purpose, and check your result against it.",
    }


# ---------------------------------------------------------------------------
# AI (Gemini)
# ---------------------------------------------------------------------------

_FIELDS = ('explanation', 'example', 'activity', 'question', 'teacher_tip', 'takeaway')


def _valid_ai_answer(data, points):
    if not isinstance(data, dict) or not isinstance(data.get('points'), list):
        return None
    out = []
    for item in data['points'][:len(points)]:
        if not isinstance(item, dict):
            return None
        row = {k: str(item.get(k) or '').strip() for k in _FIELDS}
        if not all(row[k] for k in ('explanation', 'example', 'activity', 'question')) \
                or len(row['explanation']) < 40:
            return None
        out.append(row)
    if len(out) != len(points):
        return None
    case = data.get('case') if isinstance(data.get('case'), dict) else {}
    case = {k: str(case.get(k) or '').strip() for k in ('context', 'problem', 'solution', 'result')}
    return {'points': out, 'case': case if all(case.values()) else None}


def ai_teaching_content(ctx, points):
    """Gemini's teaching content for the lesson's points, or None."""
    from .ai_helpers import get_gemini_api_key
    api_key = get_gemini_api_key()
    if not api_key or not points:
        return None
    profile = ctx['profile']
    listed = "\n".join(f"{i}. {p}" for i, p in enumerate(points, start=1))
    prompt = f"""You are an experienced university teacher preparing slides that another teacher will use in class.
Course: "{ctx['course_title']}" — {ctx['level']} level, benchmarked to {profile['university']} ({profile['country']}).
Teaching style: {profile['approach']}
Today's topic: "{ctx['topic']}". Points to teach today:
{listed}

For EACH point, in the same order, write:
- explanation: 2-3 clear sentences a student can understand, specific to this point (no filler).
- example: one concrete, realistic example (a named everyday situation, product or workplace) showing the point.
- activity: one 5-10 minute classroom activity the teacher can run for this point.
- question: one discussion question to ask the class.
- teacher_tip: one practical tip for teaching this point.
- takeaway: one short sentence to remember.
Also write one real-world case about today's topic: context, problem, solution, result (one sentence each).
Use simple English. Stay strictly on this course's subject. Return ONLY JSON:
{{"points": [{{"explanation": "", "example": "", "activity": "", "question": "", "teacher_tip": "", "takeaway": ""}}],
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
        logger.warning("AI teaching content failed for %s: %s", ctx['topic'], exc)
        return None


_RUNNING = set()
_LOCK = threading.Lock()


def enrich_deck_with_ai(lesson_id):
    """Replaces the built-in teaching text of a saved deck with Gemini's (once per lesson)."""
    from .lecture_deck import apply_teaching_content, lesson_context
    from .models import DailyLesson
    from .ppt_service import _audio_path
    import os
    lesson = DailyLesson.objects.select_related('course_level__parent_course', 'generated_course').get(pk=lesson_id)
    pdata = lesson.presentation_data
    if not isinstance(pdata, dict) or pdata.get('teaching_source') != 'built-in':
        return False
    ctx = lesson_context(lesson)
    point_slides = [s for s in pdata.get('slides_list', []) if s.get('point')]
    answer = ai_teaching_content(ctx, [s['point'] for s in point_slides])
    if not answer:
        return False
    changed = apply_teaching_content(pdata, answer, ctx)
    pdata['teaching_source'] = 'ai'
    DailyLesson.objects.filter(pk=lesson.pk).update(presentation_data=pdata)
    for number in changed:  # their narration changed: drop the old audio
        try:
            os.remove(_audio_path(lesson.pk, number))
        except OSError:
            pass
    return True


def start_ai_enrichment(lesson):
    """Starts `enrich_deck_with_ai` in the background once per lesson (only with a Gemini key)."""
    from .ai_helpers import get_gemini_api_key
    pdata = lesson.presentation_data
    if not get_gemini_api_key() or not isinstance(pdata, dict) or pdata.get('teaching_source') != 'built-in':
        return False
    with _LOCK:
        if lesson.pk in _RUNNING:
            return False
        _RUNNING.add(lesson.pk)

    def run():
        try:
            enrich_deck_with_ai(lesson.pk)
        except Exception as exc:
            logger.warning("AI teaching content for lesson %s failed: %s", lesson.pk, exc)
        finally:
            with _LOCK:
                _RUNNING.discard(lesson.pk)
            close_old_connections()

    threading.Thread(target=run, daemon=True, name=f"alvix-teach-{lesson.pk}").start()
    return True
