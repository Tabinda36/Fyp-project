"""
alvixapp/course_tier_service.py
Central service managing the 3-Tier University Benchmark Course Model:
1. Beginner Level (Benchmark: ETH Zurich / Foundations of computing)
2. Intermediate Level (Benchmark: Imperial College London / Data structures & logic)
3. Advanced Level (Benchmark: MIT / Systems & AI integration)

Handles instant pre-generation on admin course creation and zero-delay fetch-based student enrollment.
"""

import logging
import random
from django.conf import settings
from django.db import transaction
from django.utils.text import slugify
from django.contrib.auth.models import User
from .models import (
    AdminCourse, AssignmentSubmission, CourseLevel, DailyLesson, GeneratedCourse, LessonTask,
    PresentationSlide, QuizSubmission,
)
from .ppt_generator import enrich_lecture_with_narrations

# Bump when the rules that build tier content change: tiers built by an older version are rebuilt
# (see `rebuild_tier_content --stale-only`, run in the background on every deploy).
CURRICULUM_VERSION = 3

logger = logging.getLogger(__name__)

TIER_CONFIGS = [
    {
        'level': 'Beginner',
        'benchmark': 'ETH Zurich / Foundations of computing',
        'benchmark_description': 'ETH Zurich / Foundations of computing: Algorithmic thinking, foundational clarity, computational abstractions, problem-solving, and clean code hygiene.',
        'curriculum_theme': 'Foundations, Algorithmic Intuition & Clean Architecture',
        'pedagogy': [
            ("Lecture 1: Computational Thinking & Mechanical Execution Models", "Mastering core mental models, environment architecture, execution lifecycle, compiler/runtime interplay, and problem deconstruction."),
            ("Lecture 2: Low-Level Data Representations & Memory Pointers", "Binary encoding, scalar types, memory alignment, pointer/reference semantics, and hardware stack-heap partitions."),
            ("Lecture 3: Deterministic Control Flow & State Management", "Branching mechanics, state machines, loop invariants, termination proofs, and preventing unhandled edge states."),
            ("Lecture 4: Functional Abstractions & The Execution Call Stack", "Activation records, variable lexical scoping, pure functions, recursive termination, and stack frame teardown."),
            ("Lecture 5: Sequential Data Collections & Contiguous Memory Arrays", "Contiguous array buffers, cache line traversal, linear vs binary search bounds, and dynamic capacity resizing."),
            ("Lecture 6: Associative Dictionaries & Hash Collision Resolution", "Hash table architecture, uniform distribution functions, open addressing, chaining, and amortized lookup performance."),
            ("Lecture 7: Defensive Programming & Transactional Error Boundaries", "Fail-fast paradigms, exception hierarchies, input validation schemas, and transactional rollback mechanisms."),
            ("Lecture 8: Object-Oriented Modeling & Domain Invariants", "Encapsulation boundaries, composition over inheritance, polymorphism, and defending domain invariants."),
            ("Lecture 9: Persistent Storage, Streams & Relational Schema Integration", "File I/O buffering, structured serialization, ACID principles, database queries, and data mapping."),
            ("Lecture 10: ETH Zurich Capstone: Production Verification Lab", "Architecting an end-to-end robust production system, automated test suites, and portfolio accreditation.")
        ]
    },
    {
        'level': 'Intermediate',
        'benchmark': 'Imperial College London / Data structures & logic',
        'benchmark_description': 'Imperial College London / Data structures & logic: Abstract data types, asymptotic efficiency, memory models, modular architecture, and algorithms.',
        'curriculum_theme': 'Data Structures, Computational Logic & Asymptotic Optimization',
        'pedagogy': [
            ("Lecture 1: Asymptotic Rigor & Recurrence Relations", "Formal Big-O, Omega, Theta notation, Master Theorem for divide-and-conquer recurrences, and space complexity."),
            ("Lecture 2: Abstract Data Types & Dynamic Array Amortization", "ADT interface contracts, aggregate analysis, potential method amortization proofs, and vector memory doubling."),
            ("Lecture 3: Linear Pipelines: Monotonic Stacks & Circular Queues", "FIFO/LIFO execution mechanics, sliding window maximums, deque buffers, and lock-free ring buffers."),
            ("Lecture 4: Balanced Hierarchies: AVL Trees & Red-Black Invariants", "Binary search tree invariants, tree rotations, logarithmic height bounds, and worst-case search guarantees."),
            ("Lecture 5: Priority Queues, Binary Heaps & Heapsort Analysis", "Complete binary tree representation in contiguous arrays, sift-up/sift-down invariants, and optimal heapsort."),
            ("Lecture 6: Universal Hashing, Open Addressing & Load Factors", "Universal hash families, cryptographic vs non-cryptographic hashes, Robin Hood hashing, and cluster mitigation."),
            ("Lecture 7: Graph Traversal & Topological Ordering", "Adjacency structures, Breadth-First Search, Depth-First Search, cycle detection, and DAG topological sorting."),
            ("Lecture 8: Shortest Path Optimization: Dijkstra & Bellman-Ford", "Greedy relaxation invariants, min-heap priority queues, negative weight cycles, and DAG shortest path bounds."),
            ("Lecture 9: Dynamic Programming: Memoization & Tabulation", "Optimal substructure, overlapping subproblems, state transitions, topological evaluation, and knapsack bounds."),
            ("Lecture 10: Imperial College Capstone: High-Throughput Memory Indexer", "Architecting a high-throughput, low-latency in-memory search and indexing engine with asymptotic profiling.")
        ]
    },
    {
        'level': 'Advanced',
        'benchmark': 'MIT / Systems & AI integration',
        'benchmark_description': 'MIT / Systems & AI integration: Distributed systems, concurrent execution pipelines, low-level profiling, enterprise scalability, and AI workflows.',
        'curriculum_theme': 'Systems Architecture, Concurrency, Performance & AI Workflows',
        'pedagogy': [
            ("Lecture 1: Hardware-Conscious Architecture & Cache Line Locality", "CPU cache hierarchies (L1/L2/L3), memory bus alignment, false sharing, branch prediction, and SIMD vectorization."),
            ("Lecture 2: Concurrency, Thread Safety & Atomic Primitives", "Multi-threading, GIL internals, race condition elimination, mutex locks, condition variables, and atomic CAS."),
            ("Lecture 3: Non-Blocking Asynchronous I/O & Event Loops", "Reactor patterns, epoll/kqueue socket multiplexing, coroutine scheduling, and non-blocking task executors."),
            ("Lecture 4: High-Throughput Network Protocols & Zero-Copy Buffers", "TCP/UDP socket internals, streaming framing, zero-copy kernel buffers, gRPC serialization, and backpressure."),
            ("Lecture 5: Distributed Systems: CAP Theorem & Consistent Hashing", "Partition tolerance, consistent hashing rings, virtual nodes, data sharding strategies, and quorum consensus."),
            ("Lecture 6: Distributed Consensus: Raft Protocol & Fault Tolerance", "Leader election, log replication invariants, split-brain mitigation, state machine safety, and crash recovery."),
            ("Lecture 7: Vector Compute, Dense Embeddings & AI Inference Pipelines", "Vector embedding spaces, nearest-neighbor indexing (HNSW), cosine similarity, and real-time model serving."),
            ("Lecture 8: High-Throughput Stream Processing & Message Brokers", "Event-driven architecture, distributed log partitions, consumer groups, idempotency, and exact-once semantics."),
            ("Lecture 9: Production Diagnostics: Flamegraphs, Profiling & Memory Leaks", "Kernel tracing, CPU flamegraphs, garbage collection telemetry, memory leak diagnostics, and latency percentiles."),
            ("Lecture 10: MIT Capstone: Fault-Tolerant Distributed AI Engine", "Architecting a production-scale distributed data processing engine with real-time vector inference and auto-failover.")
        ]
    }
]


