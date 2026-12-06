# Blog Website

A Django publication with registration, writer profiles, searchable and topic-tagged stories, moderated comments, saved reading lists, and author-only post editing and deletion.

## Requirements

- Python 3.13.4 (see `runtime.txt`)
- Packages from `requirements.txt`

## Local setup (Windows PowerShell)

From the `django_project` directory:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r ..\requirements.txt
$env:DJANGO_DEBUG = "true"
$env:DJANGO_SECRET_KEY = "local-development-key"
python manage.py migrate
python manage.py setup_default_admin
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The sign-in page lets you choose a regular user
login or the Django admin login. For local development, the admin account is
`dikshant246` / `Lucky246`; manage posts and other site data at
`http://127.0.0.1:8000/admin/`. The setup command only creates this account when
`DJANGO_DEBUG=true`. It creates the account or configures an existing account
with that username as a local superuser; an existing superuser's password is
left unchanged. Do not use these development credentials on a public
deployment; create a unique production superuser with
`python manage.py createsuperuser`.

Run the test suite with:

```powershell
python manage.py test
```

## Features

- Search titles and story content. PostgreSQL uses full-text search; SQLite uses a case-insensitive search fallback for local development.
- Browse stories by editor-managed topic tags. Create topics in Django Admin; a small starter set is included in migrations.
- Save and remove stories from a personal reading list.
- Leave comments while signed in. Comments are hidden until an editor approves them in Django Admin.
- Add an optional writer specialization and organization during registration or in profile settings; these self-reported details appear with author names and are not independently verified. Writers can see their own notes while they await moderation.
- Read-time estimates, responsive layouts, keyboard-friendly navigation, share links, and article reading progress.

The interface styles are divided by role under `django_project/blog/static/blog/css/` (design tokens, base styles, forms, light/dark themes, layout, components, pages, and responsive rules). Theme and reading-size preferences are stored locally in the reader's browser. Progressive enhancements live in `static/blog/js/site.js`.

## Configuration

Set `DJANGO_SECRET_KEY` to a unique, private value. `DJANGO_DEBUG` is false unless explicitly set to `true`, `1`, or `yes`. `DJANGO_ALLOWED_HOSTS` is a comma-separated host list and defaults to `localhost,127.0.0.1`.

For SMTP password reset email, configure `EMAIL_USER` and `EMAIL_PASS`. The default database is SQLite. Uploaded profile images are stored under `media/`; configure durable media storage before deploying.

## Deploying to Render

The root `render.yaml` defines a Render web service and PostgreSQL database. Connect the repository in Render's Blueprint dashboard and apply the Blueprint to create the resources. The web service runs migrations on startup and collects static files during the build.

The Blueprint uses a paid Render web service and database, plus a 1 GB persistent disk mounted at `/var/data` for uploaded profile images. Render's persistent disk preserves uploads across deploys but is only available to one service instance; the app currently serves the small profile-image files through Django. For higher traffic or multiple instances, move uploaded media to an object-storage/CDN provider instead.

Render supplies `RENDER_EXTERNAL_HOSTNAME`; Django uses it for host and CSRF validation and trusts Render's HTTPS proxy header. For a custom domain, set `DJANGO_ALLOWED_HOSTS` to include it and `DJANGO_CSRF_TRUSTED_ORIGINS` to its HTTPS origin (for example, `https://blog.example.com`). Keep `DJANGO_SECRET_KEY` managed by Render, and configure `EMAIL_USER` and `EMAIL_PASS` if password reset emails are needed.

## Production checklist

- Set a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_DEBUG=false`.
- Serve the application over HTTPS. Production settings redirect HTTP to HTTPS and enable one-year HSTS by default; only enable HSTS once HTTPS is working for the domain.
- If TLS terminates at a reverse proxy, configure Django to trust the proxy's HTTPS header only when that proxy is trusted and overwrites the header.
- Run `python manage.py check --deploy` with the production environment.
- Run `python manage.py collectstatic` and serve `staticfiles/` through the platform or a static-file service.
- Use a managed database and persistent media storage with backups for production deployments.

## Quality checks

GitHub Actions runs Django system checks, migration consistency, and tests for each push and pull request. The project keeps pagination bounded, eager-loads author/profile/tag data for story lists, and adds database indexes for recent posts, author archives, comments, and reading lists. For sustained high traffic, monitor PostgreSQL query and connection metrics, then add a shared Redis cache and move uploaded media to object storage before scaling to multiple web instances.
