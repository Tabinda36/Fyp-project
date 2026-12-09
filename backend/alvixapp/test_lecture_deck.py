"""Lecture slides follow the lesson's own topic, carry pictures, and admin and student copies match."""
import os
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase

from .course_tier_service import create_course_tiers_and_curriculum, fetch_and_enroll_student_in_level
from .lecture_deck import DECK_VERSION, build_topic_deck, day_focus, lesson_topic_name
from .models import AdminCourse, CourseLevel, DailyLesson, LessonTask, QuizSubmission

# Wording of the old one-size-fits-all deck that must never reach a non-programming course.
GENERIC_CS_WORDS = ('CPU', 'memory layout', 'Asymptotic', 'execute_pipeline', 'cache', 'heap allocation')
STATIC_ROOT_DIR = os.path.join(settings.BASE_DIR, 'static')


def no_gemini():
    return patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='')


def make_course(title):
    course = AdminCourse.objects.create(title=title, description=f'{title} course')
    with no_gemini():
        create_course_tiers_and_curriculum(course)
    return course


def canonical(course, level='Beginner', day=1):
    return DailyLesson.objects.get(course_level__parent_course=course, course_level__level=level,
                                   day_number=day, generated_course__isnull=True)


def all_text(slide):
    return " ".join(str(v) for v in slide.values())


def static_file_exists(url):
    rel = url.split(settings.STATIC_URL, 1)[-1]
    return os.path.exists(os.path.join(STATIC_ROOT_DIR, *rel.split('/')))


class DayFocusTests(TestCase):
    def test_days_of_one_topic_study_different_points(self):
        bullets = ['a', 'b', 'c', 'd', 'e']
        parts = [day_focus(bullets, p, 3) for p in range(3)]
        self.assertTrue(all(len(p) >= 2 for p in parts))
        self.assertEqual(len({tuple(p) for p in parts}), 3)
        self.assertEqual(day_focus(bullets, 0, 1), bullets)

    def test_topic_name_from_title(self):
        self.assertEqual(lesson_topic_name('Day 3: Colour Theory - Part 2 of 3'), 'Colour Theory')
        self.assertEqual(lesson_topic_name('Day 1: Arrays - In-Depth Study'), 'Arrays')


class LessonPlanTests(TestCase):
    def test_quiz_and_assignment_are_about_the_day(self):
        course = make_course('Graphical designing')
        for day in (1, 2, 3):
            lesson = canonical(course, day=day)
            topic = lesson_topic_name(lesson.title)
            self.assertIn(topic, lesson.task.assignment_question)
            self.assertIn('design file', lesson.task.assignment_question)
            first = lesson.task.quiz_data[0]
            self.assertEqual(len(set(first['options'])), 4)
            correct = first['options'][first['correct_answer']]
            self.assertIn(correct, lesson.content)  # the right answer is one of today's points
            for wrong in (o for i, o in enumerate(first['options']) if i != first['correct_answer']):
                self.assertNotIn(wrong, lesson.content)

    def test_every_lecture_is_a_different_subject(self):
        for title in ('Data Analytics', 'Mobile Application Development', 'Python Programming', 'Cooking Basics'):
            course = make_course(title)
            for level in CourseLevel.objects.filter(parent_course=course):
                lessons = DailyLesson.objects.filter(course_level=level, generated_course__isnull=True)
                titles = [lesson_topic_name(l.title) for l in lessons]
                self.assertEqual(len(titles), 12, (title, level.level))
                self.assertEqual(len(set(titles)), len(titles), (title, level.level, titles))
                self.assertFalse(any('Part ' in t for t in titles))
                topics = {t['title'] for t in level.content_topics}
                for lesson in lessons:  # each lecture still names the larger topic it belongs to
                    self.assertTrue(any(f"Topic: {t}" in lesson.content for t in topics), lesson.title)

    def test_lecture_slides_are_about_that_lecture(self):
        course = make_course('Mobile Application Development')
        decks = [build_topic_deck(canonical(course, level='Intermediate', day=d)) for d in (1, 2, 3)]
        covers = [d['slides_list'][0]['title'] for d in decks]
        self.assertEqual(len(set(covers)), 3, covers)
        for deck in decks:
            points = [s for s in deck['slides_list'] if s.get('point')]
            self.assertEqual(len(points), 4)  # definition, how it works, types, examples
            self.assertTrue(all(deck['slides_list'][0]['title'].lower()[:10] in p['point'].lower() for p in points))


class DeckContentTests(TestCase):
    def test_slides_follow_the_lessons_own_points(self):
        for title in ('Graphical designing', 'Data Analytics', 'Full-Stack Web Development',
                      'Data Structures & Algorithms', 'Cooking Basics'):
            course = make_course(title)
            lesson = canonical(course)
            deck = build_topic_deck(lesson)
            slides = deck['slides_list']
            self.assertGreaterEqual(len(slides), 10, title)
            self.assertEqual(deck['deck_version'], DECK_VERSION)
            self.assertEqual(slides[0]['type'], 'cover')
            self.assertEqual(slides[0]['title'], lesson_topic_name(lesson.title))
            titles = [s['title'] for s in slides]
            lecture = slides[0]['title']  # every key-point slide is about this lecture
            points = [x for x in slides if x.get('point')]
            self.assertTrue(points, title)
            self.assertTrue(all(lecture in x['point'] for x in points), (title, lecture))
            # Assignment and quiz are separate options of the course, not lecture slides.
            self.assertFalse([s for s in slides if s['type'] in ('quiz', 'assignment')], title)
            self.assertTrue(any(s.get('explained_points') for s in slides), title)
            self.assertEqual([s['slide_number'] for s in slides], list(range(1, len(slides) + 1)))
            if title != 'Data Structures & Algorithms':
                text = " ".join(all_text(s) for s in slides)
                for word in GENERIC_CS_WORDS:
                    self.assertNotIn(word, text, (title, word))

    def test_design_lesson_has_no_code_slide_and_names_its_university(self):
        lesson = canonical(make_course('Graphical designing'), level='Intermediate')
        slides = build_topic_deck(lesson)['slides_list']
        self.assertFalse([s for s in slides if s['type'] == 'code'])
        self.assertIn('Imperial College London', slides[0]['subtitle'])

    def test_pictures_match_the_slide_topic(self):
        course = make_course('Graphical designing')
        lesson = canonical(course)
        slides = build_topic_deck(lesson)['slides_list']
        self.assertTrue(slides[0]['image_url'].endswith('/images/graphics.jpg'))
        colour = [s for s in slides if 'colour' in s['title'].lower() and s['type'] == 'academic']
        if colour:
            self.assertTrue(colour[0]['image_url'].endswith('topics/colour.svg'))
        for slide in slides:
            if slide['type'] in ('code', 'quiz') or slide.get('visual_steps'):
                self.assertNotIn('image_url', slide)
                continue
            self.assertIn('image_url', slide, slide['title'])
            self.assertTrue(slide['image_alt'])
            self.assertTrue(static_file_exists(slide['image_url']), slide['image_url'])

    def test_workflow_slide_has_diagram_steps(self):
        slides = build_topic_deck(canonical(make_course('Data Analytics')))['slides_list']
        workflow = next(s for s in slides if s.get('visual_steps'))
        self.assertGreaterEqual(len(workflow['visual_steps']), 4)
        self.assertIn('clean the data', " ".join(workflow['visual_steps']))


