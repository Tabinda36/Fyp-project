"""Lecture slides built from the lesson's own topic.

Each day lesson belongs to one topic of its course tier (`CourseLevel.content_topics`), and the
lesson text lists the points studied that day. The deck turns exactly those points into slides:

    cover -> roadmap -> one slide per point of the day -> whole-topic map -> workflow diagram
    -> code (only real code from the curriculum) -> real-world case -> mistakes & tips
    -> assignment -> quiz -> summary

Wording follows the subject area of the course (design, data, web, security, ...), so a Graphic
Design lesson never gets programming slides. Every slide that benefits from a picture gets one
(see `slide_visuals`). Admin (canonical) lessons and the students' copies build the same deck,
because they share title, content, topics and task.

The same subject-area wording also gives each day a topic-specific assignment and quiz
(`topic_assignment_and_quiz`), used by the deterministic lesson plan in `ai_services`.
"""
import html
import re

from .slide_visuals import attach_slide_images
from .tier_curriculum import course_domain, tier_profile

# Bump when the deck layout or wording changes: saved decks with an older version are rebuilt
# (decks made from an uploaded PowerPoint never are).
DECK_VERSION = 8
MIN_SLIDES = 10
# Placeholder material written by the backup curriculum builder (deep_curriculum_service).
TEMPLATE_CODE_TITLE = "Production Implementation Blueprint"
TEMPLATE_CASE_SCENARIO = "High-Throughput Enterprise Architecture"


_SOFTWARE_GUIDE = {
    'verb': 'Build',
    'deliverable': 'source code with a short README',
    'workflow': ['Understand the problem', 'Plan the solution', 'Implement it step by step',
                 'Test with normal and edge cases', 'Review and improve'],
    'rule': "Make it work correctly first, then make it clear, then make it fast.",
    'mistakes': [
        "Writing code before understanding the problem and its inputs.",
        "Testing only the happy path and never the edge cases.",
        "Copying a solution without being able to explain each line.",
    ],
    'tips': [
        "Work through a small example by hand before you write code.",
        "Test each step as soon as you write it instead of at the end.",
        "Name things clearly: readable code is easier to fix and to grade.",
    ],
    'case': ("A software team adding a new feature",
             "Bugs reached users because the team skipped {focus} while building the feature.",
             "The team applied {topic} properly: they planned, tested each step and reviewed the code.",
             "Fewer bugs reached users and later changes became faster and safer."),
}