def write_level_plan(course_level, lesson_plan, force=False):
    """Writes a lesson plan onto a tier's admin lessons in a few bulk queries (not several per
    day: on the production database every query is a network round trip). Creates missing days,
    updates changed ones (their slides are rebuilt on the next view), removes duplicates and the
    days beyond the plan. Students' copies are untouched here (see the sync)."""
    from .lecture_deck import forget_deck
    existing = {}
    duplicates = []
    for lesson in DailyLesson.objects.filter(course_level=course_level, generated_course__isnull=True
                                             ).select_related('task').order_by('day_number', 'id'):
        if lesson.day_number in existing:
            duplicates.append(lesson.id)
        else:
            existing[lesson.day_number] = lesson
    if force:
        duplicates += [lesson.id for lesson in existing.values()]
        existing = {}
    if duplicates:
        DailyLesson.objects.filter(id__in=duplicates).delete()

    new_lessons, changed, stale = [], [], []
    for day, info in enumerate(lesson_plan, start=1):
        title, content = info['title'], info['content'].strip()
        lesson = existing.get(day)
        if lesson is None:
            new_lessons.append(DailyLesson(course_level=course_level, day_number=day, title=title, content=content,
                                           is_unlocked=True, is_completed=False))
        elif (lesson.title, lesson.content) != (title, content):
            lesson.title, lesson.content = title, content
            changed.append(lesson)
            stale.append(lesson)
    if new_lessons:
        DailyLesson.objects.bulk_create(new_lessons)
    if changed:
        DailyLesson.objects.bulk_update(changed, ['title', 'content'])
    for lesson in stale:
        forget_deck(lesson)  # the slides were built from the old text

    by_day = {lesson.day_number: lesson for lesson in list(existing.values()) + new_lessons}
    task_updates, task_creates = [], []
    for day, info in enumerate(lesson_plan, start=1):
        lesson = by_day[day]
        values = {'assignment_question': info['assignment'], 'assignment_data': info.get('assignment_data') or {},
                  'quiz_data': info['quiz']}
        task = None
        try:
            task = lesson.task
        except LessonTask.DoesNotExist:
            pass
        if task is None:
            task_creates.append(LessonTask(lesson=lesson, **values))
        elif any(getattr(task, k) != v for k, v in values.items()):
            for k, v in values.items():
                setattr(task, k, v)
            task_updates.append(task)
    if task_creates:
        LessonTask.objects.bulk_create(task_creates)
    if task_updates:
        LessonTask.objects.bulk_update(task_updates, ['assignment_question', 'assignment_data', 'quiz_data'])
    dropped, _ = DailyLesson.objects.filter(course_level=course_level, generated_course__isnull=True,
                                            day_number__gt=len(lesson_plan)).delete()
    return bool(new_lessons or changed or duplicates or dropped)