class StudentAlignmentTests(TestCase):
    def setUp(self):
        self.course = make_course('Graphical designing')
        self.level = CourseLevel.objects.get(parent_course=self.course, level='Beginner')
        self.student = User.objects.create_user('learner', password='x')
        with no_gemini():
            self.enrolment = fetch_and_enroll_student_in_level(self.student, self.level)

    def student_lesson(self, day):
        return DailyLesson.objects.get(generated_course=self.enrolment, day_number=day)

    def test_enrolled_copy_matches_admin_course(self):
        self.assertEqual(self.enrolment.level, self.level.level)
        self.assertEqual(self.enrolment.admin_course, self.course)
        self.assertEqual(self.enrolment.content_topics, self.level.content_topics)
        for admin in DailyLesson.objects.filter(course_level=self.level, generated_course__isnull=True):
            mine = self.student_lesson(admin.day_number)
            self.assertEqual((mine.title, mine.content), (admin.title, admin.content))
            self.assertEqual(mine.task.quiz_data, admin.task.quiz_data)
            self.assertEqual(mine.task.assignment_question, admin.task.assignment_question)

    def test_admin_changes_reach_the_student_on_next_fetch_without_losing_progress(self):
        day1, day2 = self.student_lesson(1), self.student_lesson(2)
        day1.is_completed, day1.watch_time_seconds = True, 300
        day1.save()
        QuizSubmission.objects.create(user=self.student, lesson=day1, score=3, percentage=100)
        answered_quiz = day1.task.quiz_data

        for lesson in DailyLesson.objects.filter(course_level=self.level):
            lesson.title, lesson.content = 'Old title', 'Old text'
            lesson.save()
        LessonTask.objects.filter(lesson__course_level=self.level).update(quiz_data=[{'question': 'old'}])
        with no_gemini():
            create_course_tiers_and_curriculum(self.course)
            fetch_and_enroll_student_in_level(self.student, self.level)

        admin1, admin2 = canonical(self.course, day=1), canonical(self.course, day=2)
        day1.refresh_from_db()
        day2.refresh_from_db()
        self.assertEqual((day1.title, day1.content), (admin1.title, admin1.content))
        self.assertEqual(day2.task.quiz_data, admin2.task.quiz_data)
        # Already answered: the quiz stays the one the student's result belongs to.
        self.assertEqual(LessonTask.objects.get(lesson=day1).quiz_data, [{'question': 'old'}])
        self.assertNotEqual(answered_quiz, [{'question': 'old'}])
        self.assertTrue(day1.is_completed)
        self.assertEqual(day1.watch_time_seconds, 300)
        self.assertTrue(QuizSubmission.objects.filter(lesson=day1).exists())

    def test_student_and_admin_see_the_same_slides(self):
        mine = self.student_lesson(2)
        self.client.force_login(self.student)
        with no_gemini():
            data = self.client.get(f'/api/v1/lessons/{mine.id}/').json()
        admin = canonical(self.course, day=2)
        admin.refresh_from_db()
        self.assertEqual([s['title'] for s in data['slides_list']],
                         [s['title'] for s in admin.presentation_data['slides_list']])
        self.assertEqual(data['slides_list'][0]['title'], lesson_topic_name(admin.title))
        self.assertTrue(data['slides_list'][0]['image_url'])

    def test_old_saved_decks_are_rebuilt(self):
        admin = canonical(self.course)
        old = [{'type': 'concepts', 'title': f'Memory layout {i}', 'narration': 'x ' * 500} for i in range(12)]
        admin.presentation_data = {'slides_list': old}
        admin.save()
        mine = self.student_lesson(1)
        self.client.force_login(self.student)
        with no_gemini():
            data = self.client.get(f'/api/v1/lessons/{mine.id}/').json()
        self.assertNotIn('Memory layout 0', [s['title'] for s in data['slides_list']])
        admin.refresh_from_db()
        self.assertEqual(admin.presentation_data['deck_version'], DECK_VERSION)

    def test_uploaded_powerpoint_is_never_replaced(self):
        admin = canonical(self.course)
        uploaded = [{'type': 'concept', 'title': f'Teacher slide {i}', 'narration': 'y ' * 500,
                     'key_points': ['p']} for i in range(10)]
        admin.presentation_data = {'slides_list': uploaded, 'source': 'uploaded_ppt'}
        admin.save()
        self.client.force_login(self.student)
        with no_gemini():
            data = self.client.get(f'/api/v1/lessons/{self.student_lesson(1).id}/').json()
        self.assertEqual(data['slides_list'][0]['title'], 'Teacher slide 0')


class PlayerPayloadTests(TestCase):
    def test_slide_service_keeps_pictures_and_version(self):
        from .ppt_service import ensure_lesson_slides_and_explanations
        lesson = canonical(make_course('Data Analytics'))
        with no_gemini():
            payload = ensure_lesson_slides_and_explanations(lesson, generate_audio=False)
        self.assertEqual(payload['deck_version'], DECK_VERSION)
        self.assertTrue(payload['slides_list'][0]['image_url'])
        again = ensure_lesson_slides_and_explanations(lesson, generate_audio=False)
        self.assertEqual([s['title'] for s in again['slides_list']], [s['title'] for s in payload['slides_list']])