DOMAIN_GUIDE = {
    'web': {
        'verb': 'Build',
        'deliverable': 'project files (HTML/CSS/JS or framework code) with a short README',
        'workflow': ['Define the page or feature', 'Structure the content', 'Style and lay it out',
                     'Add behaviour and data', 'Test in the browser and deploy'],
        'rule': "Build for the user first: correct content, accessible markup, then visual polish.",
        'mistakes': [
            "Ignoring how the page behaves on small screens.",
            "Mixing structure, style and behaviour so changes break other parts.",
            "Trusting user input without validating it on the server.",
        ],
        'tips': [
            "Use the browser developer tools to inspect and debug every change.",
            "Keep components small and reusable.",
            "Check accessibility (labels, contrast, keyboard use) as you go.",
        ],
        'case': ("An online shop's product page",
                 "Customers left the page because {focus} was handled poorly.",
                 "The developers rebuilt the page using {topic} correctly and tested it on real devices.",
                 "Pages loaded faster, worked on every screen size and sales improved."),
    },
    'mobile': {
        'verb': 'Build',
        'deliverable': 'app project files and screenshots from an emulator or phone',
        'workflow': ['Sketch the screens', 'Build the layout', 'Add navigation and state',
                     'Connect data or APIs', 'Test on devices and publish'],
        'rule': "Design for small screens, touch input and unreliable networks.",
        'mistakes': [
            "Testing only on one screen size or one device.",
            "Blocking the interface while data loads.",
            "Ignoring app permissions and the user's privacy.",
        ],
        'tips': [
            "Run the app on a real device early, not only in the emulator.",
            "Show loading and error states for every network call.",
            "Keep screens simple: one main task per screen.",
        ],
        'case': ("A food-delivery app",
                 "Users gave low ratings because {focus} did not work well on their phones.",
                 "The team reworked the app around {topic} and tested it on several devices.",
                 "Crashes dropped and the app's store rating went up."),
    },
    'ai': {
        'verb': 'Build',
        'deliverable': 'notebook or code with results and a short explanation',
        'workflow': ['Define the task', 'Prepare the data', 'Choose and train a model',
                     'Evaluate the results', 'Deploy and monitor'],
        'rule': "Good data and honest evaluation matter more than a bigger model.",
        'mistakes': [
            "Evaluating the model on the same data it was trained on.",
            "Ignoring bias and gaps in the training data.",
            "Trusting AI output without checking it.",
        ],
        'tips': [
            "Start with a simple baseline and improve step by step.",
            "Keep a separate test set and report clear metrics.",
            "Write down every experiment so results can be repeated.",
        ],
        'case': ("A customer-support team automating replies",
                 "The first assistant gave wrong answers because {focus} was skipped.",
                 "The team rebuilt it using {topic} and tested it on real questions before launch.",
                 "Answers became more accurate and staff spent less time on routine tickets."),
    },
    'data': {
        'verb': 'Analyse',
        'deliverable': 'notebook or spreadsheet with your results and a short summary',
        'workflow': ['Ask a clear question', 'Collect and clean the data', 'Explore and analyse',
                     'Visualise the findings', 'Report the insight'],
        'rule': "Clean data and a clear question come before any chart or model.",
        'mistakes': [
            "Analysing data before checking it for missing or wrong values.",
            "Drawing conclusions from a chart that hides the scale or sample size.",
            "Confusing correlation with cause.",
        ],
        'tips': [
            "Write the business question at the top of your work.",
            "Check every column's type, range and missing values first.",
            "Pick the simplest chart that answers the question.",
        ],
        'case': ("A retail chain reviewing its monthly sales",
                 "Managers made a wrong stock decision because {focus} was done badly.",
                 "Analysts redid the work using {topic} and presented one clear chart per question.",
                 "Stock-outs fell and decisions were based on reliable numbers."),
    },
    'security': {
        'verb': 'In a safe practice lab, demonstrate',
        'deliverable': 'short lab report with screenshots and your findings',
        'workflow': ['Define the scope and permission', 'Gather information', 'Identify weaknesses',
                     'Test safely in the lab', 'Report and recommend fixes'],
        'rule': "Only test systems you own or have written permission to test.",
        'mistakes': [
            "Testing a system without permission.",
            "Reporting a weakness without explaining its risk and fix.",
            "Relying on one security control instead of several layers.",
        ],
        'tips': [
            "Practise in isolated labs and virtual machines.",
            "Keep notes of every step so findings can be reproduced.",
            "Think like a defender: every finding needs a fix.",
        ],
        'case': ("A company's customer portal",
                 "Attackers found a weakness because {focus} had been overlooked.",
                 "The security team applied {topic}, fixed the weakness and added monitoring.",
                 "The weakness was closed and similar issues were caught early."),
    },
    'design': {
        'verb': 'Design',
        'deliverable': 'design file (PNG or PDF) with short notes on your choices',
        'workflow': ['Understand the brief and audience', 'Research and gather references',
                     'Sketch ideas', 'Create the design', 'Get feedback and refine'],
        'rule': "Every design choice should serve the message and the audience.",
        'mistakes': [
            "Using too many fonts and colours in one design.",
            "Ignoring alignment, spacing and visual hierarchy.",
            "Designing without checking the brief or the audience.",
        ],
        'tips': [
            "Start with rough sketches before opening design software.",
            "Use a grid and consistent spacing.",
            "Look at your design small and from a distance to test readability.",
        ],
        'case': ("A local café's rebrand",
                 "The old menu and posters confused customers because {focus} was ignored.",
                 "The designer rebuilt the brand materials using {topic}.",
                 "Customers found items faster and the brand looked consistent everywhere."),
    },
    'software_design': {
        'verb': 'Design',
        'deliverable': 'design document with diagrams (and code where needed)',
        'workflow': ['Gather requirements', 'Identify components', 'Define interfaces',
                     'Model with diagrams', 'Review trade-offs'],
        'rule': "Design for change: keep parts small, focused and loosely connected.",
        'mistakes': [
            "Designing everything up front without checking the requirements.",
            "Creating classes that do too many things.",
            "Choosing a pattern because it is popular, not because it fits.",
        ],
        'tips': [
            "Draw the design before writing code.",
            "Explain each trade-off you make in one sentence.",
            "Review your design with someone else.",
        ],
        'case': ("A growing booking system",
                 "Every change broke other features because {focus} was missing from the design.",
                 "The architects redesigned the system around {topic} with clear components.",
                 "New features shipped faster with fewer regressions."),
    },
    'cs': _SOFTWARE_GUIDE,
}

GENERAL_GUIDE = {
    'verb': 'Prepare',
    'deliverable': 'one page of written notes or a short practical report',
    'workflow': ['Learn the idea', 'See an example', 'Practise it', 'Check your result',
                 'Reflect and improve'],
    'rule': "Understand the idea, practise it, then explain it in your own words.",
    'mistakes': [
        "Memorising words without understanding the idea.",
        "Skipping practice and only reading.",
        "Not checking your result against the lesson.",
    ],
    'tips': [
        "Explain each point to a friend in simple words.",
        "Practise with a small real example.",
        "Write down one question you still have and look for the answer.",
    ],
    'case': ("A beginner learning this subject",
             "Early attempts went wrong because {focus} was rushed.",
             "Following {topic} step by step fixed the problem.",
             "Results became consistent and the learner gained confidence."),
}


def subject_guide(course_title):
    from .ai_services import is_software_course
    domain = course_domain(course_title)
    if domain in DOMAIN_GUIDE:
        return DOMAIN_GUIDE[domain]
    return _SOFTWARE_GUIDE if is_software_course(course_title) else GENERAL_GUIDE


# ---------------------------------------------------------------------------
# Day focus, assignment and quiz (used by the lesson plan)
# ---------------------------------------------------------------------------

