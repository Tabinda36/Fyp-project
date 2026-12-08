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

    def test_days_sharing_a_topic_have_different_points(self):
        course = make_course('Data Analytics')
        day1, day2 = canonical(course, day=1), canonical(course, day=2)
        self.assertEqual(lesson_topic_name(day1.title), lesson_topic_name(day2.title))
        self.assertIn('Part 1 of', day1.title)
        self.assertNotEqual(day1.content, day2.content)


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
            for point in slides[0]['key_points']:  # the day's points
                self.assertIn(point, titles, (title, point))
            self.assertTrue(any(s['type'] == 'quiz' for s in slides), title)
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

