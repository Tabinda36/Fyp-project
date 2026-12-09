"""Pictures for lecture slides.

Every slide can carry an `image_url` (and `image_alt`). The picture is picked from the slide's own
text first, so a slide about colour theory shows a colour wheel and a slide about SQL shows a
database. Topic pictures are the SVG illustrations in `static/images/topics/`. The cover slide
uses the course's own cover picture (uploaded image or the matching photo in `static/images/`).
"""
import re

from django.templatetags.static import static

from .course_images import course_cover_url

# (pattern on slide/topic text, file in static/images/topics, alt text). First match wins, so
# the specific rules come first.
TOPIC_IMAGE_RULES = [
    (r'brand|\blogos?\b|identity|marketing|advertis', 'brand.svg', 'Brand identity'),
    (r'photo|image editing|retouch|photoshop|raster|pixel', 'photo.svg', 'Image editing'),
    (r'phishing|e-?mail|social engineering|spam', 'email.svg', 'Email warning'),
    (r'encrypt|cryptograph|password|\bkeys?\b|hashing|certificate|tls|ssl', 'key.svg', 'Encryption key'),
    (r'version control|\bgit\b|branch|merge|commit|repository', 'git.svg', 'Version control branches'),
    (r'\btest(s|ing)?\b|debug|\bbugs?\b|unit test|quality assurance|\bqa\b', 'bug.svg', 'Testing and debugging'),
    (r'automat|robot|\bbots?\b|\bagents?\b|scheduling', 'robot.svg', 'Automation robot'),
    (r'cloud|serverless|aws|azure|hosting|deploy', 'cloud.svg', 'Cloud services'),
    (r'distribution|probabilit|statistic|\bmean\b|median|variance|hypothesis|sampl',
     'statistics.svg', 'Statistics distribution'),
    (r'proportion|percent|share|segment|categor', 'pie.svg', 'Pie chart'),
    (r'\bteams?\b|collaborat|stakeholder|communicat|management|leadership|client',
     'team.svg', 'Team working together'),
    (r'colou?rs?\b|palette|\bhues?\b', 'colour.svg', 'Colour wheel and palette'),
    (r'typograph|\bfonts?\b|typefaces?|lettering', 'typography.svg', 'Typography sample'),
    (r'security|secure|encrypt|cryptograph|authenticat|authori[sz]|attacks?\b|threats?\b|vulnerab'
     r'|exploit|hacking|penetration|malware|firewall|privacy', 'security.svg', 'Security shield and lock'),
    (r'neural|machine learning|deep learning|\bllms?\b|\bai\b|artificial intelligence|model training'
     r'|prompt|\bagents?\b|classif|regression|transformer|embedding', 'neural.svg', 'Neural network'),
    (r'database|\bsql\b|\bquer(y|ies)\b|\bschemas?\b|\bindex(es|ing)?\b|\borm\b',
     'database.svg', 'Database'),
    (r'\btrees?\b|\bgraphs?\b|linked lists?|\bstacks?\b(?<!full-stack)|\bqueues?\b|\barrays?\b|hash'
     r'|\bheaps?\b|\bsort|\bsearch|recursion|algorithm|complexity|big-o', 'tree.svg', 'Tree data structure'),
    (r'\bcharts?\b|visuali[sz]|dashboard|statistic|analytic|metrics?\b|dataset|data cleaning|pandas'
     r'|excel|insight|probabilit|data literacy|types of data|numerical|categorical', 'chart.svg', 'Data chart'),
    (r'mobile|android|\bios\b|flutter|smartphone|app store|touch', 'mobile.svg', 'Mobile app screen'),
    (r'layout|\bgrids?\b|composition|wireframe|prototyp|\bui\b|\bux\b|user interface|user experience'
     r'|accessib|responsive|hierarchy|focal|balance|alignment|contrast|spacing|branding|\blogos?\b'
     r'|illustrat|principles? of design|design principles?|elements', 'layout.svg', 'Page layout grid'),
    (r'\bhtml|\bcss\b|javascript|browser|front-?end|react|\bdom\b|web pages?|websites?|\bweb\b',
     'web.svg', 'Web browser window'),
    (r'network|\bapis?\b|\bhttp|servers?\b|back-?end|cloud|deploy|distributed|microservice|devops'
     r'|docker|scalab|scaling', 'network.svg', 'Connected servers'),
    (r'architect|design patterns?|modules?\b|components?\b|layers?\b|\buml\b|system design|\bsolid\b'
     r'|coupling', 'architecture.svg', 'Layered system architecture'),
    (r'workflow|process|pipeline|lifecycle|project|planning|agile|scrum|iteration|steps?\b',
     'workflow.svg', 'Step-by-step workflow'),
    (r'\bcode\b|coding|programm|functions?\b|syntax|variables?\b|\bloops?\b|python|objects?\b'
     r'|class(es)?\b|debug|testing', 'code.svg', 'Code editor'),
    (r'learn|teach|study|lecture|course overview|introduction|basics|fundamentals',
     'teacher.svg', 'Teaching and learning'),
]

DEFAULT_TOPIC_IMAGE = ('idea.svg', 'Key idea')
PRACTICE_IMAGE = ('checklist.svg', 'Practice checklist')


def topic_image(text):
    """(url, alt) of the topic picture that matches `text`, or None."""
    lower = str(text or '').lower()
    for pattern, filename, alt in TOPIC_IMAGE_RULES:
        if re.search(pattern, lower):
            return static(f'images/topics/{filename}'), alt
    return None


def _static_topic(pair):
    return static(f'images/topics/{pair[0]}'), pair[1]


def slide_image(slide, lesson_topic='', course_title='', course=None):
    """(url, alt) for one slide, or None when the slide's own content is its visual (code, quiz,
    and workflow slides, which the player draws as a step diagram)."""
    kind = str(slide.get('type', '')).lower()
    if kind in ('code', 'quiz') or slide.get('visual_steps'):
        return None
    if kind in ('cover', 'case_study'):
        # Real-world slides show the course's own photo.
        cover = course_cover_url(course) if course is not None else None
        if cover:
            return cover, f"{course_title} course picture"
        if kind == 'cover':
            return topic_image(lesson_topic) or topic_image(course_title) or _static_topic(DEFAULT_TOPIC_IMAGE)
    if kind == 'assignment':
        return _static_topic(PRACTICE_IMAGE)
    if kind == 'tips_and_pitfalls':
        return _static_topic(DEFAULT_TOPIC_IMAGE)
    if kind == 'verification':
        return _static_topic(('workflow.svg', 'Next steps'))
    # Most specific text first: the slide's title, then the lesson topic, then the course. The
    # slide's points come last: they share template wording ("step-by-step", the course name).
    points = " ".join(str(p) for p in slide.get('key_points') or [])
    for text in (slide.get('title', ''), lesson_topic, course_title, points):
        picked = topic_image(text)
        if picked:
            return picked
    return _static_topic(DEFAULT_TOPIC_IMAGE)


def attach_slide_images(slides, lesson_topic='', course_title='', course=None):
    """Sets `image_url`/`image_alt` on every slide that should show a picture (in place)."""
    for slide in slides:
        picked = slide_image(slide, lesson_topic, course_title, course)
        if picked:
            slide['image_url'], slide['image_alt'] = picked
    return slides
