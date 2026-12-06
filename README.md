<p align="center">
  <img src="docs/banner.svg" alt="Blog Website Banner" width="100%" />
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.13.4-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.13.4" /></a>
  <a href="https://www.djangoproject.com/"><img src="https://img.shields.io/badge/django-5.x-092E20?style=flat-square&logo=django&logoColor=white" alt="Django" /></a>
  <a href="https://neon.tech/"><img src="https://img.shields.io/badge/postgres-neon-316192?style=flat-square&logo=postgresql&logoColor=white" alt="Neon PostgreSQL" /></a>
  <a href="https://www.cloudflare.com/developer-platform/r2/"><img src="https://img.shields.io/badge/storage-cloudflare_r2-F38020?style=flat-square&logo=cloudflare&logoColor=white" alt="Cloudflare R2" /></a>
  <a href="https://render.com/"><img src="https://img.shields.io/badge/deploy-render-46E3B7?style=flat-square&logo=render&logoColor=black" alt="Render" /></a>
</p>

<p align="center">
  <a href="#screenshots">Screenshots</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#local-setup">Local Setup</a> ·
  <a href="#deployment">Deployment</a> ·
  <a href="#configuration">Configuration</a>
</p>

---

A Django publication platform with user registration, writer profiles, searchable and topic-tagged stories, moderated comments, personal reading lists, and author-only post editing and deletion.

Runs locally on SQLite with no external dependencies, and switches to **Neon PostgreSQL** and **Cloudflare R2** in production via environment variables.

## Screenshots

> Replace the placeholder paths below once you add screenshots to `docs/screenshots/`.

| Home Feed (Light Mode) | Home Feed (Dark Mode) |
| :---: | :---: |
| <img src="docs/screenshots/home-light.png" alt="Home Feed Light" width="100%" /> | <img src="docs/screenshots/home-dark.png" alt="Home Feed Dark" width="100%" /> |

| Article View & Reading Progress | Writer Profile & Reading List |
| :---: | :---: |
| <img src="docs/screenshots/article.png" alt="Article View" width="100%" /> | <img src="docs/screenshots/profile.png" alt="Writer Profile" width="100%" /> |

## Features

- **Search:** PostgreSQL full-text search in production; automatic case-insensitive SQLite fallback for local development.
- **Topic curation:** Editor-managed topic tags in Django Admin, with a starter set included in migrations.
- **Reading lists:** Signed-in users can save and remove stories from a personal reading list.
- **Moderated comments:** Comments require sign-in and stay hidden until approved by an editor in Django Admin.
- **Reading UX:** Read-time estimates, article reading progress bar, keyboard-friendly navigation, share links, and browser-persisted light/dark themes and text size.
- **Modular frontend:** Styles are split by role under `django_project/blog/static/blog/css/` (`tokens`, `base`, `forms`, `themes`, `layout`, `components`, `pages`, `responsive`), with progressive enhancements in `static/blog/js/site.js`.

## Architecture

```mermaid
flowchart LR
    subgraph Client [Browser]
        UI[HTML + Modular CSS]
        JS[site.js / LocalStorage]
    end

    subgraph App [Render Web Service]
        Django[Django + Gunicorn]
        Static[WhiteNoise Static Files]
    end

    subgraph Backends [Cloud Backends]
        DB[(Neon PostgreSQL)]
        R2[(Cloudflare R2)]
        SMTP[SMTP Server]
    end

    UI <-->|HTTPS| Django
    JS <--> UI
    Django --> Static
    Django <-->|dj-database-url SSL| DB
    Django <-->|django-storages S3| R2
    Django -.->|Password Resets| SMTP
```

### Content & Moderation Flow

```mermaid
flowchart TD
    Start([Visitor]) --> Browse[Browse / Search / Filter by Topic]
    Browse --> Auth{Signed in?}

    Auth -- No --> Read[Read stories & adjust theme/font]
    Auth -- Yes --> Action{Action}

    Action --> Save[Save to Reading List]
    Action --> Write[Publish / Edit / Delete own story]
    Action --> Comment[Submit comment]

    Comment --> Pending[Pending approval]
    Pending --> Admin[Editor review in Django Admin]
    Admin -- Approved --> Visible[Visible on story]
    Admin -- Rejected --> Hidden[Remains hidden]
```

### Search Pipeline

```mermaid
flowchart LR
    Q[Search Query] --> DB{Engine}
    DB -- PostgreSQL --> FTS[SearchVector + SearchQuery]
    DB -- SQLite --> Fallback[icontains fallback]
    FTS --> Paginate[Bounded pagination + eager loading]
    Fallback --> Paginate
    Paginate --> Out[Rendered results]
```

### Data Model