class AdminTierPageTests(TestCase):
    """Everything the admin tier page shows differs between the three tiers."""

    def setUp(self):
        self.admin = User.objects.create_superuser('boss', 'boss@example.com', 'x')
        self.client.force_login(self.admin)

    def page(self, level):
        return self.client.get(f'/api/v1/admin-courses/levels/{level.slug}/').json()

    def parts(self, data):
        import re
        tier_words = r'(?i)day \d+|beginner|intermediate|advanced|eth zurich|imperial college london|\bmit\b|part \d+ of \d+'

        def norm(text):
            return re.sub(r'\s+', ' ', re.sub(tier_words, '', str(text))).strip().lower()
        return {
            'daily lessons': {norm(d['title']) for d in data['daily_lessons']},
            'modules': {norm(m['title']) for m in data['modules']},
            'academic lessons': {norm(l['title']) for m in data['modules'] for l in m['lessons']},
            'slides': {norm(s['title']) for s in data['all_slides']},
            'quiz questions': {norm(q['question']) for d in data['daily_lessons'] for q in d['quiz_data']},
            'assignments': {norm(d['assignment_question']) for d in data['daily_lessons']},
        }

    def assert_tiers_distinct(self, course):
        levels = list(CourseLevel.objects.filter(parent_course=course).order_by('id'))
        self.assertEqual(len(levels), 3)
        with no_gemini():
            parts = {level.level: self.parts(self.page(level)) for level in levels}
        names = list(parts)
        for key in parts[names[0]]:
            for i in range(3):
                self.assertTrue(parts[names[i]][key], (course.title, names[i], key))
                for j in range(i + 1, 3):
                    shared = parts[names[i]][key] & parts[names[j]][key]
                    self.assertFalse(shared, (course.title, key, names[i], names[j], sorted(shared)[:3]))

    def test_new_courses_have_three_different_tiers(self):
        for title in ('Python Programming', 'Graphical designing', 'Full-Stack Web Development', 'Cooking Basics'):
            self.assert_tiers_distinct(make_course(title))

    def test_old_identical_tiers_are_repaired_on_deploy(self):
        from io import StringIO
        from django.core.management import call_command
        from .ai_services import UNIVERSITY_LEVEL_TOPICS
        course = make_course('Graphical designing')
        # Old data: every tier got the same CS topics and was built by older rules.
        for level in CourseLevel.objects.filter(parent_course=course):
            level.content_topics = [{'title': t['title'], 'bullets': t['bullets']}
                                    for t in UNIVERSITY_LEVEL_TOPICS['Beginner']]
            level.curriculum_version = 0
            level.save()
        beginner = CourseLevel.objects.get(parent_course=course, level='Beginner')
        student = User.objects.create_user('learner', password='x')
        with no_gemini():
            enrolment = fetch_and_enroll_student_in_level(student, beginner)
        day1 = DailyLesson.objects.get(generated_course=enrolment, day_number=1)
        day1.is_completed = True
        day1.save()
        QuizSubmission.objects.create(user=student, lesson=day1, score=2, percentage=66)

        with no_gemini():
            call_command('rebuild_tier_content', '--stale-only', '--no-ai', stdout=StringIO())

        self.assert_tiers_distinct(course)
        beginner.refresh_from_db()
        self.assertIn('Colour Theory', [t['title'] for t in beginner.content_topics])
        day1.refresh_from_db()
        self.assertTrue(day1.is_completed)
        self.assertTrue(QuizSubmission.objects.filter(lesson=day1).exists())
        self.assertEqual(day1.title, canonical(course, day=1).title)

    def test_regenerate_keeps_lesson_and_student_slides(self):
        from .models import PresentationSlide
        course = make_course('Data Analytics')
        level = CourseLevel.objects.get(parent_course=course, level='Advanced')
        student = User.objects.create_user('learner', password='x')
        with no_gemini():
            enrolment = fetch_and_enroll_student_in_level(student, level)
        mine = DailyLesson.objects.filter(generated_course=enrolment).first()
        PresentationSlide.objects.create(daily_lesson=mine, course_level=level, title='Student copy')
        with no_gemini():
            body = self.client.post(f'/api/v1/admin-courses/levels/{level.slug}/regenerate/').json()
        self.assertTrue(body['ok'])
        self.assertTrue(PresentationSlide.objects.filter(title='Student copy').exists())
        with no_gemini():
            data = self.page(level)
        self.assertNotIn('Student copy', [s['title'] for s in data['all_slides']])
        self.assertTrue(all(d['module_title'] for d in data['daily_lessons']))


class TeachingContentTests(TestCase):
    def test_point_slides_carry_teaching_content(self):
        deck = build_topic_deck(canonical(make_course('Graphical designing')))
        self.assertEqual(deck['teaching_source'], 'built-in')
        points = [s for s in deck['slides_list'] if s.get('point')]
        self.assertTrue(points)
        for slide in points:
            t = slide['teaching']
            for key in ('explanation', 'example', 'why_it_matters', 'takeaway', 'image_query'):
                self.assertTrue(t[key], key)
            for teacher_only in ('activity', 'question', 'teacher_tip'):
                self.assertNotIn(teacher_only, t)
            self.assertIn(slide['point'].lower()[:12], t['example'].lower())
        for slide in deck['slides_list']:
            self.assertEqual(slide['layout'], 'teaching')
            # The "Slide Explanation" panel never falls back to generic filler.
            for key in ('concept_explanation', 'real_world_example', 'key_takeaway'):
                self.assertTrue(slide.get(key), (slide['title'], key))
            self.assertNotIn('Netflix', all_text(slide))

    def test_ai_content_replaces_built_in_text_once(self):
        from .teaching_content import enrich_deck_with_ai, start_ai_enrichment
        course = make_course('Data Analytics')
        student = User.objects.create_user('learner', password='x')
        with no_gemini():
            enrolment = fetch_and_enroll_student_in_level(
                student, CourseLevel.objects.get(parent_course=course, level='Beginner'))
        self.client.force_login(student)
        mine = DailyLesson.objects.get(generated_course=enrolment, day_number=1)
        with no_gemini():
            self.client.get(f'/api/v1/lessons/{mine.id}/')
        admin = canonical(course)
        admin.refresh_from_db()
        self.assertFalse(start_ai_enrichment(admin))  # no key in tests: nothing starts
        points = [s for s in admin.presentation_data['slides_list'] if s.get('point')]
        answer = {'points': [{'explanation': f'Clear explanation of {s["point"]} for the whole class to follow.',
                              'key_ideas': ['Idea one', 'Idea two'], 'example': 'Example X',
                              'why_it_matters': 'It matters', 'takeaway': 'Remember',
                              'image_query': 'mvvm diagram'} for s in points],
                  'case': {'context': 'A city hospital', 'problem': 'P', 'solution': 'S', 'result': 'R'}}
        with patch('alvixapp.teaching_content.ai_teaching_content', return_value=answer):
            self.assertTrue(enrich_deck_with_ai(admin.pk))
            self.assertFalse(enrich_deck_with_ai(admin.pk))  # only once
        admin.refresh_from_db()
        first_point = next(s for s in admin.presentation_data['slides_list'] if s.get('point'))
        self.assertEqual(first_point['teaching']['key_ideas'], ['Idea one', 'Idea two'])
        self.assertIn('idea-0', [x['target'] for x in first_point['narration_segments']])
        admin.refresh_from_db()
        self.assertEqual(admin.presentation_data['teaching_source'], 'ai')
        first = next(s for s in admin.presentation_data['slides_list'] if s.get('point'))
        self.assertEqual(first['teaching']['example'], 'Example X')
        self.assertEqual(first['real_world_example'], 'Example X')
        case = next(s for s in admin.presentation_data['slides_list'] if s['type'] == 'case_study')
        self.assertEqual(case['company_context'], 'A city hospital')
        # The student sees the AI version on the next visit.
        with no_gemini():
            data = self.client.get(f'/api/v1/lessons/{mine.id}/').json()
        self.assertIn('Example X', [s.get('real_world_example') for s in data['slides_list']])

    def test_invalid_ai_answers_are_rejected(self):
        from .teaching_content import _valid_ai_answer
        self.assertIsNone(_valid_ai_answer({'points': [{'explanation': 'short'}]}, ['a']))
        self.assertIsNone(_valid_ai_answer({'points': []}, ['a']))
        self.assertIsNone(_valid_ai_answer('text', ['a']))

    def test_ai_prompt_names_points_university_and_course(self):
        from . import teaching_content
        from .lecture_deck import lesson_context
        captured = {}

        class FakeModels:
            def generate_content(self, model, contents, config):
                captured['prompt'] = contents
                raise RuntimeError('offline')

        class FakeClient:
            def __init__(self, **kwargs):
                self.models = FakeModels()

        lesson = canonical(make_course('Graphical designing'), level='Advanced')
        ctx = lesson_context(lesson)
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), \
                patch('google.genai.Client', FakeClient):
            self.assertIsNone(teaching_content.ai_teaching_content(ctx, ctx['focus']))
        self.assertIn('MIT', captured['prompt'])
        self.assertIn(ctx['focus'][0], captured['prompt'])
        self.assertIn('Graphical designing', captured['prompt'])