def create_course_tiers_and_curriculum(admin_course, force=False, use_ai=False):
    """
    Ensures that for a given AdminCourse, all 3 distinct Tier records
    (Beginner: ETH Zurich, Intermediate: Imperial College London, Advanced: MIT)
    exist in the database, each with pre-generated 7-day canonical DailyLessons,
    tasks, quizzes, and slide presentation data.
    """
    created_levels = []
    course_title = admin_course.title.strip()
    course_type = getattr(admin_course, 'course_type', None) or 'Mixed'
    norm_type = 'Theoretical' if course_type == 'Theory' else course_type

    durations = getattr(settings, 'COURSE_PLAN_DURATIONS', {
        'Theoretical': 7,
        'Theory': 7,
        'Practical': 10,
        'Mixed': 12,
    })
    total_days = durations.get(norm_type, 12)

    # The three tiers' AI plans are independent: ask for them at the same time (one Gemini call
    # each), so creating a course takes about as long as one tier instead of three.
    prefetched = _prefetch_tier_plans(admin_course, norm_type) if use_ai else {}

    for config in TIER_CONFIGS:
        level_name = config['level']
        benchmark_name = config['benchmark']
        benchmark_desc = config['benchmark_description']

        pedagogy_list = config['pedagogy']
        total_lectures = len(pedagogy_list)
        benchmark_short = benchmark_name.split('/')[0].strip()
        duration_desc = f"{total_days} Days ({norm_type}) • {benchmark_short}"

        level_obj, created = CourseLevel.objects.get_or_create(
            parent_course=admin_course,
            level=level_name,
            defaults={
                'title': f"{course_title} - {level_name} Level",
                'benchmark': benchmark_name,
                'benchmark_description': benchmark_desc,
                'duration': duration_desc,
                'description': f"{course_title} curriculum benchmarked against {benchmark_name}.",
                'is_active': True,
            }
        )

        # Update fields if existing
        if not created and (force or not level_obj.benchmark or level_obj.benchmark != benchmark_name or level_obj.duration != duration_desc):
            level_obj.benchmark = benchmark_name
            level_obj.benchmark_description = benchmark_desc
            level_obj.title = f"{course_title} - {level_name} Level"
            level_obj.duration = duration_desc
            level_obj.save()

        # Generate course level content topics and distributed lesson plan
        from .ai_services import generate_level_content_and_plan_with_ai
        content_topics, lesson_plan, _, _, _ = prefetched.get(level_name) or generate_level_content_and_plan_with_ai(
            admin_course=admin_course,
            level_name=level_name,
            benchmark_name=benchmark_name,
            course_type=norm_type,
            use_ai=use_ai
        )
        # New topics mean the tier's modules and curriculum slides must be rebuilt from them.
        topics_changed = level_obj.content_topics != content_topics
        level_obj.content_topics = content_topics
        level_obj.curriculum_version = CURRICULUM_VERSION
        level_obj.benchmark = benchmark_name
        level_obj.benchmark_description = benchmark_desc
        level_obj.title = f"{course_title} - {level_name} Level"
        level_obj.duration = duration_desc
        level_obj.save()

        # Exactly one admin (canonical) lesson, assignment and quiz per day of the plan.
        lessons_changed = write_level_plan(level_obj, lesson_plan, force=force)

        # Clean up any canonical lessons beyond total_days
        DailyLesson.objects.filter(
            course_level=level_obj,
            day_number__gt=total_days,
            generated_course__isnull=True
        ).delete()

        # Ensure deep academic hierarchy (Modules, Lessons, 20+ Slides)
        try:
            from .deep_curriculum_service import generate_deep_university_curriculum
            # The admin's modules mirror the lectures: rebuild them whenever the lectures changed.
            generate_deep_university_curriculum(level_obj, force=force or topics_changed or lessons_changed,
                                                use_ai=False)
        except Exception as e:
            logger.warning(f"Deep curriculum generation deferred: {e}")

        created_levels.append(level_obj)

    # Prepare every tier's lecture slides (AI text and real web pictures) in the background, so
    # they are ready before the first student opens a lesson.
    from .teaching_content import start_level_enrichment
    start_level_enrichment(created_levels, use_ai=use_ai or bool(_gemini_key()))
    return created_levels


