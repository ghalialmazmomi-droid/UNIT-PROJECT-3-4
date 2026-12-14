# EduSpace

Django starter structure for the EduSpace learning-space booking project. This repository currently contains the initial project setup only; feature work will be added step by step.

## Project structure

~~~text
config/                 Django settings, ASGI/WSGI and root URLs
spaces/                 Main Django app (models, views, forms and admin)
spaces/migrations/      Database migrations
templates/              Shared and app page templates
static/                 CSS, JavaScript and images
docs/                   Project documentation
manage.py               Django management entry point
requirements.txt        Python dependencies
.env.example            Safe template for local environment variables
~~~

## Local setup (PowerShell)

~~~powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python manage.py migrate
python manage.py runserver
~~~

Open http://127.0.0.1:8000/. Create an admin account with python manage.py createsuperuser and open /admin/.

Keep .env, the virtual environment and the local SQLite database out of Git. Moyasar keys are placeholders for a later payment step; never commit the secret key.
