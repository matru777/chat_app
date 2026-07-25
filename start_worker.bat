@echo off
echo Starting Celery Worker for Distributed AI Processing...
celery -A app.core.celery_app worker --loglevel=info --pool=solo
pause
