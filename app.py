"""Brewie marketing site: the product pages and the early-access form.

Run it with:  flask --app app run --port 5050 --debug   (Flask finds create_app)
Export leads: flask --app app export-leads --out leads.csv
Static build: python freeze.py   (for GitHub Pages; see README)
"""

import csv
import logging
import os
import re
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import click
from flask import (
    Flask,
    Response,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from icons import icon

BASE_DIR = Path(__file__).resolve().parent

# Choices for the early-access form. The first item of each pair is what's stored.
ROLES = [
    ("owner", "Owner / founder"),
    ("brewer", "Head brewer"),
    ("operations", "Operations / production"),
    ("sales", "Sales / admin"),
    ("other", "Something else"),
]
FERMENTERS = [
    ("none", "Not brewing yet"),
    ("1-3", "1–3"),
    ("4-8", "4–8"),
    ("9-15", "9–15"),
    ("16+", "16 or more"),
]
PACKAGING = [
    ("kegs", "Kegs"),
    ("casks", "Casks"),
    ("cans", "Cans"),
    ("bottles", "Bottles"),
]
CURRENT_TOOLS = [
    ("spreadsheets", "Spreadsheets"),
    ("paper", "Paper or a whiteboard"),
    ("software", "Other brewery software"),
    ("nothing", "Nothing yet"),
]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SOURCE_RE = re.compile(r"[^a-z0-9-]")

# Shared with the static site's browser-side validation, so both say the same thing.
ERRORS = {
    "name": "Tell us what to call you.",
    "email_missing": "We need an email to reach you.",
    "email_invalid": "That doesn't look like an email address.",
    "brewery": "What's the brewery called? A working name is fine.",
}

# Bots fill in every field, including this one hidden from people. Formspree
# recognises the same name, so it also works on the static site.
HONEYPOT = "_gotcha"

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    name         TEXT NOT NULL,
    email        TEXT NOT NULL,
    brewery      TEXT NOT NULL,
    role         TEXT,
    fermenters   TEXT,
    packaging    TEXT,
    current_tool TEXT,
    message      TEXT,
    source       TEXT,
    user_agent   TEXT
);
"""
LEAD_FIELDS = [
    "id", "created_at", "name", "email", "brewery", "role", "fermenters",
    "packaging", "current_tool", "message", "source", "user_agent",
]


def create_app(test_config=None):
    app = Flask(__name__, instance_path=str(BASE_DIR / "instance"))
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        LEADS_DB=os.environ.get("LEADS_DB", str(Path(app.instance_path) / "leads.sqlite3")),
        CONTACT_EMAIL=os.environ.get("CONTACT_EMAIL") or "hello@brewie.app",
        SITE_URL=(os.environ.get("SITE_URL") or "https://brewie.app").rstrip("/"),
        # Set by freeze.py. The static site posts the form to FORM_ENDPOINT instead of to Flask.
        STATIC_BUILD=False,
        FORM_ENDPOINT=os.environ.get("FORM_ENDPOINT", ""),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
    )
    if test_config:
        app.config.update(test_config)

    app.logger.setLevel(logging.INFO)
    if app.config["SECRET_KEY"] == "dev-only-change-me" and not (app.debug or app.testing):
        app.logger.warning("SECRET_KEY is not set; using the development key. Set it before going live.")

    Path(app.config["LEADS_DB"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)

    register_template_helpers(app)
    register_routes(app)
    register_cli(app)
    return app


# --- Database -----------------------------------------------------------------


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["LEADS_DB"])
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)  # cheap, and recreates the table if the file was removed
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def save_lead(lead):
    db = get_db()
    cur = db.execute(
        """INSERT INTO leads (created_at, name, email, brewery, role, fermenters,
                              packaging, current_tool, message, source, user_agent)
           VALUES (:created_at, :name, :email, :brewery, :role, :fermenters,
                   :packaging, :current_tool, :message, :source, :user_agent)""",
        lead,
    )
    db.commit()
    return cur.lastrowid


# --- Templates ------------------------------------------------------------------


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def register_template_helpers(app):
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["icon"] = icon

    @app.context_processor
    def site_globals():
        return {
            "contact_email": app.config["CONTACT_EMAIL"],
            "site_url": app.config["SITE_URL"],
            "year": datetime.now().year,
            "static_build": app.config["STATIC_BUILD"],
            "form_endpoint": app.config["FORM_ENDPOINT"],
            "error_messages": ERRORS,
            "honeypot": HONEYPOT,
        }


# --- Early-access form --------------------------------------------------------------


def clean(value, limit):
    return " ".join((value or "").split())[:limit]


def validate_lead(form):
    """Returns (values, errors). Values are what gets stored and re-shown on error."""
    choice = lambda field, options: form.get(field) if form.get(field) in dict(options) else ""
    values = {
        "name": clean(form.get("name"), 120),
        "email": clean(form.get("email"), 200).lower(),
        "brewery": clean(form.get("brewery"), 160),
        "role": choice("role", ROLES),
        "fermenters": choice("fermenters", FERMENTERS),
        "packaging": [p for p in form.getlist("packaging") if p in dict(PACKAGING)],
        "current_tool": choice("current_tool", CURRENT_TOOLS),
        "message": (form.get("message") or "").strip()[:2000],
        "source": SOURCE_RE.sub("", (form.get("source") or "").lower())[:40],
    }
    errors = {}
    if not values["name"]:
        errors["name"] = ERRORS["name"]
    if not values["email"]:
        errors["email"] = ERRORS["email_missing"]
    elif not EMAIL_RE.match(values["email"]):
        errors["email"] = ERRORS["email_invalid"]
    if not values["brewery"]:
        errors["brewery"] = ERRORS["brewery"]
    return values, errors


def register_routes(app):
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/features/")
    def features():
        return render_template("features.html")

    @app.route("/early-access/", methods=["GET", "POST"])
    def early_access():
        options = dict(roles=ROLES, fermenters=FERMENTERS, packaging=PACKAGING, current_tools=CURRENT_TOOLS)
        if request.method == "GET":
            source = SOURCE_RE.sub("", request.args.get("from", "").lower())[:40]
            return render_template("early_access.html", values={"source": source, "packaging": []}, errors={}, **options)

        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, "Your session expired. Reload the page and try again.")

        if request.form.get(HONEYPOT):
            app.logger.info("Dropped an early-access submission that filled the honeypot")
            return redirect(url_for("thanks"))

        values, errors = validate_lead(request.form)
        if errors:
            return render_template("early_access.html", values=values, errors=errors, **options), 422

        lead_id = save_lead({
            **values,
            "packaging": ",".join(values["packaging"]),
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "user_agent": (request.user_agent.string or "")[:300],
        })
        app.logger.info("New early-access request #%s from %s (%s)", lead_id, values["brewery"], values["email"])
        session["lead_name"] = values["name"].split(" ")[0]
        return redirect(url_for("thanks"))

    @app.get("/early-access/thanks/")
    def thanks():
        return render_template("thanks.html", first_name=session.pop("lead_name", None))

    @app.get("/robots.txt")
    def robots():
        site = app.config["SITE_URL"]
        body = f"User-agent: *\nDisallow: {url_for('thanks')}\nSitemap: {site}{url_for('sitemap')}\n"
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        urls = "".join(
            f"<url><loc>{app.config['SITE_URL']}{url_for(name)}</loc></url>"
            for name in ("index", "features", "early_access")
        )
        body = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
        return Response(body, mimetype="application/xml")

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, title="We can't find that page",
                               message="It may have moved, or the link might be mistyped."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, title="Something went wrong",
                               message=e.description), 400


# --- CLI -------------------------------------------------------------------------


def register_cli(app):
    @app.cli.command("export-leads")
    @click.option("--out", type=click.Path(dir_okay=False, writable=True), help="CSV file to write (default: stdout).")
    def export_leads(out):
        """Write every early-access request to CSV."""
        rows = get_db().execute(f"SELECT {', '.join(LEAD_FIELDS)} FROM leads ORDER BY id").fetchall()
        handle = open(out, "w", newline="") if out else sys.stdout
        try:
            writer = csv.writer(handle)
            writer.writerow(LEAD_FIELDS)
            writer.writerows(tuple(r) for r in rows)
        finally:
            if out:
                handle.close()
        if out:
            click.echo(f"Wrote {len(rows)} lead(s) to {out}", err=True)

