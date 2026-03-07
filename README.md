<!-- BACKENDRUNNING:- -->
cd backend


python -m venv venv

source venv/bin/activate


pip install -r requirements.txt


python manage.py createsuperuser


daphne -p 8000 backend.asgi:application