class TeacherPowerPointTests(TestCase):
    def test_download_has_pictures_and_teacher_notes(self):
        from pptx import Presentation
        from .ppt_generator import generate_lesson_ppt_bytes
        lesson = canonical(make_course('Graphical designing'), day=2)
        with no_gemini(), patch('alvixapp.ppt_generator.ensure_lesson_audios', side_effect=lambda l, d, force=False: d):
            prs = Presentation(generate_lesson_ppt_bytes(lesson))
        slides = list(prs.slides)
        pictures = [s for s in slides if any(sh.shape_type == 13 for sh in s.shapes)]
        self.assertTrue(pictures)
        notes = [s.notes_slide.notes_text_frame.text for s in slides]
        self.assertTrue(any('Here is an example' in n for n in notes))  # the lecture script
        self.assertTrue(all(n.strip() for n in notes[:len(notes) - 1]))  # each slide's lecture script
        self.assertFalse(any('TEACHER TIP' in n for n in notes))

    def test_every_topic_picture_has_a_png_copy(self):
        import glob
        folder = os.path.join(STATIC_ROOT_DIR, 'images', 'topics')
        for svg in glob.glob(os.path.join(folder, '*.svg')):
            name = os.path.basename(svg)[:-4]
            self.assertTrue(os.path.exists(os.path.join(folder, 'png', name + '.png')), name)


class SlideNarrationTests(TestCase):
    """Inara's lecture follows each slide part by part, and each part names what the pen marks."""

    def test_narration_is_built_from_each_slide(self):
        deck = build_topic_deck(canonical(make_course('Graphical designing')))
        for slide in deck['slides_list']:
            segs = slide['narration_segments']
            self.assertTrue(segs, slide['title'])
            self.assertEqual(slide['narration'], " ".join(s['text'] for s in segs))
            for seg in segs:
                self.assertRegex(seg['target'], r'^[a-z0-9-]+$')
            if slide.get('teaching'):
                targets = [s['target'] for s in segs]
                for key in ('title', 'explanation', 'example', 'takeaway', 'image'):
                    self.assertIn(key, targets)
                for teacher_only in ('activity', 'question', 'tip'):
                    self.assertNotIn(teacher_only, targets)
                self.assertIn(slide['teaching']['example'], slide['narration'])
            if slide.get('visual_steps'):
                self.assertIn('step-0', [s['target'] for s in segs])

    def test_programming_lecture_keeps_slide_narration(self):
        course = make_course('Python Programming')
        student = User.objects.create_user('learner', password='x')
        with no_gemini():
            enrolment = fetch_and_enroll_student_in_level(
                student, CourseLevel.objects.get(parent_course=course, level='Beginner'))
        self.client.force_login(student)
        mine = DailyLesson.objects.get(generated_course=enrolment, day_number=1)
        with no_gemini():
            data = self.client.get(f'/api/v1/lessons/{mine.id}/').json()
        for slide in data['slides_list']:
            self.assertTrue(slide.get('narration_segments'), slide['title'])
            self.assertEqual(slide['narration'], " ".join(s['text'] for s in slide['narration_segments']))
            # None of the old generic template speech.
            self.assertNotIn('Netflix', slide['narration'])
            self.assertNotIn('warm welcome to Lecture', slide['narration'])

    def test_ai_text_updates_the_spoken_parts(self):
        from .teaching_content import enrich_deck_with_ai
        lesson = canonical(make_course('Data Analytics'))
        with no_gemini():
            lesson.presentation_data = build_topic_deck(lesson)
            lesson.save()
        points = [s for s in lesson.presentation_data['slides_list'] if s.get('point')]
        answer = {'points': [{'explanation': f'A clear explanation of {s["point"]} for everybody here.',
                              'key_ideas': [], 'example': 'A cricket scoreboard example', 'why_it_matters': 'W',
                              'takeaway': 'Remember it', 'image_query': 'cricket scoreboard'} for s in points],
                  'case': None}
        with patch('alvixapp.teaching_content.ai_teaching_content', return_value=answer):
            self.assertTrue(enrich_deck_with_ai(lesson.pk))
        lesson.refresh_from_db()
        first = next(s for s in lesson.presentation_data['slides_list'] if s.get('point'))
        example = next(s for s in first['narration_segments'] if s['target'] == 'example')
        self.assertIn('cricket scoreboard', example['text'])
        self.assertEqual(first['narration'], " ".join(s['text'] for s in first['narration_segments']))


