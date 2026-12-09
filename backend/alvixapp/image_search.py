"""Real pictures for lecture slides, found on the web for each slide's topic.

Providers, in order:
1. Google Programmable Search (image search), when GOOGLE_CSE_API_KEY and GOOGLE_CSE_ID are set.
   Only images Google marks as Creative Commons / public domain are requested, so they may be
   shown in class.
2. Wikimedia Commons (no key needed): freely licensed photos and diagrams.
3. Openverse (no key needed): Creative Commons photos from many collections.

Each result keeps its credit (author, licence, source page) so the slide can show it, as the
licences require. Results are stored on the slide as web addresses; `cached_image_bytes`
downloads a picture only when a PowerPoint file is built.

Tests never reach the network: `search_images` returns nothing while tests run unless a test
patches the HTTP call.
"""
import hashlib
import html
import logging
import os
import re

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

USER_AGENT = "AlvixCourseBuilder/1.0 (educational slide generator)"
TIMEOUT = 8
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
GOOGLE_API = "https://www.googleapis.com/customsearch/v1"
ALLOWED_MIME = ('image/jpeg', 'image/png', 'image/svg+xml', 'image/webp', 'image/gif')

# What to add to a slide's point so the search stays in the course's subject.
DOMAIN_HINTS = {
    'web': 'web development',
    'mobile': 'mobile app',
    'ai': 'artificial intelligence',
    'data': 'data analysis',
    'security': 'cyber security',
    'design': 'graphic design',
    'software_design': 'software architecture',
    'cs': 'computer science',
}


def image_query(point, course_title):
    """Search words for a slide: its point plus the course's subject area."""
    from .tier_curriculum import course_domain
    hint = DOMAIN_HINTS.get(course_domain(course_title)) or course_title
    point = re.sub(r'[^\w\s&+-]', ' ', str(point or '')).strip()
    return re.sub(r'\s+', ' ', f"{point} {hint}").strip()


def _plain(text):
    return html.unescape(re.sub(r'<[^>]+>', '', str(text or ''))).strip()


