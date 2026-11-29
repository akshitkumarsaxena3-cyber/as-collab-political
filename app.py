import os
import sqlite3
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template, request, Response

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "as-collab-political-war-room-2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "political_leads.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cand_name TEXT NOT NULL,
                constituency TEXT NOT NULL,
                election_type TEXT NOT NULL,
                selected_services TEXT,
                selected_package TEXT,
                phone TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()


def save_inquiry(data):
    cand_name = (data.get("cand_name") or "").strip()
    constituency = (data.get("constituency") or "").strip()
    election_type = (data.get("election_type") or "Vidhan Sabha (Assembly)").strip()
    selected_services = (data.get("selected_services") or "").strip()
    selected_package = (data.get("selected_package") or "").strip()
    phone = (data.get("phone") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not cand_name or not constituency or not phone:
        return False, "Please fill Candidate Name, Constituency / Area, and WhatsApp / Phone Number."

    created_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO inquiries
                (cand_name, constituency, election_type, selected_services, selected_package, phone, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cand_name,
                constituency,
                election_type,
                selected_services,
                selected_package,
                phone,
                notes,
                created_at,
            ),
        )
        conn.commit()

    return (
        True,
        f"Thank you {cand_name}! Your confidential strategy request for {constituency} ({election_type}) has been logged under bilateral NDA. Our Senior Political Strategist will connect within 2 hours.",
    )


@app.route("/", methods=["GET", "POST"])
def home():
    status_msg = ""
    status_ok = False
    if request.method == "POST":
        status_ok, status_msg = save_inquiry(request.form)
    return render_template("index.html", status_msg=status_msg, status_ok=status_ok)


@app.route("/api/inquiry", methods=["POST"])
def api_inquiry():
    payload = request.get_json(silent=True) or request.form
    ok, msg = save_inquiry(payload)
    return jsonify({"ok": ok, "message": msg}), (200 if ok else 400)


@app.route("/healthz")
def healthz():
    return jsonify({"ok": True, "service": "as-collab-political"}), 200


@app.route("/robots.txt")
def robots_txt():
    return Response("User-agent: *\nAllow: /\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base_url = request.url_root.rstrip("/")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url><loc>{base_url}/</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>
</urlset>"""
    return Response(xml, mimetype="application/xml")


application = app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "False").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