class WebImageTests(TestCase):
    """Real pictures from the web (HTTP replaced by recorded answers: tests never use the network)."""

    WIKIMEDIA_ANSWER = {'query': {'pages': {
        '1': {'index': 1, 'title': 'File:MVVMPattern.png', 'imageinfo': [{
            'mime': 'image/png', 'width': 1200, 'thumburl': 'https://upload.wikimedia.org/thumb/mvvm.png',
            'descriptionurl': 'https://commons.wikimedia.org/wiki/File:MVVMPattern.png',
            'extmetadata': {'Artist': {'value': '<a href="x">Ugaya40</a>'},
                            'LicenseShortName': {'value': 'CC BY-SA 3.0'}}}]},
        '2': {'index': 2, 'title': 'File:Tiny.png', 'imageinfo': [{
            'mime': 'image/png', 'width': 40, 'thumburl': 'https://upload.wikimedia.org/thumb/tiny.png'}]},
    }}}

    def fake_get(self, answers):
        class Response:
            def __init__(self, data):
                self.data = data

            def raise_for_status(self):
                pass

            def json(self):
                return self.data
        calls = []

        def get(url, params=None, timeout=None, headers=None):
            calls.append((url, params))
            return Response(answers(url, params))
        return get, calls

    def test_wikimedia_result_keeps_credit_and_skips_tiny_images(self):
        from . import image_search
        get, _ = self.fake_get(lambda url, params: self.WIKIMEDIA_ANSWER)
        with patch.object(image_search.requests, 'get', get):
            found = image_search._wikimedia('MVVM architecture', 2)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['url'], 'https://upload.wikimedia.org/thumb/mvvm.png')
        self.assertEqual(found[0]['credit'], 'Ugaya40')
        self.assertEqual(found[0]['license'], 'CC BY-SA 3.0')

    def test_point_slides_get_real_pictures_when_course_is_generated(self):
        from . import image_search
        from .teaching_content import enrich_level_decks
        course = make_course('Mobile Application Development')
        level = CourseLevel.objects.get(parent_course=course, level='Intermediate')
        counter = {'n': 0}

        def answers(url, params):
            if 'wikimedia' not in url:
                return {'results': []}
            counter['n'] += 1
            page = dict(self.WIKIMEDIA_ANSWER['query']['pages']['1'])
            info = dict(page['imageinfo'][0], thumburl=f"https://upload.wikimedia.org/thumb/p{counter['n']}.png")
            page['imageinfo'] = [info]
            # A picture whose title matches what was searched (so it is about the point).
            page['title'] = 'File:' + params['gsrsearch'].split(' filetype:')[0] + '.png'
            return {'query': {'pages': {'1': page}}}
        get, calls = self.fake_get(answers)
        with no_gemini(), patch.object(image_search, 'search_images', wraps=image_search.search_images), \
                patch.object(image_search.search_images, 'allow_in_tests', True, create=True), \
                patch.object(image_search.requests, 'get', get):
            self.assertGreater(enrich_level_decks(level, use_ai=False), 0)
        lesson = DailyLesson.objects.get(course_level=level, generated_course__isnull=True, day_number=1)
        slides = lesson.presentation_data['slides_list']
        points = [s for s in slides if s.get('point')]
        self.assertTrue(points)
        urls = [s['image_url'] for s in points]
        self.assertTrue(all(u.startswith('https://upload.wikimedia.org/') for u in urls))
        self.assertEqual(len(urls), len(set(urls)))  # no picture twice in a lesson
        self.assertIn('CC BY-SA 3.0', points[0]['image_credit'])
        self.assertTrue(lesson.presentation_data['images_searched'])
        searched = [c[1]['gsrsearch'] for c in calls]
        self.assertTrue(any('mobile app' in q for q in searched), searched)
        tools = next(s for s in slides if s['type'] == 'tools')  # day 1: the practical tools
        self.assertIn('Android', tools['image_url'] + " ".join(t['name'] for t in tools['tools']))

    def test_no_picture_found_keeps_the_illustration(self):
        from .teaching_content import enrich_lesson_deck
        lesson = canonical(make_course('Graphical designing'))
        with no_gemini():
            enrich_lesson_deck(lesson.pk, use_ai=False)  # tests: search returns nothing
        lesson.refresh_from_db()
        point = next(s for s in lesson.presentation_data['slides_list'] if s.get('point'))
        self.assertIn('/static/images/topics/', point['image_url'])
        self.assertTrue(lesson.presentation_data['images_searched'])

    def test_search_phrases_go_from_specific_to_general(self):
        from .image_search import candidate_queries
        slide = {'point': 'Separating UI, state and data layers', 'teaching': {'image_query': 'MVVM diagram'}}
        queries = candidate_queries(slide, 'Mobile Application Development')
        self.assertEqual(queries[0], 'MVVM diagram')
        self.assertIn('Separating UI state diagram', queries)
        self.assertNotIn('mobile app', queries)

    def test_powerpoint_uses_the_web_picture(self):
        import io as _io
        from PIL import Image
        from pptx import Presentation
        from .ppt_generator import generate_lesson_ppt_bytes
        lesson = canonical(make_course('Data Analytics'))
        with no_gemini():
            lesson.presentation_data = build_topic_deck(lesson)
        for s in lesson.presentation_data['slides_list']:
            if s.get('point'):
                s['image_url'] = 'https://upload.wikimedia.org/thumb/chart.png'
                s['image_credit'] = 'Someone · CC BY 4.0 · Wikimedia Commons'
        lesson.save()
        buf = _io.BytesIO()
        Image.new('RGB', (40, 30), 'red').save(buf, 'PNG')
        with no_gemini(), patch('alvixapp.image_search.cached_image_bytes', return_value=buf.getvalue()), \
                patch('alvixapp.ppt_generator.ensure_lesson_audios', side_effect=lambda l, d, force=False: d):
            prs = Presentation(generate_lesson_ppt_bytes(lesson))
        texts = [sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame]
        self.assertTrue(any('CC BY 4.0' in t for t in texts))
        self.assertTrue(any(sh.shape_type == 13 for sl in prs.slides for sh in sl.shapes))


class PictureRelevanceTests(TestCase):
    def test_pictures_must_be_about_the_point(self):
        from .image_search import is_relevant, key_terms
        slide = {'point': 'View models and observable state', 'teaching': {'image_query': 'MVVM architecture diagram'}}
        terms = key_terms(slide, 'Mobile Application Development')
        self.assertFalse(is_relevant({'title': 'Wikipedia mobile app on three phones'}, terms))
        self.assertFalse(is_relevant({'title': 'Commons app error dialog'}, terms))
        self.assertTrue(is_relevant({'title': 'MVVMPattern'}, terms))
        self.assertFalse(is_relevant({'title': 'View of Lahore'}, terms))

    def test_never_searches_the_subject_alone(self):
        from .image_search import candidate_queries
        queries = candidate_queries({'point': 'Separating UI, state and data layers'}, 'Mobile Application Development')
        self.assertNotIn('mobile app', queries)

    def test_old_pictures_and_old_ai_text_are_redone(self):
        from .image_search import IMAGES_VERSION
        from .teaching_content import TEACHING_SCHEMA, enrich_lesson_deck, needs_enrichment
        lesson = canonical(make_course('Graphical designing'))
        with no_gemini():
            deck = build_topic_deck(lesson)
        point = next(s for s in deck['slides_list'] if s.get('point'))
        drawn = point['image_url']
        point.update({'web_image': {'url': 'https://x/phone.png'}, 'image_url': 'https://x/phone.png',
                      'drawn_image': [drawn, 'Page layout grid'], 'image_credit': 'Someone'})
        deck.update({'teaching_source': 'ai', 'images_searched': True})  # schema 1, images version 1
        lesson.presentation_data = deck
        lesson.save()
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'):
            self.assertTrue(needs_enrichment(deck))
        answer = {'points': [{'explanation': f'A clear explanation of {s["point"]} for every student here.',
                              'key_ideas': ['One', 'Two', 'Three'], 'example': 'E', 'why_it_matters': 'W',
                              'takeaway': 'T', 'image_query': 'q'}
                             for s in deck['slides_list'] if s.get('point')], 'case': None}
        with patch('alvixapp.teaching_content.ai_teaching_content', return_value=answer):
            self.assertTrue(enrich_lesson_deck(lesson.pk))
        lesson.refresh_from_db()
        pdata = lesson.presentation_data
        self.assertEqual(pdata['teaching_schema'], TEACHING_SCHEMA)
        self.assertEqual(pdata['images_version'], IMAGES_VERSION)
        point = next(s for s in pdata['slides_list'] if s.get('point'))
        self.assertEqual(point['image_url'], drawn)  # the unrelated phone picture is gone
        self.assertNotIn('image_credit', point)
        self.assertEqual(point['teaching']['key_ideas'], ['One', 'Two', 'Three'])


