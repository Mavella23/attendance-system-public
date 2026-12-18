# Seat Attendance System

Students reserve a seat for a course and check in when a lecturer opens attendance. The lecturer can change a session's schedule, open or close check-in, and see the seat map and the lists of present and absent students.

## Local setup

Use Python 3.12 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_venue
python manage.py createsuperuser
python manage.py runserver
```

1. Open [Django Admin](http://127.0.0.1:8000/admin/) and add a course, a session in a seeded venue, and student records.
2. At [Sign Up](http://127.0.0.1:8000/core/signup/), use an existing student registration number to create a student account. Choose a seat from the student dashboard.
3. In [Sessions](http://127.0.0.1:8000/core/lecturer/), sign in with a staff account, open a session's attendance, and check in from the student dashboard.
4. Return to the lecturer's session page to see the report. It includes students with a seat assigned in the session's venue.

Run the tests with `python manage.py test`.

For a deployment, disable debug mode with `DJANGO_DEBUG=0`, set a unique `DJANGO_SECRET_KEY`, and set `DJANGO_ALLOWED_HOSTS` to the comma-separated hostnames for that deployment.
