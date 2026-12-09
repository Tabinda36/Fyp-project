"""Tier content: distinct per tier, specific to the course, tied to its benchmark university."""
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from .ai_services import UNIVERSITY_LEVEL_TOPICS, get_curated_level_content_and_plan
from .course_tier_service import create_course_tiers_and_curriculum, fetch_and_enroll_student_in_level
from .models import AdminCourse, CourseLevel, CourseModule, DailyLesson, LessonTask, QuizSubmission
from .tier_curriculum import (
    DOMAIN_TIER_TOPICS, TIER_ORDER, TIER_PROFILES, course_domain, domain_tier_topics,
)

CS_TITLES = {t['title'] for level in UNIVERSITY_LEVEL_TOPICS.values() for t in level}

COURSES = [
    'Full-Stack Web Development', 'Artificial Intelligence & Automation', 'Python Programming',
    'Graphical designing', 'Data Analytics ', 'Mobile Application Development', 'UnEthical Hacking ',
    'Data Structures & Algorithms', 'Software Design & Architecture', 'Cooking Basics',
]


def no_gemini():
    return patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='')


class TierProfileTests(TestCase):
    def test_three_top_universities_from_three_countries(self):
        self.assertEqual([TIER_PROFILES[t]['university'] for t in TIER_ORDER],
                         ['ETH Zurich', 'Imperial College London', 'MIT'])
        self.assertEqual(len({p['country'] for p in TIER_PROFILES.values()}), 3)
        self.assertEqual(TIER_PROFILES['Advanced']['qs_rank'], 1)
        self.assertEqual(TIER_PROFILES['Intermediate']['qs_rank'], 2)


class TierTopicTests(TestCase):
    def test_course_domains(self):
        self.assertEqual(course_domain('Graphical designing'), 'design')
        self.assertEqual(course_domain('Mobile Application Development'), 'mobile')
        self.assertEqual(course_domain('Data Analytics'), 'data')
        self.assertEqual(course_domain('Data Structures & Algorithms'), 'cs')
        self.assertEqual(course_domain('Software Design & Architecture'), 'software_design')
        self.assertEqual(course_domain('Full Stack Web Engineering'), 'web')
        self.assertEqual(course_domain('UnEthical Hacking'), 'security')
        self.assertIsNone(course_domain('Cooking Basics'))

    def test_every_domain_has_well_formed_tiers(self):
        for domain, tiers in DOMAIN_TIER_TOPICS.items():
            self.assertEqual(set(tiers), set(TIER_ORDER), domain)
            for level, topics in tiers.items():
                self.assertGreaterEqual(len(topics), 3, (domain, level))
                for topic in topics:
                    self.assertTrue(4 <= len(topic['bullets']) <= 8, (domain, level, topic['title']))

    def test_tiers_never_repeat_a_topic(self):
        for course in COURSES:
            seen = set()
            for level in TIER_ORDER:
                topics, plan = get_curated_level_content_and_plan(course, level, 'Mixed')
                titles = {t['title'] for t in topics}
                self.assertFalse(titles & seen, (course, level, titles & seen))
                seen |= titles
                self.assertEqual(len(plan), 12)

    def test_non_cs_courses_get_their_own_subject_not_cs_topics(self):
        for course in COURSES:
            if course_domain(course) == 'cs':
                continue
            for level in TIER_ORDER:
                titles = {t['title'] for t in get_curated_level_content_and_plan(course, level)[0]}
                self.assertFalse(titles & CS_TITLES, (course, level))
        design = [t['title'] for t in domain_tier_topics('Graphical designing', 'Beginner')]
        self.assertIn('Colour Theory', design)

    def test_lesson_text_names_the_tier_university(self):
        for level in TIER_ORDER:
            _, plan = get_curated_level_content_and_plan('Data Analytics', level)
            self.assertIn(f"{TIER_PROFILES[level]['university']} benchmark", plan[0]['content'])

    def test_ai_prompt_carries_university_style_and_tier_boundaries(self):
        from . import ai_services
        captured = {}

        class FakeModels:
            def generate_content(self, model, contents, config):
                captured['prompt'] = contents
                raise RuntimeError('offline')

        class FakeClient:
            def __init__(self, **kwargs):
                self.models = FakeModels()

        course = AdminCourse.objects.create(title='Graphical designing', description='d')
        with patch('alvixapp.ai_helpers.get_gemini_api_key', return_value='k'), \
                patch.object(ai_services.genai, 'Client', FakeClient):
            topics, *_ = ai_services.generate_level_content_and_plan_with_ai(
                course, 'Intermediate', 'Imperial College London / Data structures & logic')
        prompt = captured['prompt']
        self.assertIn('Imperial College London (United Kingdom, QS World University Rankings 2027 #2)', prompt)
        self.assertIn('Cover ONLY the Intermediate scope', prompt)
        self.assertIn('ETH Zurich', prompt)
        self.assertIn('MIT', prompt)
        # The AI failed, so the course-specific fallback was used.
        self.assertIn('Layout Systems & Grids', [t['title'] for t in topics])


