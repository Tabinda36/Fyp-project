"""Removes duplicate admin modules of a course tier.

Two curriculum generations of the same tier running at once (e.g. the deploy-time rebuild and an
admin opening the tier page) could each add a set of modules. Generation now locks the tier and
replaces its modules; this cleans up the extra copies already saved: per tier, only the first
module of each position (`order`) is kept. Lessons that pointed at a removed module lose that link
(SET_NULL) and are re-linked when the tier is rebuilt on deploy (CURRICULUM_VERSION 3).
"""
from django.db import migrations


def remove_duplicates(apps, schema_editor):
    CourseModule = apps.get_model('alvixapp', 'CourseModule')
    keep = {}
    extra = []
    for module_id, level_id, order in (CourseModule.objects.exclude(course_level__isnull=True)
                                       .order_by('course_level_id', 'order', 'id')
                                       .values_list('id', 'course_level_id', 'order')):
        if (level_id, order) in keep:
            extra.append(module_id)
        else:
            keep[(level_id, order)] = module_id
    for start in range(0, len(extra), 500):
        CourseModule.objects.filter(id__in=extra[start:start + 500]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('alvixapp', '0018_courselevel_curriculum_version'),
    ]

    operations = [
        migrations.RunPython(remove_duplicates, migrations.RunPython.noop),
    ]
