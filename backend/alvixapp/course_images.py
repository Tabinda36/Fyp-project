"""Cover pictures for courses.

An uploaded `AdminCourse.image` always wins. Courses without an upload (for example the ones
created by `seed_university_curriculum`) fall back to a matching picture shipped in
`static/images/`, picked by keywords in the course title.
"""
import re

from django.templatetags.static import static

# (title pattern, file in static/images). First match wins, so the specific rules come first
# ("data structures" before "data", "software design" before "graphic design").
COURSE_IMAGE_RULES = [
    (r'python', 'OIP.webp'),
    (r'data\s*structure|algorithm|software\s*(design|architecture|engineering)|\bsda\b', 'SDA.webp'),
    (r'full[\s-]*stack|\bweb\b|frontend|front-end|backend|back-end|javascript|react|django', 'web.jpg'),
    (r'mobile|android|\bios\b|flutter|react\s*native|\bapp\s*dev', 'Custom-Mobile-App-Development.webp'),
    (r'data\s*scien', 'OIP 99.webp'),
    (r'data\s*analy|analytics|business\s*intelligence|\bexcel\b|power\s*bi', 'data-analysis-skills-duties-responsibilities.jpeg'),
    (r'artificial|\bai\b|machine\s*learning|deep\s*learning|automation|neural|\bml\b', 'ai-generated-8540920_1280.jpg'),
    (r'graphic|design|photoshop|illustrat|\bui\b|\bux\b', 'graphics.jpg'),
    (r'project\s*management|management|agile|scrum', 'OIP (2).webp'),
]


def default_course_image_path(title):
    """`images/<file>` for a course title, or None when no rule matches."""
    text = (title or '').lower()
    for pattern, filename in COURSE_IMAGE_RULES:
        if re.search(pattern, text):
            return f'images/{filename}'
    return None


def course_cover_url(course):
    """URL of the course's uploaded image, else of its matching static picture, else None."""
    if course is None:
        return None
    image = getattr(course, 'image', None)
    if image:
        try:
            return image.url
        except (ValueError, AttributeError):
            pass
    path = default_course_image_path(getattr(course, 'title', ''))
    return static(path) if path else None
