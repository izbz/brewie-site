# Brewie website

The public, client-facing site for Brewie, written in Flask. Every page leads to one call to action, **Request early access**. That form saves each request to a local SQLite database.

| Page | What's on it |
|---|---|
| `/` | Hero, what Brewie replaces, a six-part product tour with screenshots, how batches and orders flow, how the numbers stay right, keyboard speed, setup steps, FAQ |
| `/features` | Every area of the app, grouped like the app's sidebar |
| `/early-access` | The lead form: name, email, brewery (required), plus role, fermenters, packaging, current tools and a note |
| `/early-access/thanks` | Confirmation after submitting |

The copy comes from `docs/` (user guide, first brew, keyboard, hosting runbook). The screenshots in `static/img/` are copies of `docs/images/`. Re-copy them when the docs screenshots change.

## Run it

```bash
cd website
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask --app app run --port 5050 --debug
```

Open http://localhost:5050. Port 5000 is avoided because macOS uses it for AirPlay.

Tests: `.venv/bin/python -m unittest tests`

## Leads

Requests are stored in `instance/leads.sqlite3`. That folder is git-ignored. To export them:

```bash
.venv/bin/flask --app app export-leads --out leads.csv
```

Each row records which button sent the person to the form (`source`: `hero`, `nav`, `final`, `features`, `footer`).

The form is protected by a CSRF token and a hidden honeypot field. Bot submissions that fill in the honeypot are dropped without an error.

## Settings

| Variable | Default | Notes |
|---|---|---|
| `SECRET_KEY` | a development key | **Set this in production.** It signs the session cookie that holds the CSRF token |
| `CONTACT_EMAIL` | `hello@brewie.app` | Shown in the footer and on the thanks page |
| `SITE_URL` | `https://brewie.app` | Used for `sitemap.xml`, `robots.txt` and the social preview image |
| `LEADS_DB` | `instance/leads.sqlite3` | Where requests are stored |
| `SESSION_COOKIE_SECURE` | off | Set to `1` when served over HTTPS |

## Production

```bash
SECRET_KEY=… SESSION_COOKIE_SECURE=1 .venv/bin/gunicorn -w 2 -b 127.0.0.1:8000 app:app
```

Put it behind Caddy as described in the [hosting runbook](../docs/hosting-runbook.md), serving `brewie.app` and `www.brewie.app`. The `website/` folder is listed in the root `.dockerignore`, so it isn't copied into the app's image.

## Check before launch

- **Hosting claims.** The FAQ and the form page say each brewery gets its own address and database, with nightly off-site backups. This is the plan in the hosting runbook, which isn't built yet. Keep the copy in step with what ships.
- **Contact email.** `hello@brewie.app` is a placeholder until that mailbox exists.
- **Pricing.** The docs don't mention pricing, so the site doesn't either.
- **Follow-up.** Nobody is notified when a request arrives; it's only logged and saved. Check the export, or add an email or Slack notification in `early_access()` in `app.py`.