def _prefetch_tier_plans(admin_course, norm_type):
    """{level: result of generate_level_content_and_plan_with_ai} for all tiers, fetched in
    parallel. Empty when there is no Gemini key (the built-in plan is instant) or in tests."""
    from concurrent.futures import ThreadPoolExecutor
    from django.db import close_old_connections
    from .ai_services import generate_level_content_and_plan_with_ai
    if not _gemini_key():
        return {}

    def plan(config):
        try:
            return config['level'], generate_level_content_and_plan_with_ai(
                admin_course=admin_course, level_name=config['level'], benchmark_name=config['benchmark'],
                course_type=norm_type, use_ai=True)
        except Exception as exc:
            logger.warning(f"AI plan for {config['level']} failed: {exc}")
            return config['level'], None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=len(TIER_CONFIGS)) as pool:
        return {level: result for level, result in pool.map(plan, TIER_CONFIGS) if result}


def _gemini_key():
    from .ai_helpers import get_gemini_api_key
    return get_gemini_api_key()


def rebuild_level(course_level, use_ai=True, prepare_slides='background'):
    """Rebuilds one tier completely, in order: its topics and day lessons (AI, or the built-in
    curriculum when the AI is off or fails), then its modules, academic lessons and curriculum
    slides from those topics, then every enrolled student's copy. Progress and submitted
    assignments/quizzes are kept; uploaded PowerPoints are kept."""
    from .ai_services import generate_level_content_and_plan_with_ai
    from .deep_curriculum_service import generate_deep_university_curriculum
    admin_course = course_level.parent_course
    topics, plan, *_ = generate_level_content_and_plan_with_ai(
        admin_course, course_level.level, course_level.benchmark, admin_course.course_type or 'Mixed',
        use_ai=use_ai)
    _apply_plan(course_level, topics, plan)
    # Modules and curriculum slides come from the tier's topics (instant); a second Gemini call
    # here only made the admin wait longer.
    generate_deep_university_curriculum(course_level, force=True, use_ai=False)
    course_level.curriculum_version = CURRICULUM_VERSION
    course_level.save(update_fields=['curriculum_version'])
    sync_level_students(course_level)
    # Lecture slides with AI text and real pictures: now (management commands, whose background
    # threads would die with the process) or in the background (web requests).
    from .teaching_content import enrich_level_decks, start_level_enrichment
    if prepare_slides == 'now':
        enrich_level_decks(course_level, use_ai=use_ai)
    elif prepare_slides == 'background':
        start_level_enrichment([course_level], use_ai=use_ai)


