"""Rename the tier benchmark universities on existing rows.

Ranked by QS World University Rankings 2027, one university per country:
- Advanced:     MIT (USA, #1)                       was Stanford & CMU
- Intermediate: Imperial College London (UK, #2)    was MIT
- Beginner:     ETH Zurich (Switzerland, #8)        was Harvard CS50

Only text this app wrote itself is changed (benchmark, benchmark description, level description,
duration, and lesson/module/slide titles such as "Harvard CS50 Capstone"). Student progress,
enrolments and lesson bodies are untouched.
"""
from django.db import migrations, models

OLD_DEFAULT = 'Harvard / MIT / Stanford Standard'
NEW_DEFAULT = 'ETH Zurich / Imperial / MIT Standard'

TIERS = {
    'Beginner': {
        'benchmark': ('Harvard University / CS50 philosophy', 'ETH Zurich / Foundations of computing'),
        'texts': [
            ('Harvard University / CS50 philosophy', 'ETH Zurich / Foundations of computing'),
            ('Harvard University / CS50 Philosophy', 'ETH Zurich / Foundations of Computing'),
            ('Harvard CS50 Capstone', 'ETH Zurich Capstone'),
            ('Harvard University', 'ETH Zurich'),
        ],
    },
    'Intermediate': {
        'benchmark': ('MIT / Data structures & logic', 'Imperial College London / Data structures & logic'),
        'texts': [
            ('MIT / Data structures & logic', 'Imperial College London / Data structures & logic'),
            ('Massachusetts Institute of Technology (MIT)', 'Imperial College London'),
            ('MIT Capstone', 'Imperial College Capstone'),
            ('• MIT', '• Imperial College London'),
        ],
    },
    'Advanced': {
        'benchmark': ('Stanford & CMU / Systems & AI integration', 'MIT / Systems & AI integration'),
        'texts': [
            ('Stanford & CMU / Systems & AI integration', 'MIT / Systems & AI integration'),
            ('Stanford University & Carnegie Mellon University (CMU)', 'Massachusetts Institute of Technology (MIT)'),
            ('Stanford & CMU Capstone', 'MIT Capstone'),
            ('Stanford & CMU', 'MIT'),
        ],
    },
}

DESCRIPTIONS = {
    'Beginner': 'ETH Zurich / Foundations of computing: Foundational computational thinking, algorithmic intuition, problem-solving, and clean code hygiene.',
    'Intermediate': 'Imperial College London / Data structures & logic: Rigorous abstract data types, asymptotic efficiency, memory models, modular architecture, and algorithms.',
    'Advanced': 'MIT / Systems & AI integration: Distributed architecture, concurrent execution pipelines, low-level profiling, enterprise scalability, and AI workflows.',
}


def _rename(text, pairs):
    # Each tier's list is applied to that tier's rows only, so MIT (old Intermediate) and
    # MIT (new Advanced) never collide.
    for old, new in pairs:
        text = text.replace(old, new)
    return text


def forwards(apps, schema_editor):
    CourseLevel = apps.get_model('alvixapp', 'CourseLevel')
    title_models = [
        (apps.get_model('alvixapp', name), 'course_level')
        for name in ('CourseModule', 'AcademicLesson', 'PresentationSlide', 'DailyLesson')
    ]

    for level in CourseLevel.objects.all().iterator():
        tier = TIERS.get(level.level)
        if tier is None:
            if level.benchmark == OLD_DEFAULT:
                level.benchmark = NEW_DEFAULT
                level.save(update_fields=['benchmark'])
            continue
        pairs = tier['texts']
        old_benchmark, new_benchmark = tier['benchmark']
        changed = []
        if level.benchmark in (old_benchmark, OLD_DEFAULT, ''):
            level.benchmark = new_benchmark
            changed.append('benchmark')
        if not level.benchmark_description or level.benchmark_description.startswith(old_benchmark):
            level.benchmark_description = DESCRIPTIONS[level.level]
            changed.append('benchmark_description')
        for field in ('description', 'duration'):
            value = getattr(level, field) or ''
            new_value = _rename(value, pairs)
            if new_value != value:
                setattr(level, field, new_value)
                changed.append(field)
        if changed:
            level.save(update_fields=changed)

        for model, fk in title_models:
            for obj in model.objects.filter(**{fk: level}).only('pk', 'title'):
                new_title = _rename(obj.title or '', pairs)
                if new_title != obj.title:
                    model.objects.filter(pk=obj.pk).update(title=new_title)


class Migration(migrations.Migration):

    dependencies = [
        ('alvixapp', '0016_dailylesson_last_ping_at'),
    ]

    operations = [
        migrations.AlterField(
            model_name='courselevel',
            name='benchmark',
            field=models.CharField(default=NEW_DEFAULT, max_length=255),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