def day_focus(bullets, part, parts):
    """The points a day studies when one topic spans `parts` days (part is 0-based)."""
    bullets = list(bullets or [])
    if not bullets:
        return []
    if parts <= 1:
        return bullets
    size = max(2, -(-len(bullets) // parts))
    start = (part * len(bullets)) // parts
    return [bullets[(start + i) % len(bullets)] for i in range(min(size, len(bullets)))]


def plan_lectures(content_topics, total_days):
    """[(topic, lecture title)] for each day: every day is a different lecture. The lectures are the
    topics' study points in order; when there are more points than days, they are picked evenly so
    every topic is still taught. With fewer points than days, the last days review the topics."""
    pairs = [(t, str(b)) for t in content_topics for b in t.get('bullets') or []]
    if not pairs:
        pairs = [(t, t['title']) for t in content_topics]
    if len(pairs) >= total_days:
        return [pairs[(i * len(pairs)) // total_days] for i in range(total_days)]
    extra = [(t, f"Review and practice: {t['title']}") for t in content_topics]
    out = pairs + extra
    while len(out) < total_days:
        out += [(t, f"Project work: {t['title']}") for t in content_topics]
    return out[:total_days]


def _cover_points(focus, lecture):
    """The cover's "Today we learn" chips: short, without repeating the lecture's name."""
    if focus == lecture_aspects(lecture):
        return ["The idea", "How it works", "In practice"]
    return list(focus[:3])


def lecture_aspects(lecture):
    """The three parts every lecture teaches about its subject (Gemini later gives each part a
    specific heading and content)."""
    return [f"Understanding {lecture}", f"{lecture}: how it works", f"{lecture} in practice"]


def _options(correct, wrong, seed):
    """Four options with the correct one at a position that varies by day."""
    wrong = [w for w in wrong if w != correct][:3]
    pos = seed % (len(wrong) + 1)
    return wrong[:pos] + [correct] + wrong[pos:], pos


def topic_assignment_and_quiz(course_title, level_name, day, topic_title, focus, other_points):
    """Assignment text and a 3-question quiz about the day's own points."""
    guide = subject_guide(course_title)
    focus = list(focus) or [topic_title]
    first = focus[0]
    points = "; ".join(focus)
    assignment = (
        f"Day {day} Assignment: {topic_title} ({level_name} level)\n"
        f"1. {guide['verb']} a small practice piece for {course_title} that uses: {points}.\n"
        f"2. Explain in 3-5 sentences how you applied '{first}' and why it matters.\n"
        f"3. Name one common mistake you avoided and how you checked your work.\n"
        f"4. Submit your {guide['deliverable']}."
    )

    # Wrong answers come from other lessons of the same course, so they look plausible.
    others = list(dict.fromkeys(p for p in other_points if p not in focus))
    fallback = ["A point from a different course", "Only the lesson heading", "Nothing practical"]

    def wrong_answers(start):
        chosen = [others[(start + i) % len(others)] for i in range(min(3, len(others)))] if others else []
        return chosen + fallback[:3 - len(chosen)]

    quiz = []
    options, answer = _options(first, wrong_answers(day), day)
    quiz.append({
        'question': f"Which of these is studied in today's lesson on '{topic_title}'?",
        'options': options, 'correct_answer': answer,
        'explanation': f"Today's lesson covers '{first}'. The other options belong to other lessons of {course_title}.",
    })
    second = focus[1] if len(focus) > 1 else first
    options, answer = _options(second, wrong_answers(day + 3), day + 1)
    quiz.append({
        'question': f"Which point of '{topic_title}' will you practise in the Day {day} assignment?",
        'options': options, 'correct_answer': answer,
        'explanation': f"The assignment asks you to apply '{second}' in a small practice piece for {course_title}.",
    })
    options, answer = _options(
        f"Apply it in a small practice piece and explain each step",
        ["Memorise the heading without trying it", "Copy a finished solution without checking it",
         "Skip it and move to the next topic"], day + 2)
    quiz.append({
        'question': f"What is the best way to show you understand '{first}'?",
        'options': options, 'correct_answer': answer,
        'explanation': "Applying a point to your own example and explaining it shows real understanding.",
    })
    return assignment, quiz


# ---------------------------------------------------------------------------
# Deck
# ---------------------------------------------------------------------------

def lesson_topic_name(title):
    """'Day 3: Colour Theory - Part 2 of 3' -> 'Colour Theory'."""
    raw = str(title or '').strip()
    topic = re.sub(r'^\s*Day\s*\d+\s*[:\-–]\s*', '', raw, flags=re.I)
    topic = re.sub(r'\s*[-–]\s*(In-Depth Study|Part\s+\d+\s+of\s+\d+)\s*$', '', topic, flags=re.I)
    return topic.strip(' :-') or raw


def _plain(text):
    return html.unescape(re.sub(r'<[^>]+>', ' ', str(text or ''))).strip()


def _focus_from_content(content):
    """The day's points: the list items of the lesson text."""
    items = re.findall(r'<li[^>]*>(.*?)</li>', content or '', flags=re.I | re.S)
    return [re.sub(r'\s+', ' ', _plain(i)) for i in items if _plain(i)]


def _overview_from_content(content):
    for para in re.findall(r'<p[^>]*>(.*?)</p>', content or '', flags=re.I | re.S):
        text = re.sub(r'\s+', ' ', _plain(para))
        if len(text) > 40 and not text.lower().startswith('topic:'):
            return text
    return ''


def lesson_context(lesson):
    """Everything the deck needs about one day lesson (admin or student copy)."""
    level = lesson.course_level
    gen = lesson.generated_course
    course = None
    if level is not None and level.parent_course_id:
        course = level.parent_course
    elif gen is not None:
        course = gen.admin_course
    course_title = (course.title.strip() if course else '') or 'this course'
    level_name = (level.level if level is not None else '') or (gen.level if gen else '') or 'Beginner'
    topics = list((level.content_topics if level is not None else None) or
                  (gen.content_topics if gen is not None else None) or [])

    topic_name = lesson_topic_name(lesson.title)
    # The larger topic this lecture belongs to ("Topic: ..." in the lesson text).
    named = re.search(r'Topic:\s*([^<\n]+)', lesson.content or '')
    main_name = html.unescape(named.group(1)).strip() if named else topic_name
    topic = next((t for t in topics if str(t.get('title', '')).strip().lower() == main_name.lower()), None)
    if topic is None:
        topic = next((t for t in topics if str(t.get('title', '')).strip().lower() == topic_name.lower()), None)
    if topic is None:
        topic = next((t for t in topics if str(t.get('title', '')).strip().lower() in topic_name.lower()
                      and t.get('title')), None)
    topic_points = [str(b) for b in (topic or {}).get('bullets', [])]
    focus = _focus_from_content(lesson.content) or topic_points[:3] or [topic_name]

    next_topic = None
    if topic is not None and topic in topics:
        idx = topics.index(topic)
        if idx + 1 < len(topics):
            next_topic = topics[idx + 1].get('title')

    return {
        'main_topic': (topic or {}).get('title') or topic_name,
        'course': course,
        'course_title': course_title,
        'level': level_name,
        'profile': tier_profile(level_name),
        'day': lesson.day_number or 1,
        'topic': topic_name,
        'topic_points': topic_points or focus,
        'focus': focus,
        'overview': _overview_from_content(lesson.content),
        'next_topic': next_topic,
        'guide': subject_guide(course_title),
    }


def _code_examples(lesson, course_title=''):
    """Real code for programming courses only (a design or general course gets none)."""
    from .ai_services import is_software_course
    if not is_software_course(course_title):
        return []
    examples = []
    academic = getattr(lesson, 'academic_lesson', None)
    for c in (getattr(academic, 'code_examples', None) or []):
        # The backup curriculum's placeholder code ("Production Implementation Blueprint") teaches
        # nothing; only real examples (e.g. from a Gemini curriculum) become slides.
        if isinstance(c, dict) and str(c.get('code', '')).strip()                 and not str(c.get('title', '')).startswith(TEMPLATE_CODE_TITLE):
            examples.append(c)
    if not examples:
        for idx, block in enumerate(re.findall(r'<pre[^>]*>(.*?)</pre>', lesson.content or '',
                                               flags=re.I | re.S), start=1):
            code = _plain(block)
            if len(code) > 20:
                examples.append({'title': f"Example {idx}", 'code': code[:1200]})
    return examples[:2]


def _use_cases(lesson):
    academic = getattr(lesson, 'academic_lesson', None)
    return [u for u in (getattr(academic, 'use_cases', None) or []) if isinstance(u, dict)
            and not str(u.get('scenario', '')).startswith(TEMPLATE_CASE_SCENARIO)][:1]


def _task(lesson):
    try:
        return lesson.task
    except Exception:
        return None


def _explained_points(point_slides):
    """[{point, detail}] for the "Important points" slide: each part of the lecture with a short
    explanation (and its key ideas, once Gemini has written them)."""
    out = []
    for slide in point_slides:
        t = slide.get('teaching') or {}
        detail = str(t.get('explanation') or '').strip()
        ideas = [str(i).strip() for i in t.get('key_ideas') or [] if str(i).strip()]
        if ideas:
            detail = f"{detail} Key ideas: {'; '.join(ideas)}."
        out.append({'point': slide.get('title') or slide.get('point'), 'detail': detail})
    return out


def _visible_points(slide):
    """The list the slide player shows for slide types whose content lives in other fields."""
    kind = slide.get('type')
    if kind == 'case_study':
        return [f"Context: {slide['company_context']}", f"Problem: {slide['problem_statement']}",
                f"Solution: {slide['solution_architecture']}", f"Result: {slide['key_metric_impact']}"]
    if kind == 'tips_and_pitfalls':
        return ([f"Mistake: {m}" for m in slide['common_mistakes']]
                + [f"Good habit: {t}" for t in slide['pro_tips']])
    if kind == 'assignment':
        return list(slide['assignment_tasks']) + [slide['next_day_preview']]
    if kind == 'verification':
        return list(slide['checklist']) + [slide['next_milestone']]
    if kind == 'overview':
        return list(slide['learning_objectives']) + [f"Rule of thumb: {slide['teacher_core_rule']}"]
    if slide.get('explained_points'):
        return [f"{p['point']}: {p['detail']}" for p in slide['explained_points']]
    if kind == 'architecture':
        return list(slide['architecture_layers'])
    return []


def _point_narration(slide):
    t = slide['teaching']
    ideas = " ".join(_sentence(i) for i in t.get('key_ideas') or [])
    return (f"{slide['point']}. {t['explanation']} {ideas} For example: {t['example']} "
            f"{t.get('why_it_matters', '')} Remember: {t['takeaway']}").replace('  ', ' ')


def _set_point_teaching(slide, content):
    """Puts one point's teaching content on its slide (shown on the slide, in the explanation
    panel and in the PowerPoint speaker notes)."""
    content.setdefault('key_ideas', [])
    content.setdefault('why_it_matters', '')
    slide['teaching'] = content
    slide['key_points'] = ([content['explanation']] + list(content['key_ideas'])
                           + [f"Example: {content['example']}"]
                           + ([f"Why it matters: {content['why_it_matters']}"] if content['why_it_matters'] else []))
    slide['speaker_notes'] = _point_narration(slide)
    slide['concept_explanation'] = content['explanation']
    slide['real_world_example'] = content['example']
    slide['key_takeaway'] = content['takeaway']


def _set_explanation_panel(slide, guide):
    """Fills the 'Slide Explanation' panel fields for slides that have no point content."""
    if slide.get('concept_explanation'):
        return
    points = slide.get('key_points') or []
    slide['concept_explanation'] = slide.get('teacher_briefing') or " ".join(str(p) for p in points[:4])
    if slide.get('type') == 'case_study':
        slide['real_world_example'] = f"{slide['company_context']}: {slide['problem_statement']} {slide['solution_architecture']}"
    else:
        slide['real_world_example'] = guide['case'][0] + "."
    slide['key_takeaway'] = slide.get('teacher_core_rule') or guide['rule']


def apply_teaching_content(pdata, answer, ctx=None):
    """Writes AI teaching content onto a saved deck. Returns the numbers of the slides changed."""
    changed = []
    point_slides = [s for s in pdata.get('slides_list', []) if s.get('point')]
    for slide, content in zip(point_slides, answer['points']):
        if str(content.get('heading') or '').strip():
            slide['title'] = str(content['heading']).strip()[:90]  # a specific heading for this part
        _set_point_teaching(slide, content)
        slide['narration'] = slide['teacher_narration'] = slide['speaker_notes']
        changed.append(slide.get('slide_number'))
    for slide in pdata.get('slides_list', []):
        if slide.get('explained_points') is not None:
            slide['explained_points'] = _explained_points(point_slides)
            slide['key_points'] = _visible_points(slide)
            changed.append(slide.get('slide_number'))
    cover = next((s for s in pdata.get('slides_list', []) if s.get('type') == 'cover'), None)
    if cover and point_slides:
        cover['key_points'] = [s['title'] for s in point_slides][:4]  # "Today we learn": the real headings
        changed.append(cover.get('slide_number'))
    case = answer.get('case')
    if case:
        for slide in pdata.get('slides_list', []):
            if slide.get('type') == 'case_study':
                slide.update({
                    'title': f"Real-world use: {case['context'][:60]}",
                    'company_context': case['context'], 'problem_statement': case['problem'],
                    'solution_architecture': case['solution'], 'key_metric_impact': case['result'],
                })
                slide['key_points'] = _visible_points(slide)
                slide['real_world_example'] = f"{case['context']}: {case['problem']} {case['solution']}"
                slide['narration'] = slide['teacher_narration'] = " ".join(slide['key_points'])
                changed.append(slide.get('slide_number'))
                break
    if ctx is not None:
        changed_slides = [s for s in pdata.get('slides_list', []) if s.get('slide_number') in changed]
        attach_lecture_narration(changed_slides, ctx)
    return changed


def build_topic_deck(lesson, base_data=None):
    """The lecture deck for one day lesson. Returns a presentation dict with `slides_list`."""
    ctx = lesson_context(lesson)
    guide, profile = ctx['guide'], ctx['profile']
    topic, course_title, day = ctx['topic'], ctx['course_title'], ctx['day']
    focus = ctx['focus']
    slides = []

    slides.append({
        'type': 'cover',
        'badge': f"DAY {day} • {ctx['level'].upper()} TIER",
        'title': topic,
        'course_name': course_title,
        'subtitle': f"{profile['university']} ({profile['country']}) benchmark • {profile['overview_focus']}",
        'key_points': _cover_points(focus, topic),
    })

    slides.append({
        'type': 'overview',
        'badge': f"DAY {day} ROADMAP",
        'title': "What you will learn today",
        'teacher_briefing': ctx['overview'] or (
            f"Today we study {topic} in {course_title}, following {profile['university']}'s approach."),
        'teacher_core_rule': guide['rule'],
        'learning_objectives': [f"Explain and apply: {p}" for p in focus] + [
            f"Complete the Day {day} assignment and quiz on {topic}"],
    })

    # First lecture of the tier: the practical tools of the subject.
    from .subject_tools import subject_tools
    tools = subject_tools(course_title, ctx['level']) if day == 1 else []
    if tools:
        slides.append({
            'type': 'tools',
            'badge': "TOOLS FOR PRACTICALS",
            'title': f"Tools you will use in {course_title}",
            'tools': tools,
            'key_points': [f"{t['name']}: {t['use']} ({t['price']})" for t in tools],
            'image_query': tools[0]['name'],
        })

    from .teaching_content import fallback_point_content
    for idx, point in enumerate(focus, start=1):
        slide = {
            'type': 'academic',
            'badge': f"KEY POINT {idx} OF {len(focus)}",
            'title': point,
            'point': point,
            'watch_out': guide['mistakes'][(idx - 1) % len(guide['mistakes'])],
        }
        _set_point_teaching(slide, fallback_point_content(point, idx - 1, ctx))
        slides.append(slide)

    today = [topic] if ctx['main_topic'] != topic else list(focus)
    others = [p for p in ctx['topic_points'] if p not in today and p not in focus]
    if others:
        slides.append({
            'type': 'academic',
            'badge': "TOPIC MAP",
            'title': f"Where today's lecture fits: {ctx['main_topic']}",
            'key_points': [f"Today: {p}" for p in today] + [f"Also in this topic: {p}" for p in others],
            'today_points': today,
            'other_points': list(others),
            'speaker_notes': (f"Here is the whole topic of {topic}. Today we focus on {'; '.join(focus)}. "
                              f"The other points are covered in the other lessons of this topic."),
        })

    steps = guide['workflow']
    slides.append({
        'type': 'architecture',
        'badge': "WORKFLOW",
        'title': f"How to work through {topic}",
        'architecture_layers': list(steps),
        'data_flow': " → ".join(steps),
        'visual_steps': steps,
        'key_invariants': [guide['rule']],
    })

    for idx, example in enumerate(_code_examples(lesson, course_title), start=1):
        slides.append({
            'type': 'code',
            'badge': f"CODE EXAMPLE {idx}",
            'title': str(example.get('title') or f"{topic}: example {idx}"),
            'code_title': str(example.get('filename') or 'example'),
            'code_snippet': str(example['code'])[:1000],
            'teacher_observations': [str(example.get('explanation') or f"How this code applies {topic}.")],
        })

    focus_text = focus[0].lower()
    cases = _use_cases(lesson)
    if cases:
        case = cases[0]
        slides.append({
            'type': 'case_study',
            'badge': "REAL-WORLD CASE",
            'title': f"Real-world use: {str(case.get('scenario') or topic)[:60]}",
            'company_context': str(case.get('scenario') or topic),
            'problem_statement': str(case.get('problem') or case.get('challenge') or
                                     guide['case'][1].format(topic=topic, focus=focus_text)),
            'solution_architecture': str(case.get('solution') or
                                         guide['case'][2].format(topic=topic, focus=focus_text)),
            'key_metric_impact': str(case.get('impact') or guide['case'][3]),
        })
    else:
        context, problem, solution, impact = guide['case']
        slides.append({
            'type': 'case_study',
            'badge': "REAL-WORLD CASE",
            'title': f"Real-world use: {context}",
            'company_context': context,
            'problem_statement': problem.format(topic=topic, focus=focus_text),
            'solution_architecture': solution.format(topic=topic, focus=focus_text),
            'key_metric_impact': impact,
        })

    slides.append({
        'type': 'tips_and_pitfalls',
        'badge': "MISTAKES & TIPS",
        'title': f"Common mistakes and good habits in {topic}",
        'common_mistakes': list(guide['mistakes']),
        'pro_tips': list(guide['tips']),
    })

    # Assignment and quiz are separate options of the course, not lecture slides. Instead, the
    # lecture ends with its important points, each explained briefly.
    slides.append({
        'type': 'academic',
        'badge': "IMPORTANT POINTS",
        'title': f"Important points of {topic}",
        'explained_points': _explained_points([s for s in slides if s.get('point')]),
    })

    slides.append({
        'type': 'verification',
        'badge': "SUMMARY",
        'title': "Summary and next steps",
        'checklist': [f"I can explain: {p}" for p in focus] + [f"I know the workflow: {' → '.join(steps[:3])} …"],
        'next_milestone': f"Next topic: {ctx['next_topic']}" if ctx['next_topic'] else (
            f"Day {day + 1} of {course_title}"),
    })

    while len(slides) < MIN_SLIDES:
        point = ctx['topic_points'][len(slides) % len(ctx['topic_points'])]
        slides.insert(-4, {
            'type': 'academic',
            'badge': "REVIEW",
            'title': f"Review: {point}",
            'key_points': [f"Recall: {point}.", f"Link it to today's topic, {topic}.",
                           f"Give one example from {course_title}."],
        })

    for slide in slides:
        if not slide.get('key_points'):
            slide['key_points'] = _visible_points(slide)
        slide['layout'] = 'teaching'
        _set_explanation_panel(slide, guide)
    attach_slide_images(slides, topic, course_title, ctx['course'])
    for number, slide in enumerate(slides, start=1):
        slide['slide_number'] = number
    attach_lecture_narration(slides, ctx)

    data = dict(base_data or {})
    data.update({
        'slides_list': slides,
        'total_slides_count': len(slides),
        'deck_version': DECK_VERSION,
        'teaching_source': 'built-in',
        'narration_source': 'slides',
        'lesson_title': lesson.title,
        'course_title': course_title,
    })
    return data


def deck_is_current(pdata):
    """True when a saved deck can be shown as it is (uploaded PowerPoints always can)."""
    if not isinstance(pdata, dict) or not pdata.get('slides_list'):
        return False
    return pdata.get('source') == 'uploaded_ppt' or pdata.get('deck_version', 0) >= DECK_VERSION


def stale_deck(pdata):
    """True for a saved generated deck from before the current layout (to be rebuilt)."""
    return bool(isinstance(pdata, dict) and (pdata.get('slides_list') or pdata.get('slides'))
                and not deck_is_current(pdata))


def canonical_lesson_for(lesson):
    """The admin's lesson for a student's copy (same tier and day), else None."""
    if not lesson.generated_course_id or not lesson.course_level_id:
        return None
    return type(lesson).objects.filter(
        course_level_id=lesson.course_level_id, day_number=lesson.day_number,
        generated_course__isnull=True).order_by('id').first()


def forget_deck(lesson):
    """Drops a lesson's saved deck and its narration audio so the next view builds a fresh one.
    Uploaded PowerPoints are kept."""
    from .ppt_service import _clear_audio
    if isinstance(lesson.presentation_data, dict) and lesson.presentation_data.get('source') == 'uploaded_ppt':
        return
    lesson.presentation_data = None
    if lesson.pk:
        type(lesson).objects.filter(pk=lesson.pk).update(presentation_data=None)
        _clear_audio(lesson.pk)


def plain_narration(slide, course_title):
    """Spoken text for one slide, read from the slide's own content (no software wording)."""
    parts = [f"{slide.get('title', '')}."]
    kind = slide.get('type')
    if kind == 'cover':
        parts.append(f"Welcome to today's {course_title} lesson. {slide.get('subtitle', '')}.")
    if slide.get('teacher_briefing'):
        parts.append(slide['teacher_briefing'])
    for key in ('learning_objectives', 'key_points', 'architecture_layers', 'common_mistakes', 'pro_tips',
                'assignment_tasks', 'checklist'):
        for item in slide.get(key) or []:
            parts.append(str(item).rstrip('.') + '.')
    for key in ('teacher_core_rule', 'company_context', 'problem_statement', 'solution_architecture',
                'key_metric_impact', 'next_milestone', 'next_day_preview'):
        if slide.get(key):
            parts.append(str(slide[key]).rstrip('.') + '.')
    if kind == 'quiz':
        parts.append("Answer these questions in the quiz after the lecture.")
    return " ".join(p for p in parts if p.strip(' .'))


# ---------------------------------------------------------------------------
# Lecture narration that follows the slide (and drives Inara's whiteboard pen)
# ---------------------------------------------------------------------------

_NUMBER_WORDS = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight']


def _nth(i):
    return _NUMBER_WORDS[i] if i < len(_NUMBER_WORDS) else str(i + 1)


def _sentence(text):
    text = str(text or '').strip()
    return text if not text or text[-1] in '.!?' else text + '.'


def lecture_segments(slide, ctx):
    """Inara's narration for one slide, split into parts. Each part names the slide element it
    talks about (`target`), so the player can underline or circle that element while she speaks.
    Every word comes from what is on the slide."""
    kind = slide.get('type')
    segs = []

    def say(target, text):
        if str(text or '').strip():
            segs.append({'target': target, 'text': _sentence(text)})

    if kind == 'cover':
        say('title', f"Welcome to day {ctx['day']} of {ctx['course_title']}. Today's topic is {slide['title']}")
        say('subtitle', f"This is a {ctx['level']} lesson, taught to the {ctx['profile']['university']} standard, "
                        f"with a focus on {ctx['profile']['overview_focus']}")
        for i, p in enumerate(slide.get('key_points') or []):
            say(f'chip-{i}', f"{'Today we will learn' if i == 0 else 'We will also learn'} {p}")
        say('image', "Let's begin")
    elif kind == 'overview':
        say('briefing', slide.get('teacher_briefing'))
        for i, p in enumerate(slide.get('learning_objectives') or []):
            say(f'obj-{i}', f"Objective {_nth(i)}: {p}")
        say('rule', f"And our rule of thumb for today: {slide.get('teacher_core_rule')}")
    elif kind == 'tools':
        say('title', f"Before we start, let's meet the tools we will use in the practicals of {ctx['course_title']}")
        for i, tool in enumerate(slide.get('tools') or []):
            price = {'Free': 'It is free', 'Free plan': 'It has a free plan',
                     'Paid': 'It is a paid tool'}.get(tool.get('price'), '')
            say(f'tool-{i}', f"{tool['name']}: {tool['use']}. {price}")
        say('title', "Install them step by step; we will use them throughout this course")
    elif kind == 'academic' and slide.get('teaching'):
        t = slide['teaching']
        say('title', f"Let's look at {slide.get('title') or slide['point']}")
        say('explanation', t['explanation'])
        for i, idea in enumerate(t.get('key_ideas') or []):
            say(f'idea-{i}', f"{'Note this down' if i == 0 else 'Also note'}: {idea}")
        if slide.get('image_url'):
            say('image', f"Look at this picture: {slide.get('image_alt') or slide['point']}")
        say('example', f"Here is an example. {t['example']}")
        say('why', t.get('why_it_matters'))
        say('watch', f"Be careful: {slide.get('watch_out')}" if slide.get('watch_out') else '')
        say('takeaway', f"Remember: {t['takeaway']}")
    elif slide.get('explained_points'):
        say('title', f"Let us go through the important points of {ctx['topic']} once more")
        for i, item in enumerate(slide['explained_points']):
            say(f'kp-{i}', f"{'First' if i == 0 else 'Next'}, {item['point']}. {item['detail']}")
    elif kind == 'academic' and (slide.get('today_points') or slide.get('other_points')):
        say('title', f"Today's lecture is part of a bigger topic: {ctx.get('main_topic') or ctx['topic']}")
        for i, p in enumerate(slide.get('today_points') or []):
            say(f'today-{i}', f"Today we covered {p}")
        if slide.get('other_points'):
            say('others', "In the other lessons of this topic we will study "
                          + "; ".join(slide['other_points']))
    elif slide.get('visual_steps'):
        say('title', f"How do we work through {ctx['topic']}? Step by step")
        for i, s in enumerate(slide['visual_steps']):
            say(f'step-{i}', f"Step {_nth(i)}: {s}")
        say('rule', f"Remember: {(slide.get('key_invariants') or [''])[0]}")
    elif kind == 'case_study':
        say('title', "Let's see this in the real world")
        say('case-context', f"The situation: {slide.get('company_context')}")
        say('case-problem', f"The problem: {slide.get('problem_statement')}")
        say('case-solution', f"What they did: {slide.get('solution_architecture')}")
        say('case-result', f"The result: {slide.get('key_metric_impact')}")
    elif kind == 'tips_and_pitfalls':
        say('title', "Now, common mistakes and good habits")
        for i, m in enumerate(slide.get('common_mistakes') or []):
            say(f'mistake-{i}', f"A common mistake: {m}")
        for i, h in enumerate(slide.get('pro_tips') or []):
            say(f'habit-{i}', f"A good habit: {h}")
    elif kind == 'code':
        say('title', f"Let's read this code: {slide['title']}")
        say('code', "Go through it line by line")
        say('notice', " ".join(slide.get('teacher_observations') or []))
    elif kind == 'assignment':
        say('title', "Here is your assignment for today")
        for i, task in enumerate(slide.get('assignment_tasks') or []):
            say(f'task-{i}', f"Task {_nth(i)}: {task}")
        say('checks', "Before you submit, check every item on this list")
        say('next', slide.get('next_day_preview'))
    elif kind == 'quiz':
        say('title', "Time for a quick check. Think about each answer before you look")
        for i, q in enumerate(slide.get('questions') or []):
            if isinstance(q, dict):
                say(f'q-{i}', f"Question {_nth(i)}: {q.get('question', '')}")
    elif kind == 'verification':
        say('title', "Let's sum up")
        for i, c in enumerate(slide.get('checklist') or []):
            say(f'check-{i}', c)
        say('next', f"{slide.get('next_milestone')}. Well done today")
    else:
        say('title', slide.get('title'))
        for i, p in enumerate(slide.get('key_points') or []):
            say(f'item-{i}', p)
    return segs


# Built-in narration is at least this long per slide, so a lecture runs over 20 minutes even
# before (or without) Gemini's script: 12 slides x 250 words at ~138 spoken words a minute.
BUILTIN_MIN_WORDS = 250


def _words(segs):
    return sum(len(s['text'].split()) for s in segs)


def _elaborate(slide, ctx, segs):
    """Turns the slide's short parts into teaching: each part is explained further from the
    slide's own content, then the slide is recapped, until it is at least BUILTIN_MIN_WORDS."""
    from .teaching_content import teaching_templates
    noun = teaching_templates(ctx['course_title'])['noun']
    profile = ctx['profile']
    title = slide.get('title') or ctx['topic']
    t = slide.get('teaching') or {}
    point = slide.get('point') or title
    extra = {
        'title': (f"This part of today's lecture belongs to {ctx.get('main_topic') or ctx['topic']}, one of the key "
                  f"topics of {ctx['course_title']}. At {ctx['level']} level, following the {profile['university']} "
                  f"standard, we focus on {profile['overview_focus']}. So, as you listen, look for three things: "
                  f"the main idea, the reason it matters, and where you would use it."),
        'explanation': (f"Let me put this in simple words. When you meet {point} in real {noun}, ask yourself three "
                        f"questions: what is it, why does it exist, and what goes wrong without it? If you can answer "
                        f"those three questions in your own words, you have understood this part."),
        'example': (f"Look at this example carefully. It shows {point} in a situation you can picture. Ask yourself "
                    f"what would happen if this were done badly here: the result would be confusing, slow or wrong. "
                    f"That is exactly why professionals in {noun} pay attention to it."),
        'why': (f"Remember that employers and clients judge your {noun} work by its results. Getting this right is "
                f"one of the habits that separates careful professionals from beginners."),
        'takeaway': (f"If you remember only one thing from this slide, remember this sentence. Write it in your "
                     f"notebook now, in your own words, next to today's date."),
        'image': ("Pictures like this help you remember the idea: connect what you see with what we just "
                  "explained, and try to describe the picture using today's words."),
        'briefing': (f"By the end of this lecture you should be able to explain today's subject to a classmate, "
                     f"give a real example, and use it in a small practice piece for {ctx['course_title']}."),
        'rule': ("Keep this rule in mind for the whole lecture; we will come back to it in the examples and in the "
                 "assignment."),
    }
    for seg in segs:
        target = seg['target']
        key = target if target in extra else target.split('-')[0]
        if key in ('idea',):
            seg['text'] += (" This is worth writing down, because you will use it again in the practice task "
                            "and in the quiz.")
        elif key in ('step',):
            seg['text'] += (" Do not skip this step: each step prepares the next one, and in real projects this "
                            "is exactly where beginners lose time.")
        elif key in ('tool',):
            seg['text'] += (" Download it only from its official website, install it before the next lecture, "
                            "and open it once so that you are ready for the practicals.")
        elif key in ('mistake',):
            seg['text'] += (" Why is this a problem? Because it hides errors until late, when they cost much more "
                            "to find and fix.")
        elif key in ('habit',):
            seg['text'] += (" Make this a habit from today; small habits like this make your work reliable.")
        elif key in ('task',):
            seg['text'] += (" Read this task twice before you start, and plan your answer in a few lines first.")
        elif key in ('q',):
            seg['text'] += (" Read every option carefully and rule out the ones you are sure are wrong; do not "
                            "look at the answer until you have chosen.")
        elif key in ('kp',):
            seg['text'] += (" Make sure you can explain this point in your own words and give one example of it.")
        elif key in ('check', 'obj', 'today', 'chip'):
            seg['text'] += " Make sure you can explain this in your own words."
        elif key in extra and extra[key] not in seg['text']:
            seg['text'] += " " + extra[key]
            extra[key] = ''  # once per slide
    recap = [p for p in (slide.get('key_points') or []) if str(p).strip()][:4]
    closing = []
    if recap:
        closing.append("Let us quickly recap this slide. " + " ".join(_sentence(p) for p in recap))
    closing += [
        f"Take a moment now. Pause the lecture if you need to, and say the main idea of {title} aloud in one or two "
        f"sentences. Saying it aloud is one of the fastest ways to check whether you have really understood it.",
        f"If any part of this slide is not clear yet, note your question down. Asking good questions is part of "
        f"learning {ctx['course_title']}, and your question will help you in the practice task.",
        f"Think about how this connects to {ctx.get('main_topic') or ctx['topic']} as a whole, and to what we "
        f"studied before. Knowledge sticks when it is connected, not when it is memorised in pieces.",
        f"Finally, imagine you had to teach this slide to a friend tomorrow. Which example would you use, and which "
        f"words would you choose? Thinking like a teacher is a very good way to learn.",
    ]
    last = segs[-1] if segs else None
    for sentence in closing:
        if not last or _words(segs) >= BUILTIN_MIN_WORDS:
            break
        last['text'] += " " + sentence
    return segs


def attach_lecture_narration(slides, ctx):
    """Sets each slide's narration from its own content (see `lecture_segments`), explained at
    teaching length (see `_elaborate`)."""
    from .ppt_generator import NARRATION_VERSION
    for slide in slides:
        segs = _elaborate(slide, ctx, lecture_segments(slide, ctx))
        slide['concept_explanation'] = " ".join(s['text'] for s in segs)  # "Slide Explanation" panel
        slide['narration_segments'] = segs
        slide['narration'] = slide['teacher_narration'] = " ".join(s['text'] for s in segs)
        slide['speaker_notes'] = slide['narration']
        slide['narration_version'] = NARRATION_VERSION
    return slides
