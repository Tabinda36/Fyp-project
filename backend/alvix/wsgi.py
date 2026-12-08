"""
WSGI config for alvix project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'alvix.settings')

application = get_wsgi_application()

# Load every URL pattern (and so every view module and its libraries) now, at server start,
# instead of on each worker's first request, which took several seconds. With gunicorn
# --preload this happens once, before the workers are forked.
from django.urls import get_resolver  # noqa: E402

get_resolver().url_patterns