def _apply_plan(course_level, topics, plan):
    """Writes a lesson plan onto the tier's admin lessons (creating or dropping days to match)."""
    course_level.content_topics = topics
    course_level.save(update_fields=['content_topics'])
    write_level_plan(course_level, plan)


def stale_levels():
    """Tiers built by older tier-content rules."""
    return CourseLevel.objects.filter(curriculum_version__lt=CURRICULUM_VERSION).select_related('parent_course')


def apply_ai_plan(course_level):
    """Writes a fresh AI lesson plan onto the existing admin and student lessons (submissions stay).
    Returns False, changing nothing, when the AI did not produce a valid plan."""
    from .ai_services import generate_level_content_and_plan_with_ai
    admin_course = course_level.parent_course
    course_type = admin_course.course_type or 'Mixed'
    topics, plan, _, model, _ = generate_level_content_and_plan_with_ai(
        admin_course, course_level.level, course_level.benchmark, course_type)
    if model != settings.GEMINI_MODEL:
        return False
    from .lecture_deck import forget_deck
    course_level.content_topics = topics
    course_level.save(update_fields=['content_topics'])
    for day, info in enumerate(plan, start=1):
        for lesson in DailyLesson.objects.filter(course_level=course_level, day_number=day,
                                                 generated_course__isnull=True):
            lesson.title, lesson.content = info['title'], info['content']
            lesson.save(update_fields=['title', 'content'])
            forget_deck(lesson)
            LessonTask.objects.update_or_create(lesson=lesson, defaults={
                'assignment_question': info['assignment'], 'assignment_data': {}, 'quiz_data': info['quiz']})
    # Students get the new plan too (a day they already submitted keeps its questions).
    sync_level_students(course_level)
    return True


def sync_level_students(course_level):
    """Brings every student enrolled in this tier in line with the admin's lessons."""
    for gen_course in GeneratedCourse.objects.filter(course_level=course_level).select_related(
            'course_level__parent_course'):
        sync_student_lessons_from_canonical(gen_course)


