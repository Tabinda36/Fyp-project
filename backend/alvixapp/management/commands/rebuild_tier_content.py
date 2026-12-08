"""Rebuild the content of every course tier with the current tier rules.

Each tier gets topics that are specific to its course and to its benchmark university
(Beginner: ETH Zurich, Intermediate: Imperial College London, Advanced: MIT).

What it changes:
- The tier's topics and the admin's template ("canonical") day lessons, assignments and quizzes.
- With --deep: the tier's template modules, academic lessons and slides.
- With --include-students: the title, text, assignment and quiz of students' copies of each day.

What it never touches: enrolments, completion, watch time, quiz/assignment submissions,
certificates, and uploaded PPTs.

Examples:
    python manage.py rebuild_tier_content --dry-run
    python manage.py rebuild_tier_content
    python manage.py rebuild_tier_content --course "Graphic" --deep --include-students
"""
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from alvixapp.ai_services import get_curated_level_content_and_plan
from alvixapp.course_tier_service import create_course_tiers_and_curriculum
from alvixapp.models import (
    AdminCourse, CourseLevel, CourseModule, DailyLesson, GeneratedCourse, LessonTask, PresentationSlide,
)
from alvixapp.tier_curriculum import TIER_ORDER, course_domain, tier_profile


class Command(BaseCommand):
    help = "Regenerate course- and university-specific content for every course tier."

    def add_arguments(self, parser):
        parser.add_argument('--course', help="Only courses whose id, slug or title matches this value.")
        parser.add_argument('--no-ai', action='store_true', help="Use the built-in curriculum, never Gemini.")
        parser.add_argument('--deep', action='store_true',
                            help="Also rebuild the tier's template modules, academic lessons and slides.")
        parser.add_argument('--include-students', action='store_true',
                            help="Also refresh students' lesson text, assignments and quizzes (progress is kept).")
        parser.add_argument('--dry-run', action='store_true', help="Show the topics per tier and change nothing.")

    def handle(self, *args, **opts):
        courses = AdminCourse.objects.all().order_by('id')
        if opts['course']:
            value = opts['course'].strip()
            match = Q(slug=value) | Q(title__icontains=value)
            if value.isdigit():
                match |= Q(pk=int(value))
            courses = courses.filter(match)
        if not courses.exists():
            raise CommandError("No course matches.")

        use_ai = not opts['no_ai']
        for course in courses:
            self.stdout.write(self.style.MIGRATE_HEADING(
                f"\n{course.title}  (subject area: {course_domain(course.title) or 'general'})"))
            if opts['dry_run']:
                self._preview(course)
                continue

            create_course_tiers_and_curriculum(course, use_ai=use_ai)
            for level in CourseLevel.objects.filter(parent_course=course):
                if opts['deep']:
                    self._rebuild_deep(level, use_ai)
                students = 0
                if opts['include_students']:
                    students = self._refresh_students(level)
                topics = [t.get('title') for t in level.content_topics or []]
                note = f", {students} student lesson(s) refreshed" if opts['include_students'] else ''
                self.stdout.write(f"  [{level.level}] {level.benchmark}{note}")
                for title in topics:
                    self.stdout.write(f"      - {title}")
        self.stdout.write(self.style.SUCCESS("\nDone."))

    def _preview(self, course):
        seen = {}
        for level_name in TIER_ORDER:
            topics, _ = get_curated_level_content_and_plan(course.title, level_name, course.course_type or 'Mixed')
            titles = [t['title'] for t in topics]
            repeats = [t for t in titles if t in seen]
            profile = tier_profile(level_name)
            self.stdout.write(f"  [{level_name}] {profile['university']} ({profile['country']})")
            for title in titles:
                self.stdout.write(f"      - {title}")
            if repeats:
                self.stdout.write(self.style.WARNING(f"      repeats another tier: {repeats}"))
            seen.update({t: level_name for t in titles})

    def _rebuild_deep(self, level, use_ai):
        from alvixapp.deep_curriculum_service import generate_deep_university_curriculum
        # Template material only: student slide copies hang off their own day lessons, and student
        # lessons merely lose their link to the old template module until re-linked below.
        CourseModule.objects.filter(course_level=level).delete()
        PresentationSlide.objects.filter(course_level=level).filter(
            Q(daily_lesson__isnull=True) | Q(daily_lesson__generated_course__isnull=True)).delete()
        generate_deep_university_curriculum(level, force=False, use_ai=use_ai)
        canonical = {
            lesson.day_number: lesson
            for lesson in DailyLesson.objects.filter(course_level=level, generated_course__isnull=True)
        }
        for lesson in DailyLesson.objects.filter(course_level=level, generated_course__isnull=False):
            source = canonical.get(lesson.day_number)
            if source and (lesson.module_id is None or lesson.academic_lesson_id is None):
                lesson.module_id, lesson.academic_lesson_id = source.module_id, source.academic_lesson_id
                lesson.save(update_fields=['module', 'academic_lesson'])

    def _refresh_students(self, level):
        canonical = {
            lesson.day_number: lesson
            for lesson in DailyLesson.objects.filter(course_level=level, generated_course__isnull=True)
            .select_related('task')
        }
        refreshed = 0
        for lesson in DailyLesson.objects.filter(course_level=level, generated_course__isnull=False):
            source = canonical.get(lesson.day_number)
            if not source:
                continue
            lesson.title, lesson.content = source.title, source.content
            lesson.save(update_fields=['title', 'content'])
            task = getattr(source, 'task', None)
            if task:
                LessonTask.objects.update_or_create(lesson=lesson, defaults={
                    'assignment_question': task.assignment_question,
                    'assignment_data': task.assignment_data,
                    'quiz_data': task.quiz_data,
                })
            refreshed += 1
        GeneratedCourse.objects.filter(course_level=level).update(content_topics=level.content_topics)
        return refreshed