```mermaid
erDiagram
    USER ||--|| PROFILE : has
    USER ||--o{ STORY : authors
    USER ||--o{ COMMENT : writes
    USER ||--o{ READING_LIST : saves
    STORY ||--o{ COMMENT : receives
    STORY ||--o{ READING_LIST : bookmarked_in
    STORY }o--o{ TOPIC : tagged_with
```

## Project Structure

```text
Blog-Website/
├── .github/workflows/      # CI: system checks, migration checks, tests
├── docs/                   # Banner SVG and screenshots
├── django_project/
│   ├── blog/
│   │   ├── migrations/     # Schema + starter topics
│   │   ├── static/blog/    # Modular CSS and site.js
│   │   ├── templates/      # Django templates
│   │   ├── models.py
│   │   ├── views.py
│   │   └── tests.py
│   └── manage.py
├── requirements.txt
├── runtime.txt             # Python 3.13.4
└── render.yaml             # Render Blueprint
```

## Local Setup

Requires **Python 3.13.4** (see `runtime.txt`).

### Windows (PowerShell)

From the `django_project` directory:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r ..\requirements.txt

$env:DJANGO_DEBUG = "true"
$env:DJANGO_SECRET_KEY = "local-development-key"

python manage.py migrate
python manage.py runserver
```

### macOS / Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r ../requirements.txt

export DJANGO_DEBUG="true"
export DJANGO_SECRET_KEY="local-development-key"

python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Run tests with:

```powershell
python manage.py test
```

## Configuration

| Variable | Required | Default | Notes |
| :--- | :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Yes | — | Unique secret value in production. |
| `DJANGO_DEBUG` | No | `false` | True only if set to `true`, `1`, or `yes`. |
| `DJANGO_ALLOWED_HOSTS` | Prod | `localhost,127.0.0.1` | Comma-separated host list. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Custom domain | — | HTTPS origin (e.g. `https://blog.example.com`). |
| `DATABASE_URL` | Prod | SQLite (`db.sqlite3`) | Pooled Neon PostgreSQL connection string. |
| `R2_BUCKET_NAME` | Prod | Local `media/` | Cloudflare R2 bucket name. |
| `R2_ACCESS_KEY_ID` | Prod | — | R2 API Access Key ID. |
| `R2_SECRET_ACCESS_KEY` | Prod | — | R2 API Secret Access Key. |
| `R2_ENDPOINT_URL` | Prod | — | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` |
| `R2_PUBLIC_DOMAIN` | Prod | — | Public R2 domain (e.g. `pub-xxxx.r2.dev`). |
| `EMAIL_USER` / `EMAIL_PASS` | Optional | — | SMTP credentials for password reset emails. |

## Deployment

The root `render.yaml` defines the Render Blueprint. It installs dependencies, runs `collectstatic`, and applies migrations on startup.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as GitHub Actions
    participant Render as Render Web Service
    participant Neon as Neon Postgres
    participant R2 as Cloudflare R2

    Dev->>CI: git push
    CI->>CI: check + makemigrations --check + test
    CI-->>Render: Deploy on green build
    Render->>Render: pip install & collectstatic
    Render->>Neon: python manage.py migrate
    Render->>R2: Store & serve uploaded media
```

1. Create a PostgreSQL database on [Neon](https://neon.tech) and copy the pooled `DATABASE_URL`.
2. Create a bucket on [Cloudflare R2](https://dash.cloudflare.com), enable Public Access, and create an S3 API token.
3. In [Render](https://render.com), go to **Blueprints > New Blueprint Instance**, connect this repository, and apply `render.yaml`.
4. Add `DATABASE_URL` and the `R2_*` variables in Render's **Environment** tab.

Render automatically provides `RENDER_EXTERNAL_HOSTNAME` for host/CSRF validation and terminates TLS.

## Production Checklist

- Set a strong `DJANGO_SECRET_KEY`, explicit `DJANGO_ALLOWED_HOSTS`, and `DJANGO_DEBUG=false`.
- Serve over HTTPS. Production settings redirect HTTP to HTTPS and enable one-year HSTS by default—only enable HSTS after HTTPS is verified.
- Trust the reverse proxy's HTTPS header only when TLS terminates at a trusted proxy that overwrites it.
- Run `python manage.py check --deploy` against the production environment.
- Run `python manage.py collectstatic` and serve `staticfiles/` via WhiteNoise or a CDN.
- Use managed PostgreSQL and durable object storage (Cloudflare R2) with backups.

## Quality Checks

GitHub Actions runs Django system checks, migration consistency checks, and the test suite on every push and pull request. Story lists use bounded pagination, eager-load author/profile/tag relations (`select_related` / `prefetch_related`), and index recent posts, author archives, comments, and reading lists.