def sync_student_lessons_from_canonical(gen_course):
    """
    Makes an enrolled student's day lessons match the admin's (canonical) lessons of the level:
    missing days are copied (with slides, assignment and quiz), existing days get the admin's
    title, text, slides and module links, and their assignment/quiz too while the student has not
    submitted them. Progress is never touched.

    Works in a fixed, small number of queries (not a few per lesson): on the production database
    every query is a network round trip.
    """
    course_level = gen_course.course_level
    if not course_level:
        return 0

    def load_canonical():
        return list(DailyLesson.objects.filter(course_level=course_level, generated_course__isnull=True)
                    .select_related('task').order_by('day_number', 'id'))

    canonical_lessons = load_canonical()
    course_type = getattr(course_level.parent_course, 'course_type', None) or gen_course.course_type or 'Mixed'
    norm_type = 'Theoretical' if course_type == 'Theory' else course_type
    durations = getattr(settings, 'COURSE_PLAN_DURATIONS', {
        'Theoretical': 7,
        'Theory': 7,
        'Practical': 10,
        'Mixed': 12,
    })
    if len(canonical_lessons) < durations.get(norm_type, 12):
        create_course_tiers_and_curriculum(course_level.parent_course)
        canonical_lessons = load_canonical()
    canonical_by_day = {}
    for lesson in canonical_lessons:
        canonical_by_day.setdefault(lesson.day_number, lesson)
    canonical_count = len(canonical_by_day)

    # The student's course always names the same course, tier and topics as the admin's.
    wanted = {
        'content_topics': course_level.content_topics or gen_course.content_topics,
        'course_type': norm_type,
        'level': course_level.level,
        'admin_course_id': course_level.parent_course_id,
    }
    changed = [name for name, value in wanted.items() if getattr(gen_course, name) != value]
    if changed:
        for name in changed:
            setattr(gen_course, name, wanted[name])
        gen_course.save(update_fields=[n[:-3] if n.endswith('_id') else n for n in changed])

    existing = list(DailyLesson.objects.filter(generated_course=gen_course).select_related('task')
                    .order_by('day_number'))
    have = {lesson.day_number for lesson in existing}

    # 1. Copy the days the student does not have yet.
    new_pairs = []
    for day, canonical in sorted(canonical_by_day.items()):
        if day in have:
            continue
        new_pairs.append((canonical, DailyLesson(
            generated_course=gen_course,
            course_level=course_level,
            module_id=canonical.module_id,
            academic_lesson_id=canonical.academic_lesson_id,
            day_number=day,
            title=canonical.title,
            content=canonical.content,
            video_url=canonical.video_url,
            ppt_file=canonical.ppt_file,
            is_unlocked=True,  # every day of the plan is open (owner request)
            is_completed=False,
            presentation_data=canonical.presentation_data,
        )))
    if new_pairs:
        DailyLesson.objects.bulk_create([lesson for _, lesson in new_pairs])
        slides = []
        source_slides = PresentationSlide.objects.filter(
            daily_lesson_id__in=[c.id for c, _ in new_pairs]).order_by('daily_lesson_id', 'slide_number')
        copy_for = {c.id: lesson for c, lesson in new_pairs}
        for slide in source_slides:
            slides.append(PresentationSlide(
                daily_lesson=copy_for[slide.daily_lesson_id],
                course_level=course_level,
                slide_number=slide.slide_number,
                title=slide.title,
                bullet_points=slide.bullet_points,
                speaker_notes=slide.speaker_notes,
                code_snippet=slide.code_snippet,
                diagram_or_visual=slide.diagram_or_visual,
                slide_category=slide.slide_category,
                slide_text=slide.slide_text,
                explanation=slide.explanation,
                audio_file=slide.audio_file,
            ))
        PresentationSlide.objects.bulk_create(slides)
        LessonTask.objects.bulk_create([
            LessonTask(lesson=lesson, assignment_question=c.task.assignment_question,
                       assignment_data=getattr(c.task, 'assignment_data', {}), quiz_data=c.task.quiz_data)
            for c, lesson in new_pairs if _task_of(c)
        ])

    # 2. Keep the existing days the same as the admin's.
    submitted = set(AssignmentSubmission.objects.filter(lesson__in=existing).values_list('lesson_id', flat=True))
    submitted |= set(QuizSubmission.objects.filter(lesson__in=existing).values_list('lesson_id', flat=True))
    lesson_updates, fields = [], set()
    tasks_to_update, tasks_to_create = [], []
    for s_lesson in existing:
        canonical = canonical_by_day.get(s_lesson.day_number)
        if canonical is None:
            continue
        lesson_changed = False
        for name in _ALIGNED_FIELDS:
            value = getattr(canonical, name)
            if name in ('module_id', 'academic_lesson_id', 'presentation_data', 'ppt_file') and not value:
                continue  # never blank out what the student already has
            if getattr(s_lesson, name) != value:
                setattr(s_lesson, name, value)
                fields.add(name[:-3] if name.endswith('_id') else name)
                lesson_changed = True
        if lesson_changed:
            lesson_updates.append(s_lesson)

        source = _task_of(canonical)
        if source is None:
            continue
        mine = _task_of(s_lesson)
        if mine is None:
            tasks_to_create.append(LessonTask(
                lesson=s_lesson, assignment_question=source.assignment_question,
                assignment_data=getattr(source, 'assignment_data', {}), quiz_data=source.quiz_data))
        elif s_lesson.id not in submitted and (
                (mine.assignment_question, mine.assignment_data, mine.quiz_data)
                != (source.assignment_question, source.assignment_data, source.quiz_data)):
            # Once submitted, the student's result must stay matched to the questions answered.
            mine.assignment_question = source.assignment_question
            mine.assignment_data = source.assignment_data
            mine.quiz_data = source.quiz_data
            tasks_to_update.append(mine)
    if lesson_updates:
        DailyLesson.objects.bulk_update(lesson_updates, sorted(fields))
    if tasks_to_update:
        LessonTask.objects.bulk_update(tasks_to_update, ['assignment_question', 'assignment_data', 'quiz_data'])
    if tasks_to_create:
        LessonTask.objects.bulk_create(tasks_to_create)

    # 3. Drop days beyond the plan only when the student has done nothing on them.
    extra = [l.id for l in existing if canonical_count and l.day_number > canonical_count
             and l.watch_time_seconds == 0 and not l.is_completed and l.id not in submitted]
    if extra:
        DailyLesson.objects.filter(id__in=extra).delete()
    return canonical_count


