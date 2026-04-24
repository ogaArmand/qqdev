web: gunicorn quantis.wsgi:application --bind 0.0.0.0:8000
worker: celery -A quantis worker --loglevel=info
beat: celery -A quantis beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