class TeachingPowerPointLayoutTests(TestCase):
    def build(self, title, mutate=None):
        from pptx import Presentation
        from .ppt_generator import generate_lesson_ppt_bytes
        lesson = canonical(make_course(title))
        with no_gemini():
            lesson.presentation_data = build_topic_deck(lesson)
        if mutate:
            mutate(lesson.presentation_data)
        lesson.save()
        with no_gemini(), patch('alvixapp.ppt_generator.ensure_lesson_audios', side_effect=lambda l, d, force=False: d):
            return Presentation(generate_lesson_ppt_bytes(lesson)), lesson

    def test_every_box_stays_inside_the_slide_and_above_the_footer(self):
        prs, lesson = self.build('Mobile Application Development')
        self.assertEqual(len(prs.slides), len(lesson.presentation_data['slides_list']))
        for number, slide in enumerate(prs.slides, start=1):
            for shape in slide.shapes:
                bottom = (shape.top + shape.height) / 914400
                right = (shape.left + shape.width) / 914400
                self.assertLessEqual(right, 13.34, (number, shape.name))
                if shape.top / 914400 < 6.9 and shape.height / 914400 < 7.4:  # not the footer or a background
                    self.assertLessEqual(bottom, 6.95, (number, shape.name, bottom))

    def test_no_empty_cards(self):
        def strip_why(pdata):
            for s in pdata['slides_list']:
                if s.get('teaching'):
                    s['teaching']['why_it_matters'] = ''
                    s['teaching']['key_ideas'] = []
        prs, _ = self.build('Mobile Application Development', strip_why)
        for slide in prs.slides:
            texts = [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
            self.assertFalse(any(t.strip().upper() == 'WHY IT MATTERS' for t in texts))

    def test_web_picture_credits_go_to_a_last_slide(self):
        def add_web_picture(pdata):
            for s in pdata['slides_list']:
                if s.get('point'):
                    s['image_credit'] = 'Ugaya40 · CC BY-SA 3.0 · Wikimedia Commons'
                    s['web_image'] = {'url': 'https://upload.wikimedia.org/x.png', 'source': 'https://commons.wikimedia.org/x'}
        prs, lesson = self.build('Mobile Application Development', add_web_picture)
        last = prs.slides[len(prs.slides) - 1]
        text = " ".join(sh.text_frame.text for sh in last.shapes if sh.has_text_frame)
        self.assertIn('Image credits', text)
        self.assertIn('CC BY-SA 3.0', text)
        for slide in list(prs.slides)[:-1]:
            body = " ".join(sh.text_frame.text for sh in slide.shapes if sh.has_text_frame)
            self.assertNotIn('Ugaya40', body)


class ToolsAndLectureScriptTests(TestCase):
    def test_first_lecture_of_every_tier_lists_the_practical_tools(self):
        course = make_course('Graphical designing')
        for level in ('Beginner', 'Intermediate', 'Advanced'):
            day1 = build_topic_deck(canonical(course, level=level, day=1))['slides_list']
            tools = [s for s in day1 if s['type'] == 'tools']
            self.assertEqual(len(tools), 1, level)
            self.assertTrue(all(t['name'] and t['use'] and t['price'] for t in tools[0]['tools']))
            self.assertIn('tool-0', [p['target'] for p in tools[0]['narration_segments']])
        names = {t['name'] for t in build_topic_deck(canonical(course, level='Beginner'))['slides_list'][2]['tools']}
        self.assertIn('Canva', names)
        day2 = build_topic_deck(canonical(course, day=2))['slides_list']
        self.assertFalse([s for s in day2 if s['type'] == 'tools'])

    def test_ai_script_gives_about_two_minutes_per_slide_and_keeps_pen_targets(self):
        from . import teaching_content
        lesson = canonical(make_course('Data Analytics'))
        with no_gemini():
            lesson.presentation_data = build_topic_deck(lesson)
            lesson.save()
        slides = lesson.presentation_data['slides_list']

        def fake_batch(api_key, ctx, batch, outline=''):
            data = {'slides': [{'slide_number': s['slide_number'],
                                'parts': [{'target': seg['target'],
                                           'text': " ".join(f"s{s['slide_number']}p{i}w{k}" for k in range(80)) + "."}
                                          for i, seg in enumerate(s['narration_segments'])]} for s in batch]}
            return teaching_content._valid_script(data, batch)
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), \
                patch('alvixapp.teaching_content.ai_teaching_content', return_value=None), \
                patch('alvixapp.teaching_content._script_batch', side_effect=fake_batch):
            self.assertTrue(teaching_content.enrich_lesson_deck(lesson.pk))
        lesson.refresh_from_db()
        for slide in lesson.presentation_data['slides_list']:
            self.assertGreaterEqual(len(slide['narration'].split()), teaching_content.SCRIPT_MIN_WORDS, slide['title'])
            self.assertEqual(slide['narration'], " ".join(p['text'] for p in slide['narration_segments']))
            self.assertEqual(slide.get('script_source'), 'ai')
        self.assertEqual(len(lesson.presentation_data['slides_list']), len(slides))

    def test_short_or_mismatched_scripts_are_rejected(self):
        from .teaching_content import _valid_script
        batch = [{'slide_number': 1, 'narration_segments': [{'target': 'title', 'text': 'x'}]}]
        self.assertEqual(_valid_script({'slides': [{'slide_number': 1, 'parts': [
            {'target': 'title', 'text': 'too short'}]}]}, batch), {})
        self.assertEqual(_valid_script({'slides': [{'slide_number': 1, 'parts': [  # different number of parts
            {'target': 'unknown', 'text': 'word ' * 150}, {'target': 'other', 'text': 'word ' * 150}]}]}, batch), {})
        ok = _valid_script({'slides': [{'slide_number': 1, 'parts': [
            {'target': 'title', 'text': 'word ' * 300}]}]}, batch)
        self.assertIn(1, ok)

    def test_tier_plans_are_fetched_in_parallel_when_ai_is_on(self):
        import threading
        from . import course_tier_service
        from .ai_services import get_curated_level_content_and_plan
        seen = set()
        all_three_running = threading.Barrier(3, timeout=10)  # passes only if the tiers run at once

        def fake_plan(admin_course, level_name, benchmark_name, course_type, use_ai=True, **kw):
            seen.add(threading.current_thread().name)
            all_three_running.wait()
            topics, plan = get_curated_level_content_and_plan(admin_course.title, level_name, course_type)
            return topics, plan, '', 'fake', ''
        course = AdminCourse.objects.create(title='Data Analytics', description='d')
        with patch('alvixapp.course_tier_service._gemini_key', return_value='k'), \
                patch('alvixapp.ai_services.generate_level_content_and_plan_with_ai', side_effect=fake_plan):
            plans = course_tier_service._prefetch_tier_plans(course, 'Mixed')
        self.assertEqual(set(plans), {'Beginner', 'Intermediate', 'Advanced'})
        self.assertGreater(len(seen), 1)  # several worker threads, not one after another


class DeployRepairTests(TestCase):
    def test_old_three_part_lectures_become_twelve_distinct_lectures(self):
        from io import StringIO
        from django.core.management import call_command
        course = make_course('Mobile Application Development')
        level = CourseLevel.objects.get(parent_course=course, level='Intermediate')
        # Old live data: three days per topic ("Part 1 of 3") and built by older rules.
        for lesson in DailyLesson.objects.filter(course_level=level, generated_course__isnull=True):
            lesson.title = f"Day {lesson.day_number}: App Architecture: MVVM & State Management - Part 1 of 3"
            lesson.save()
        CourseLevel.objects.filter(pk=level.pk).update(curriculum_version=1)
        student = User.objects.create_user('learner', password='x')
        with no_gemini():
            enrolment = fetch_and_enroll_student_in_level(student, level)
        day1 = DailyLesson.objects.get(generated_course=enrolment, day_number=1)
        day1.is_completed, day1.watch_time_seconds = True, 120
        day1.save()

        with no_gemini():
            call_command('rebuild_tier_content', '--stale-only', '--no-ai', stdout=StringIO())

        titles = list(DailyLesson.objects.filter(course_level=level, generated_course__isnull=True)
                      .order_by('day_number').values_list('title', flat=True))
        self.assertEqual(len(set(titles)), 12, titles)
        mine = list(DailyLesson.objects.filter(generated_course=enrolment).order_by('day_number')
                    .values_list('title', flat=True))
        self.assertEqual(mine, titles)  # the student's course matches the admin's
        day1.refresh_from_db()
        self.assertTrue(day1.is_completed)
        self.assertEqual(day1.watch_time_seconds, 120)


