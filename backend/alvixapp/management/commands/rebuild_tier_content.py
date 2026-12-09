"""Rebuild the content of course tiers with the current tier rules.

Each tier gets topics that are specific to its course and to its benchmark university
(Beginner: ETH Zurich, Intermediate: Imperial College London, Advanced: MIT).

For every tier it rebuilds, in order (`course_tier_service.rebuild_level`), then prepares each
lesson's lecture slides with real pictures from the web (and Gemini text unless --no-ai):
- the tier's topics and the admin's ("canonical") day lessons, assignments and quizzes;
- the tier's modules, academic lessons and curriculum slides, built from those topics;
- every enrolled student's copy (title, text, slides, and the assignment/quiz of days the
  student has not submitted yet).

What it never touches: enrolments, completion, watch time, quiz/assignment submissions,
certificates, and uploaded PPTs.

`--stale-only` rebuilds only tiers built by older tier rules (`CourseLevel.curriculum_version`);
the Docker start command runs it in the background on every deploy, so it does nothing once all
tiers are current.

Examples:
    python manage.py rebuild_tier_content --dry-run
    python manage.py rebuild_tier_content --no-ai
    python manage.py rebuild_tier_content --course "Graphic"
    python manage.py rebuild_tier_content --stale-only --no-ai
"""
import argparse

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from alvixapp.ai_services import get_curated_level_content_and_plan
from alvixapp.course_tier_service import CURRICULUM_VERSION, create_course_tiers_and_curriculum, rebuild_level
from alvixapp.models import AdminCourse, CourseLevel
from alvixapp.tier_curriculum import TIER_ORDER, course_domain, tier_profile


class Command(BaseCommand):
    help = "Regenerate course- and university-specific content for course tiers."

    def add_arguments(self, parser):
        parser.add_argument('--course', help="Only courses whose id, slug or title matches this value.")
        parser.add_argument('--no-ai', action='store_true', help="Use the built-in curriculum, never Gemini.")
        parser.add_argument('--stale-only', action='store_true',
                            help="Only tiers built by older tier rules (nothing to do once all are current).")
        parser.add_argument('--dry-run', action='store_true', help="Show the topics per tier and change nothing.")
        # Accepted for old instructions: a rebuild now always covers modules/slides and students.
        parser.add_argument('--deep', action='store_true', help=argparse.SUPPRESS)
        parser.add_argument('--include-students', action='store_true', help=argparse.SUPPRESS)

    def handle(self, *args, **opts):
        courses = AdminCourse.objects.all().order_by('id')
        if opts['course']:
            value = opts['course'].strip()
            match = Q(slug=value) | Q(title__icontains=value)
            if value.isdigit():
                match |= Q(pk=int(value))
            courses = courses.filter(match)
        if opts['stale_only']:
            courses = courses.filter(course_levels__curriculum_version__lt=CURRICULUM_VERSION).distinct()
            if not courses.exists():
                self.stdout.write("All course tiers are current.")
                return
        elif not courses.exists():
            raise CommandError("No course matches.")

        use_ai = not opts['no_ai']
        for course in courses:
            self.stdout.write(self.style.MIGRATE_HEADING(
                f"\n{course.title}  (subject area: {course_domain(course.title) or 'general'})"))
            if opts['dry_run']:
                self._preview(course)
                continue
            if not course.course_levels.exists():
                create_course_tiers_and_curriculum(course, use_ai=use_ai)
            levels = CourseLevel.objects.filter(parent_course=course).select_related('parent_course').order_by('id')
            if opts['stale_only']:
                levels = levels.filter(curriculum_version__lt=CURRICULUM_VERSION)
            for level in levels:
                try:
                    rebuild_level(level, use_ai=use_ai, prepare_slides='now')
                except Exception as exc:  # one broken tier must not stop the others
                    self.stderr.write(self.style.ERROR(f"  [{level.level}] failed: {exc}"))
                    continue
                level.refresh_from_db()
                self.stdout.write(f"  [{level.level}] {level.benchmark}, "
                                  f"{level.enrolled_students.count()} student(s) updated")
                for topic in level.content_topics or []:
                    self.stdout.write(f"      - {topic.get('title')}")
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