def _wikimedia(query, limit):
    params = {
        'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': 6,
        'gsrsearch': f"{query} filetype:bitmap|drawing", 'gsrlimit': max(limit * 3, 6),
        'prop': 'imageinfo', 'iiprop': 'url|mime|extmetadata|size', 'iiurlwidth': 900,
    }
    res = requests.get(WIKIMEDIA_API, params=params, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
    res.raise_for_status()
    pages = sorted((res.json().get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 99))
    out = []
    for page in pages:
        info = (page.get('imageinfo') or [{}])[0]
        if info.get('mime') not in ALLOWED_MIME or not info.get('thumburl'):
            continue
        if (info.get('width') or 0) < 300:
            continue
        meta = info.get('extmetadata') or {}
        title = re.sub(r'^File:|\.\w+$', '', page.get('title', '')).replace('_', ' ')
        out.append({
            'url': info['thumburl'],
            'title': title,
            'credit': _plain((meta.get('Artist') or {}).get('value'))[:80] or 'Wikimedia Commons',
            'license': _plain((meta.get('LicenseShortName') or {}).get('value'))[:40],
            'source': info.get('descriptionurl', ''),
            'provider': 'Wikimedia Commons',
        })
        if len(out) >= limit:
            break
    return out


def _openverse(query, limit):
    params = {'q': query, 'page_size': max(limit * 3, 6), 'mature': 'false'}
    res = requests.get(OPENVERSE_API, params=params, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
    res.raise_for_status()
    out = []
    for item in res.json().get('results', []):
        url = item.get('thumbnail') or item.get('url') or ''
        if not url.startswith('https://'):
            continue
        licence = " ".join(x for x in (str(item.get('license', '')).upper(), str(item.get('license_version') or ''))
                           if x).strip()
        out.append({
            'url': url,
            'title': _plain(item.get('title'))[:80],
            'credit': _plain(item.get('creator'))[:80] or str(item.get('provider', '')),
            'license': f"CC {licence}" if licence and not licence.startswith(('CC', 'PDM')) else licence,
            'source': item.get('foreign_landing_url', ''),
            'provider': 'Openverse',
        })
        if len(out) >= limit:
            break
    return out


def _google(query, limit):
    key = os.environ.get('GOOGLE_CSE_API_KEY') or getattr(settings, 'GOOGLE_CSE_API_KEY', '')
    cx = os.environ.get('GOOGLE_CSE_ID') or getattr(settings, 'GOOGLE_CSE_ID', '')
    if not key or not cx:
        return []
    params = {
        'key': key, 'cx': cx, 'q': query, 'searchType': 'image', 'num': min(10, max(limit * 2, 4)),
        'safe': 'active', 'imgType': 'photo', 'rights': 'cc_publicdomain,cc_attribute,cc_sharealike',
    }
    res = requests.get(GOOGLE_API, params=params, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
    res.raise_for_status()
    out = []
    for item in res.json().get('items', []):
        link = item.get('link', '')
        if not link.startswith('https://') or item.get('mime') not in ALLOWED_MIME:
            continue
        out.append({
            'url': link,
            'title': _plain(item.get('title'))[:80],
            'credit': item.get('displayLink', ''),
            'license': 'Creative Commons',
            'source': (item.get('image') or {}).get('contextLink', ''),
            'provider': 'Google',
        })
        if len(out) >= limit:
            break
    return out


def search_images(query, limit=1):
    """Up to `limit` licensed pictures for `query` (empty list when none or offline)."""
    if not query:
        return []
    if getattr(settings, 'RUNNING_TESTS', False) and not getattr(search_images, 'allow_in_tests', False):
        return []
    for provider in (_google, _wikimedia, _openverse):
        try:
            found = provider(query, limit)
        except Exception as exc:
            logger.info("Image search via %s failed for %r: %s", provider.__name__, query, exc)
            continue
        if found:
            return found
    return []


# Bump when the picture rules change: decks searched under older rules are searched again.
IMAGES_VERSION = 2

# Words that say nothing about a slide's own point: a picture title sharing only these with the
# point (e.g. "mobile app") is not a picture of the point.
_STOP = {'and', 'or', 'the', 'a', 'an', 'of', 'for', 'to', 'in', 'on', 'with', 'how', 'what', 'your',
         'its', 'their', 'using', 'basics', 'introduction', 'into', 'from', 'vs', 'versus', 'is', 'are'}
_GENERIC = {'diagram', 'photo', 'image', 'picture', 'illustration', 'example', 'chart', 'screen',
            'screenshot', 'app', 'apps', 'application', 'applications', 'mobile', 'software', 'system',
            'systems', 'design', 'development', 'web', 'computer', 'science', 'process', 'basic',
            'simple', 'data', 'first', 'new', 'good', 'bad', 'real', 'world', 'part', 'parts', 'layer',
            'layers', 'state', 'model', 'models', 'management', 'analysis', 'security', 'cyber',
            'artificial', 'intelligence', 'graphic', 'architecture', 'pattern', 'patterns', 'logo',
            'view', 'views', 'setting', 'running', 'working', 'making', 'building', 'common', 'key',
            'tool', 'tools', 'will', 'you', 'use', 'used', 'whole', 'topic', 'course', 'real'}
_TECHNICAL = {'cs', 'software_design', 'web', 'mobile', 'ai', 'data', 'security'}


def _words(text):
    """Lower-case words of a text, also splitting CamelCase file names ("MVVMPattern")."""
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', str(text or ''))
    text = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', text)
    return [w.lower() for w in re.findall(r"[A-Za-z0-9+#]+", text)]


def key_terms(slide, course_title):
    """The words that make a picture about this slide's point (not just about the subject)."""
    hint_words = set(_words(DOMAIN_HINTS.values())) | set(_words(course_title))
    text = " ".join(str(x or '') for x in (slide.get('point') or slide.get('company_context') or slide.get('title'),
                                           (slide.get('teaching') or {}).get('image_query'),
                                           slide.get('image_query')))
    return {w for w in _words(text)
            if len(w) >= 3 and w not in _STOP and w not in _GENERIC and w not in hint_words}


def is_relevant(picture, terms):
    """True when the picture's title shares a meaningful word (or its stem) with the point."""
    if not terms:
        return False
    title = set(_words(picture.get('title')))
    for word in title:
        for term in terms:
            if word == term or (len(word) >= 5 and len(term) >= 5 and word[:5] == term[:5]):
                return True
    return False


def candidate_queries(slide, course_title):
    """Search phrases from most to least specific: Gemini's phrase, the point with the subject,
    and for technical subjects the point's main words as a diagram. Never the subject alone:
    that finds pictures of the subject, not of the point."""
    from .tier_curriculum import course_domain
    domain = course_domain(course_title)
    text = slide.get('point') or slide.get('company_context') or slide.get('title') or ''
    words = [w for w in re.findall(r"[A-Za-z0-9+#]+", text) if w.lower() not in _STOP]
    queries = [(slide.get('teaching') or {}).get('image_query') or slide.get('image_query'),
               image_query(text, course_title)]
    if domain in _TECHNICAL or domain is None:
        queries.append(" ".join(words[:3] + ['diagram']))
    queries.append(" ".join(words[:3]))
    seen, out = set(), []
    for q in queries:
        q = re.sub(r'\s+', ' ', str(q or '')).strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out


def reset_web_images(slides):
    """Puts back each slide's own drawn illustration (before searching again)."""
    for slide in slides:
        if slide.pop('web_image', None) and slide.get('drawn_image'):
            slide['image_url'], slide['image_alt'] = slide['drawn_image']
        slide.pop('image_credit', None)


def attach_web_images(slides, course_title, used=None):
    """Gives each key-point slide (and the case slide) a real picture OF ITS POINT: the picture's
    title must share a meaningful word with the point. When no such picture exists, the slide
    keeps its drawn topic illustration. Pictures are never repeated in a lesson.
    Returns how many slides got one."""
    used = set(used or ())
    count = 0
    for slide in slides:
        if slide.get('web_image'):
            used.add(slide['web_image']['url'])
            continue
        if not slide.get('point') and slide.get('type') not in ('case_study', 'tools'):
            continue
        terms = key_terms(slide, course_title)
        picture = None
        for query in candidate_queries(slide, course_title):
            picture = next((p for p in search_images(query, limit=8)
                            if p['url'] not in used and is_relevant(p, terms)), None)
            if picture:
                break
        if not picture:
            continue
        used.add(picture['url'])
        if slide.get('image_url') and not slide.get('drawn_image'):
            slide['drawn_image'] = [slide['image_url'], slide.get('image_alt', '')]
        slide['web_image'] = picture
        slide['image_url'] = picture['url']
        slide['image_alt'] = picture['title'] or slide.get('title', '')
        slide['image_credit'] = " · ".join(x for x in (picture['credit'], picture['license'],
                                                         picture['provider']) if x)
        count += 1
    return count


def cached_image_bytes(url):
    """The picture at `url` (downloaded once into MEDIA_ROOT/slide_images), or None."""
    if not str(url).startswith('https://'):
        return None
    folder = os.path.join(settings.MEDIA_ROOT, 'slide_images')
    path = os.path.join(folder, hashlib.sha256(url.encode()).hexdigest()[:32])
    if os.path.exists(path):
        with open(path, 'rb') as fh:
            return fh.read()
    if getattr(settings, 'RUNNING_TESTS', False):
        return None
    try:
        res = requests.get(url, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
        res.raise_for_status()
        if not res.headers.get('Content-Type', '').startswith('image/') or len(res.content) > 8_000_000:
            return None
        os.makedirs(folder, exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(res.content)
        return res.content
    except Exception as exc:
        logger.info("Slide picture %s could not be downloaded: %s", url, exc)
        return None
