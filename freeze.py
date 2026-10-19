"""Build the site as plain files for GitHub Pages (or any static host).

    python freeze.py                                  # writes dist/, served from the domain root
    python freeze.py --base-path /brewie              # for https://<user>.github.io/brewie/
    FORM_ENDPOINT=https://formspree.io/f/abcd1234 python freeze.py

GitHub Pages can't run Flask, so the early-access form posts to FORM_ENDPOINT
(any form service that accepts a normal form POST, such as Formspree). With no
endpoint, the form opens the visitor's email app addressed to CONTACT_EMAIL.
"""

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

from app import BASE_DIR, create_app

# Each page and the file it becomes. Folders with index.html keep the same URLs as Flask.
PAGES = {
    "/": "index.html",
    "/features/": "features/index.html",
    "/early-access/": "early-access/index.html",
    "/early-access/thanks/": "early-access/thanks/index.html",
    "/robots.txt": "robots.txt",
    "/sitemap.xml": "sitemap.xml",
}
MARKER = ".brewie-static"


def build(out, base_path="", site_url=None, form_endpoint=None, contact_email=None, cname=None):
    out = Path(out).resolve()
    base_path = "/" + base_path.strip("/") if base_path.strip("/") else ""

    # Only ever wipe a folder this script made.
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise SystemExit(f"{out} isn't empty and wasn't made by freeze.py; refusing to overwrite it.")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    config = {"TESTING": True, "STATIC_BUILD": True, "SECRET_KEY": "static-build",
              # Nothing is stored during a build, but keep the real leads file out of it anyway.
              "LEADS_DB": str(Path(tempfile.gettempdir()) / "brewie-freeze.sqlite3")}
    if site_url:
        config["SITE_URL"] = site_url.rstrip("/")
    if form_endpoint is not None:
        config["FORM_ENDPOINT"] = form_endpoint
    if contact_email:
        config["CONTACT_EMAIL"] = contact_email
    app = create_app(config)
    client = app.test_client()
    base_url = f"http://localhost{base_path}"

    def write(rel, body):
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)

    for path, rel in PAGES.items():
        response = client.get(path, base_url=base_url)
        if response.status_code != 200:
            raise SystemExit(f"{path} returned {response.status_code}")
        write(rel, response.data)

    # GitHub Pages serves 404.html for any missing path.
    response = client.get("/this-page-does-not-exist/", base_url=base_url)
    write("404.html", response.data)

    shutil.copytree(BASE_DIR / "static", out / "static")
    (out / ".nojekyll").touch()  # serve the files as they are, without Jekyll
    (out / MARKER).touch()
    if cname:
        (out / "CNAME").write_text(cname.strip() + "\n")

    endpoint = app.config["FORM_ENDPOINT"]
    print(f"Built {len(PAGES) + 1} pages into {out}")
    print(f"  base path:  {base_path or '/'}")
    print(f"  site URL:   {app.config['SITE_URL']}")
    print(f"  form posts: {endpoint or 'nowhere; FORM_ENDPOINT is not set, so the form opens an email to ' + app.config['CONTACT_EMAIL']}")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(BASE_DIR / "dist"), help="output folder (default: website/dist)")
    parser.add_argument("--base-path", default=os.environ.get("BASE_PATH", ""),
                        help="URL path the site lives under, e.g. /brewie for a GitHub project site (env BASE_PATH)")
    parser.add_argument("--site-url", default=os.environ.get("SITE_URL"),
                        help="origin used in the sitemap and link previews, e.g. https://you.github.io (env SITE_URL)")
    parser.add_argument("--form-endpoint", default=os.environ.get("FORM_ENDPOINT"),
                        help="where the form posts, e.g. https://formspree.io/f/abcd1234 (env FORM_ENDPOINT)")
    parser.add_argument("--contact-email", default=os.environ.get("CONTACT_EMAIL"), help="env CONTACT_EMAIL")
    parser.add_argument("--cname", default=os.environ.get("CNAME"),
                        help="custom domain to write to a CNAME file, e.g. brewie.app (env CNAME)")
    args = parser.parse_args(argv)
    build(args.out, args.base_path, args.site_url, args.form_endpoint, args.contact_email, args.cname)


if __name__ == "__main__":
    sys.exit(main())
