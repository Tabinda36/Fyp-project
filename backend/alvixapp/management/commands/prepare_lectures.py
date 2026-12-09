"""Prepares every admin lecture in advance, so students never wait for it: the slides, Gemini's
slide text and full spoken lecture (Inara is the teacher), and real pictures.

Only lectures that still need something are touched (built-in text, an older script, pictures
not searched yet, or slides from older rules). The first lecture of every tier comes first. The
Docker start command runs it in the background after every deploy.

    python manage.py prepare_lectures
    python manage.py prepare_lectures --course "Graphic"
"""
from django.core.management.base import BaseCommand
from django.db.models import Q

from alvixapp.lecture_deck import deck_is_current
from alvixapp.models import CourseLevel, DailyLesson
from alvixapp.teaching_content import enrich_levels_decks, needs_enrichment


class Command(BaseCommand):
    help = "Prepare all lectures (AI text, spoken lecture and pictures) in advance."

    def add_arguments(self, parser):
        parser.add_argument('--course', help="Only courses whose title or slug contains this value.")

    def handle(self, *args, **opts):
        levels = CourseLevel.objects.select_related('parent_course').order_by('parent_course_id', 'id')
        if opts['course']:
            value = opts['course'].strip()
            levels = levels.filter(Q(parent_course__title__icontains=value) | Q(parent_course__slug=value))
        todo = [lesson.course_level_id for lesson in DailyLesson.objects.filter(
            course_level__in=levels, generated_course__isnull=True).only('id', 'course_level_id', 'presentation_data')
            if not deck_is_current(lesson.presentation_data) or needs_enrichment(lesson.presentation_data)]
        wanted = [level for level in levels if level.id in set(todo)]
        if not wanted:
            self.stdout.write("All lectures are prepared.")
            return
        self.stdout.write(f"Preparing lectures of {len(wanted)} tier(s)...")
        changed = enrich_levels_decks(wanted, use_ai=True)
        self.stdout.write(self.style.SUCCESS(f"Done: {changed} lecture(s) updated."))
