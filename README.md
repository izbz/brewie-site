# Brewie website

The public, client-facing site for Brewie. Every page leads to one call to action, **Request early access**.

**Live site:** https://izbz.github.io/brewie-site/

> **Where to edit.** The source lives in `website/` in the private Brewie repo. [izbz/brewie-site](https://github.com/izbz/brewie-site) is a published copy that GitHub Pages builds from. Make changes in the private repo and run `website/publish.sh` ([see below](#publishing)). Changes made directly in the public repo will be overwritten or rejected.

The site can be deployed in two ways:

- **Flask:** a server that saves each request to a local SQLite database.
- **Static:** plain HTML files for GitHub Pages or any static host. The form posts to a form service such as Formspree.

| Page | What's on it |
|---|---|
| `/` | Hero, what Brewie replaces, a six-part product tour with screenshots, how batches and orders flow, how the numbers stay right, keyboard speed, setup steps, FAQ |
| `/features/` | Every area of the app, grouped like the app's sidebar |
| `/early-access/` | The lead form: name, email, brewery (required), plus role, fermenters, packaging, current tools and a note |
| `/early-access/thanks/` | Confirmation after submitting |

The copy comes from the Brewie docs (user guide, first brew, keyboard, hosting runbook). The screenshots in `static/img/` are copies of the docs' screenshots in `docs/images/`. Re-copy them when those change.

## Run it

```bash
cd website
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask --app app run --port 5050 --debug
```

Open http://localhost:5050. Port 5000 is avoided because macOS uses it for AirPlay.

Tests: `.venv/bin/python -m unittest tests` (these cover the static build too).

## Static site (GitHub Pages)

`freeze.py` renders every page through Flask and writes the results to `dist/`. Each page becomes a folder with an `index.html`, so the URLs match the Flask version. It also copies `static/` and adds `404.html`, `robots.txt`, `sitemap.xml` and `.nojekyll`.

```bash
.venv/bin/python freeze.py                       # served from the domain root
.venv/bin/python freeze.py --base-path /brewie   # served from https://<user>.github.io/brewie/
```

To look at a root build locally: `python3 -m http.server -d dist 8000`, then open http://localhost:8000.

**The form.** GitHub Pages can't run Python, so the static form can't save to SQLite.
- **With `FORM_ENDPOINT` set:** the form posts there. Any service that accepts a normal form POST works; [Formspree](https://formspree.io) works with no extra setup.
  - The page checks the fields in the browser, with the same messages as Flask.
  - It sends the request with an `_subject` of "Brewie early access: \<brewery\>".
  - The hidden `_gotcha` field is Formspree's built-in spam trap.
  - It then opens the thanks page. If the service can't be reached, it shows an error instead.
- **Without `FORM_ENDPOINT`:** the form opens the visitor's email app, addressed to `CONTACT_EMAIL` with their answers filled in.

### Publishing

GitHub's free plan can't serve Pages from a private repository. So `website/` is pushed on its own to the public repo **izbz/brewie-site**. There, `.github/workflows/pages.yml` runs the tests, builds the site and deploys it. In the private repo that workflow sits inside `website/`, where GitHub ignores it.

To publish a change, commit it in the private repo, then run:

```bash
website/publish.sh
```

The script uses `git subtree push`, which sends only the history of `website/`, never the app's code. It refuses to run while `website/` has uncommitted changes.

**One-time setup** (already done for izbz/brewie-site):

1. Create an empty **public** repository on GitHub.
2. In the private repo: `git remote add site https://github.com/izbz/brewie-site.git`, then run `website/publish.sh`.
3. In the public repo, open **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**. If the first run failed because Pages wasn't on yet, re-run it from the **Actions** tab.

**Settings in the public repo** (Settings → Secrets and variables → Actions → Variables):
- `FORM_ENDPOINT`: where the form sends requests.
- `CONTACT_EMAIL`: only if it isn't `hello@brewie.app`.

After changing a variable, re-run the workflow from **Actions → Pages → Run workflow**.

**Custom domain (optional):** set it under the public repo's Settings → Pages. The workflow then builds for the domain root instead of `/brewie-site`, and no `CNAME` file is needed.

## Leads (Flask)

Requests are stored in `instance/leads.sqlite3`. That folder is git-ignored. To export them:

```bash
.venv/bin/flask --app app export-leads --out leads.csv
```

Each request records which button sent the person to the form (`source`: `hero`, `nav`, `final`, `features`, `footer`). The static form sends the same field to the form service.

The Flask form is protected by a CSRF token and the hidden `_gotcha` field. Bot submissions that fill in `_gotcha` are dropped without an error.

## Settings

| Variable | Default | Used by | Notes |
|---|---|---|---|
| `SECRET_KEY` | a development key | Flask | **Set this in production.** It signs the session cookie that holds the CSRF token |
| `CONTACT_EMAIL` | `hello@brewie.app` | both | Shown in the footer and on the thanks page |
| `SITE_URL` | `https://brewie.app` | both | The address origin, with no path. Used for `sitemap.xml`, `robots.txt` and the social preview image |
| `LEADS_DB` | `instance/leads.sqlite3` | Flask | Where requests are stored |
| `SESSION_COOKIE_SECURE` | off | Flask | Set to `1` when served over HTTPS |
| `FORM_ENDPOINT` | none | static | Where the static form posts |
| `BASE_PATH` | none | static | The path the site lives under, e.g. `/brewie`. Same as `--base-path` |
| `CNAME` | none | static | Writes a `CNAME` file. Only for deploying from a branch; the Actions workflow doesn't need it |

## Production (Flask)

```bash
SECRET_KEY=… SESSION_COOKIE_SECURE=1 .venv/bin/gunicorn -w 2 -b 127.0.0.1:8000 'app:create_app()'
```

Put it behind Caddy as described in the hosting runbook (`docs/hosting-runbook.md` in the private repo), serving `brewie.app` and `www.brewie.app`. In the private repo, `website/` is listed in `.dockerignore`, so it isn't copied into the app's image.

## Check before launch

- **Hosting claims.** The FAQ and the form page say each brewery gets its own address and database, with nightly off-site backups. This is the plan in the hosting runbook, which isn't built yet. Keep the copy in step with what ships.
- **Contact email.** `hello@brewie.app` is a placeholder until that mailbox exists.
- **Pricing.** The docs don't mention pricing, so the site doesn't either.
- **Follow-up (Flask).** Nobody is notified when a request arrives; it's only logged and saved. Check the export, or add an email or Slack notification in `early_access()` in `app.py`. On the static site, the form service sends the notifications.