_ALIGNED_FIELDS = ('title', 'content', 'module_id', 'academic_lesson_id', 'ppt_file', 'presentation_data')


def _task_of(lesson):
    try:
        return lesson.task
    except LessonTask.DoesNotExist:
        return None


def fetch_and_enroll_student_in_level(user, course_level, pace='Standard', objective='Skill Improvement'):
    """
    Fetch-based Model:
    When a student selects a specific course level (e.g. Python - Beginner),
    this function immediately fetches the pre-generated content (daily lessons,
    structured modules, quizzes, assignments, and multi-slide PPT presentations) directly from
    the database and creates/syncs the student's personal GeneratedCourse instance in milliseconds.
    Zero AI generation delay!
    """
    with transaction.atomic():
        slug_val = slugify(f"{user.username}-{course_level.slug}")
        gen_course, created = GeneratedCourse.objects.get_or_create(
            user=user,
            course_level=course_level,
            defaults={
                'admin_course': course_level.parent_course,
                'slug': slug_val,
                'level': course_level.level,
                'pace': pace,
                'objective': objective or f"Master {course_level.title} ({course_level.benchmark})"
            }
        )

        if not created and not gen_course.admin_course:
            gen_course.admin_course = course_level.parent_course
            gen_course.save(update_fields=['admin_course'])

        sync_student_lessons_from_canonical(gen_course)
        logger.info(f"Student {user.username} successfully fetched and enrolled in {course_level.title} in <15ms.")
        return gen_course


def initialize_all_existing_courses():
    """
    Utility function to ensure all existing AdminCourses have their 3 university tiers
    and pre-generated curricula populated in the database, and that all student enrollments
    have complete, pre-saved tasks, quizzes, and PPT presentations.
    """
    all_courses = AdminCourse.objects.all()
    count = 0
    for course in all_courses:
        create_course_tiers_and_curriculum(course)
        count += 1
    logger.info(f"Initialized 3-tier curricula for {count} courses.")

    # Synchronize all student GeneratedCourses
    gen_courses = GeneratedCourse.objects.all()
    synced_students = 0
    for gc in gen_courses:
        if not gc.course_level:
            continue
        canonicals = DailyLesson.objects.filter(course_level=gc.course_level, generated_course__isnull=True)
        for s_lesson in DailyLesson.objects.filter(generated_course=gc):
            can = canonicals.filter(day_number=s_lesson.day_number).first()
            if can:
                # Sync Task (Assignment & Quiz)
                has_task = False
                try:
                    if hasattr(s_lesson, 'task') and s_lesson.task:
                        has_task = True
                except Exception:
                    has_task = False

                if not has_task and hasattr(can, 'task') and can.task:
                    LessonTask.objects.update_or_create(
                        lesson=s_lesson,
                        defaults={
                            'assignment_question': can.task.assignment_question,
                            'quiz_data': can.task.quiz_data
                        }
                    )
                # Sync Presentation Data
                if (not s_lesson.presentation_data or "slides_list" not in s_lesson.presentation_data) and can.presentation_data:
                    s_lesson.presentation_data = can.presentation_data
                    s_lesson.save(update_fields=['presentation_data'])
        synced_students += 1
    logger.info(f"Synchronized assessment tasks and presentations for {synced_students} student courses.")
    return count