class RebuildTierContentCommandTests(TestCase):
    def setUp(self):
        self.course = AdminCourse.objects.create(title='Graphical designing', description='Design course')
        # Build the course the old way (CS topics whatever the subject), as saved courses still have it.
        with no_gemini(), patch('alvixapp.tier_curriculum.domain_tier_topics', return_value=None):
            create_course_tiers_and_curriculum(self.course)
        self.level = CourseLevel.objects.get(parent_course=self.course, level='Beginner')
        self.student = User.objects.create_user('learner', password='x')
        with no_gemini():
            self.enrolment = fetch_and_enroll_student_in_level(self.student, self.level)
        self.student_day1 = DailyLesson.objects.get(generated_course=self.enrolment, day_number=1)
        self.student_day1.is_completed = True
        self.student_day1.watch_time_seconds = 240
        self.student_day1.save()
        QuizSubmission.objects.create(user=self.student, lesson=self.student_day1, score=3, percentage=100)

    def run_command(self, *args):
        out = StringIO()
        with no_gemini():
            call_command('rebuild_tier_content', '--no-ai', *args, stdout=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        before = list(DailyLesson.objects.values_list('title', flat=True).order_by('id'))
        out = self.run_command('--dry-run')
        self.assertIn('Colour Theory', out)
        self.assertEqual(before, list(DailyLesson.objects.values_list('title', flat=True).order_by('id')))

    def test_rebuild_updates_content_and_keeps_student_progress(self):
        out = self.run_command('--course', 'Graphical', '--deep', '--include-students')
        self.assertIn('ETH Zurich', out)

        self.level.refresh_from_db()
        topics = [t['title'] for t in self.level.content_topics]
        self.assertIn('Colour Theory', topics)
        self.assertFalse(set(topics) & CS_TITLES)

        canonical = DailyLesson.objects.get(course_level=self.level, generated_course__isnull=True, day_number=1)
        self.assertIn('Topic: Elements & Principles of Design', canonical.content)
        modules = list(CourseModule.objects.filter(course_level=self.level).values_list('title', flat=True))
        self.assertTrue(modules and all('Memory' not in m for m in modules), modules)

        self.student_day1.refresh_from_db()
        self.assertEqual(self.student_day1.title, canonical.title)
        self.assertTrue(self.student_day1.is_completed)
        self.assertEqual(self.student_day1.watch_time_seconds, 240)
        self.assertTrue(QuizSubmission.objects.filter(lesson=self.student_day1, score=3).exists())
        self.enrolment.refresh_from_db()
        self.assertEqual(self.enrolment.content_topics, self.level.content_topics)

    def test_submitted_day_keeps_the_quiz_the_student_answered(self):
        answered = self.student_day1.task.quiz_data
        self.run_command('--course', str(self.course.pk))
        self.student_day1.refresh_from_db()
        canonical = DailyLesson.objects.get(course_level=self.level, generated_course__isnull=True, day_number=1)
        self.assertEqual(self.student_day1.title, canonical.title)
        self.assertEqual(LessonTask.objects.get(lesson=self.student_day1).quiz_data, answered)
        day2 = DailyLesson.objects.get(generated_course=self.enrolment, day_number=2)
        canonical2 = DailyLesson.objects.get(course_level=self.level, generated_course__isnull=True, day_number=2)
        self.assertEqual(day2.task.quiz_data, canonical2.task.quiz_data)

    def test_stale_only_rebuilds_old_tiers_once(self):
        CourseLevel.objects.filter(parent_course=self.course).update(curriculum_version=0)
        out = self.run_command('--stale-only')
        self.assertIn('ETH Zurich', out)
        self.assertFalse(CourseLevel.objects.filter(curriculum_version=0).exists())
        self.assertIn('All course tiers are current', self.run_command('--stale-only'))

