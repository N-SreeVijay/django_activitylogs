<!-- BACKENDRUNNING:- -->
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt


Username:
Email:
Password:
Password (again):


daphne -p 8000 backend.asgi:application