class AdminModulesMatchStudentCourseTests(TestCase):
    """The admin's modules of a tier are exactly what students of that tier study."""

    def setUp(self):
        self.admin = User.objects.create_superuser('boss', 'boss@example.com', 'x')

    def strip_module_number(self, title):
        import re
        return re.sub(r'^Module\s*\d+\s*:\s*', '', title)

    def test_admin_modules_are_the_students_topics_and_lectures(self):
        for title in ('Mobile Application Development', 'Graphical designing', 'Python Programming', 'Cooking Basics'):
            course = make_course(title)
            for level in CourseLevel.objects.filter(parent_course=course):
                student = User.objects.create_user(f's{level.pk}', password='x')
                with no_gemini():
                    fetch_and_enroll_student_in_level(student, level)
                admin_client, student_client = self.client_class(), self.client_class()
                admin_client.force_login(self.admin)
                student_client.force_login(student)
                with no_gemini():
                    admin = admin_client.get(f'/api/v1/admin-courses/levels/{level.slug}/').json()
                    mine = student_client.get('/api/v1/learning/course-content/').json()

                student_lectures = [l['title'] for l in mine['lessons']]
                admin_lectures = [l['title'] for m in admin['modules'] for l in m['lessons']]
                self.assertEqual(admin_lectures, student_lectures, (title, level.level))
                admin_topics = [self.strip_module_number(m['title']) for m in admin['modules']]
                student_topics = [t['title'] for t in mine['content_topics']]
                self.assertEqual(admin_topics, [t for t in student_topics if t in admin_topics], (title, level.level))
                self.assertEqual(len(admin_topics), len(set(admin_topics)))  # no duplicate modules
                # Each day in the admin list names the module (topic) it belongs to.
                for day in admin['daily_lessons']:
                    owner = next(m for m in admin['modules'] if day['title'] in [l['title'] for l in m['lessons']])
                    self.assertEqual(day['module_title'], owner['title'])
                # The student's course is the tier they chose.
                self.assertEqual(mine['active_course']['level'], level.level)

    def test_course_page_lists_each_tiers_modules_once_and_in_order(self):
        course = make_course('Data Analytics')
        client = self.client_class()
        client.force_login(self.admin)
        with no_gemini():
            data = client.get(f'/api/v1/admin-courses/courses/{course.slug}/').json()
        self.assertEqual(len(data['course_tiers']), 3)
        for tier in data['course_tiers']:
            module_lectures = [l['title'] for m in tier['modules'] for l in m['lessons']]
            level = CourseLevel.objects.get(parent_course=course, level=tier['level'])
            self.assertEqual(module_lectures, list(DailyLesson.objects.filter(
                course_level=level, generated_course__isnull=True).order_by('day_number').values_list('title', flat=True)))
            titles = [m['title'] for m in tier['modules']]
            self.assertEqual(len(titles), len(set(titles)), tier)
            numbers = [int(t.split(':')[0].replace('Module', '').strip()) for t in titles]
            self.assertEqual(numbers, sorted(numbers))

    def test_generating_twice_never_duplicates_modules(self):
        from .deep_curriculum_service import generate_deep_university_curriculum
        from .models import CourseModule, PresentationSlide
        course = make_course('Data Analytics')
        level = CourseLevel.objects.get(parent_course=course, level='Beginner')
        count = CourseModule.objects.filter(course_level=level).count()
        self.assertGreater(count, 0)
        # The situation that used to add a second set: modules exist, curriculum slides missing.
        PresentationSlide.objects.filter(course_level=level, daily_lesson__isnull=True).delete()
        generate_deep_university_curriculum(level, force=False, use_ai=False)
        generate_deep_university_curriculum(level, force=False, use_ai=False)
        generate_deep_university_curriculum(level, force=True, use_ai=False)
        self.assertEqual(CourseModule.objects.filter(course_level=level).count(), count)

    def test_migration_removes_existing_duplicates(self):
        import importlib
        from django.apps import apps
        from .models import CourseModule
        course = make_course('Data Analytics')
        level = CourseLevel.objects.get(parent_course=course, level='Beginner')
        originals = list(CourseModule.objects.filter(course_level=level).order_by('order'))
        for module in originals:  # a second copy of every module, as the race produced
            CourseModule.objects.create(course_level=level, admin_course=course, order=module.order, title=module.title)
        migration = importlib.import_module('alvixapp.migrations.0019_remove_duplicate_course_modules')
        migration.remove_duplicates(apps, None)
        kept = list(CourseModule.objects.filter(course_level=level).order_by('order'))
        self.assertEqual([m.pk for m in kept], [m.pk for m in originals])

    def test_new_plan_rebuilds_modules_to_match(self):
        from .models import CourseModule
        course = make_course('Graphical designing')
        level = CourseLevel.objects.get(parent_course=course, level='Advanced')
        CourseModule.objects.filter(course_level=level).update(title='Old module')
        DailyLesson.objects.filter(course_level=level, generated_course__isnull=True).update(title='Old lecture')
        with no_gemini():
            create_course_tiers_and_curriculum(course)
        titles = set(CourseModule.objects.filter(course_level=level).values_list('title', flat=True))
        self.assertNotIn('Old module', titles)


class TwentyMinuteLectureTests(TestCase):
    def test_lecture_is_over_twenty_minutes_with_200_plus_words_a_slide(self):
        from . import teaching_content
        lesson = canonical(make_course('Mobile Application Development'))
        with no_gemini():
            lesson.presentation_data = build_topic_deck(lesson)
            lesson.save()
        calls = {'n': 0}

        def fake_batch(api_key, ctx, batch, outline=''):
            calls['n'] += 1
            # First try: the first slide comes back too short; the retry fixes it.
            data = {'slides': []}
            for s in batch:
                n = 20 if (calls['n'] == 1 and s is batch[0]) else 340
                per_part = max(1, n // len(s['narration_segments']))
                data['slides'].append({'slide_number': s['slide_number'], 'parts': [
                    {'target': seg['target'], 'text': " ".join(f"s{s['slide_number']}p{j}w{k}" for k in range(per_part)) + "."}
                    for j, seg in enumerate(s['narration_segments'])]})
            return teaching_content._valid_script(data, batch)
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), \
                patch('alvixapp.teaching_content.ai_teaching_content', return_value=None), \
                patch('alvixapp.teaching_content._script_batch', side_effect=fake_batch):
            teaching_content.enrich_lesson_deck(lesson.pk)
        lesson.refresh_from_db()
        pdata = lesson.presentation_data
        for slide in pdata['slides_list']:
            self.assertGreaterEqual(len(slide['narration'].split()), 200, slide['title'])
            self.assertEqual(slide['concept_explanation'], slide['narration'])  # explanation panel
        self.assertGreater(teaching_content.lecture_minutes(pdata), 20)
        self.assertEqual(pdata['script_version'], teaching_content.SCRIPT_VERSION)


class LectureLengthWithoutAITests(TestCase):
    def test_built_in_placeholder_never_repeats_a_sentence_or_uses_stock_advice(self):
        import re
        for title in ('AI & Machine Learning', 'Graphical designing'):
            course = make_course(title)
            for day in (1, 6):
                slides = build_topic_deck(canonical(course, day=day))['slides_list']
                seen = set()
                for s in slides:
                    self.assertEqual(s['narration'], " ".join(p['text'] for p in s['narration_segments']))
                    self.assertNotIn('in your own words', s['narration'])
                    for sentence in re.split(r'(?<=[.!?])\s+', s['narration']):
                        key = re.sub(r'[^a-z0-9]+', ' ', sentence.lower()).strip()
                        if len(key.split()) > 3:
                            self.assertNotIn(key, seen, (title, day, s['title']))
                            seen.add(key)

    def test_renamed_ai_parts_are_matched_by_position(self):
        from .teaching_content import _valid_script
        batch = [{'slide_number': 4, 'narration_segments': [{'target': 'title', 'text': 'a'},
                                                            {'target': 'explanation', 'text': 'b'}]}]
        got = _valid_script({'slides': [{'slide_number': 4, 'parts': [
            {'target': 'heading', 'text': 'word ' * 150}, {'target': 'body', 'text': 'word ' * 150}]}]}, batch)
        self.assertEqual([p['target'] for p in got[4]], ['title', 'explanation'])



class ExplanationPerSlideTests(TestCase):
    def test_explanation_panel_shows_what_inara_says(self):
        for title in ('AI & Machine Learning', 'Mobile Application Development'):
            course = make_course(title)
            for day in (1, 4, 12):
                for slide in build_topic_deck(canonical(course, day=day))['slides_list']:
                    self.assertEqual(slide['concept_explanation'], slide['narration'])

    def test_important_points_slide_explains_each_point_and_follows_ai_text(self):
        from .lecture_deck import apply_teaching_content, lesson_context
        lesson = canonical(make_course('Data Analytics'), day=2)
        deck = build_topic_deck(lesson)
        slide = next(s for s in deck['slides_list'] if s.get('explained_points'))
        self.assertEqual(len(slide['explained_points']), 4)
        self.assertTrue(all(p['point'] and p['detail'] for p in slide['explained_points']))
        points = [s for s in deck['slides_list'] if s.get('point')]
        answer = {'points': [{'heading': f'Heading {i}', 'explanation': 'A long enough explanation of this part for students.',
                              'key_ideas': ['Idea A', 'Idea B'], 'example': 'E', 'why_it_matters': 'W',
                              'takeaway': 'T', 'image_query': 'q'} for i, _ in enumerate(points)], 'case': None}
        apply_teaching_content(deck, answer, lesson_context(lesson))
        slide = next(s for s in deck['slides_list'] if s.get('explained_points'))
        self.assertEqual([p['point'] for p in slide['explained_points']], ['Heading 0', 'Heading 1', 'Heading 2', 'Heading 3'])
        self.assertIn('Idea A', slide['explained_points'][0]['detail'])
        self.assertIn('kp-0', [p['target'] for p in slide['narration_segments']])



class DedupeAndPrepareTests(TestCase):
    def test_a_lecture_never_repeats_a_sentence(self):
        from .lecture_deck import dedupe_lecture
        slides = [
            {'narration_segments': [{'target': 'title', 'text': 'Welcome to the class. Here is the first idea of today.'}]},
            {'narration_segments': [{'target': 'title', 'text': 'Here is the first idea of today. A brand new point is here.'}]},
        ]
        dedupe_lecture(slides)
        self.assertEqual(slides[1]['narration'], 'A brand new point is here.')
        self.assertEqual(slides[1]['concept_explanation'], slides[1]['narration'])

    def test_prepare_lectures_writes_ai_lectures_for_all_tiers(self):
        from io import StringIO
        from django.core.management import call_command
        from . import teaching_content
        course = make_course('Data Analytics')

        def fake_batch(api_key, ctx, batch, outline=''):
            self.assertIn('1.', outline)  # Gemini sees the whole lecture outline
            data = {'slides': [{'slide_number': s['slide_number'], 'parts': [
                {'target': seg['target'], 'text': " ".join(f"d{ctx['day']}s{s['slide_number']}p{i}w{k}" for k in range(90)) + "."}
                for i, seg in enumerate(s['narration_segments'])]} for s in batch]}
            return teaching_content._valid_script(data, batch)

        def fake_content(ctx, points):
            return {'points': [{'heading': f"Day {ctx['day']} part {i}",
                                'explanation': f"Explanation of {p} for every student here.",
                                'key_ideas': [f"Idea {i}"], 'example': f"Example {i}", 'why_it_matters': 'W',
                                'takeaway': f"T{i}", 'image_query': 'q'} for i, p in enumerate(points)], 'case': None}
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), \
                patch('alvixapp.teaching_content.ai_teaching_content', side_effect=fake_content), \
                patch('alvixapp.teaching_content._script_batch', side_effect=fake_batch):
            out = StringIO()
            call_command('prepare_lectures', '--course', 'Data Analytics', stdout=out)
            self.assertIn('lecture(s) updated', out.getvalue())
            again = StringIO()
            call_command('prepare_lectures', '--course', 'Data Analytics', stdout=again)
        self.assertIn('All lectures are prepared', again.getvalue())
        for lesson in DailyLesson.objects.filter(course_level__parent_course=course, generated_course__isnull=True):
            slides = lesson.presentation_data['slides_list']
            self.assertTrue(all(s.get('script_source') == 'ai' for s in slides), lesson.title)
            self.assertTrue(all(len(s['narration'].split()) >= 200 for s in slides), lesson.title)



class TutorStructureTests(TestCase):
    def test_every_lecture_has_definition_how_it_works_types_and_examples(self):
        lesson = canonical(make_course('Mobile Application Development'), day=2)
        titles = [s['title'] for s in build_topic_deck(lesson)['slides_list'] if s.get('point')]
        self.assertEqual(len(titles), 4)
        self.assertIn('Definition and key points', titles[0])
        self.assertIn('works', titles[1])
        self.assertIn('Types of', titles[2])
        self.assertIn('examples', titles[3])

    def test_gemini_is_asked_to_teach_like_a_tutor(self):
        from . import teaching_content
        from .lecture_deck import lesson_context
        captured = {}

        class FakeModels:
            def generate_content(self, model, contents, config):
                captured['prompt'] = contents
                raise RuntimeError('offline')

        class FakeClient:
            def __init__(self, **kwargs):
                self.models = FakeModels()
        lesson = canonical(make_course('Data Analytics'))
        ctx = lesson_context(lesson)
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), patch('google.genai.Client', FakeClient):
            teaching_content.ai_teaching_content(ctx, ctx['focus'])
        for words in ('Definition and key points', 'How it works', 'Types', 'Real-world examples'):
            self.assertIn(words, captured['prompt'])
