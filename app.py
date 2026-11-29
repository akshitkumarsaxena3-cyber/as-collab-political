import json
import os
import smtplib
import sqlite3
import threading
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from flask import Flask, jsonify, render_template, request, Response

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "as-collab-political-war-room-2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "political_leads.db")

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "akshitkumarsaxena3@gmail.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ascollab-admin-2026")
SYNC_API_KEY = os.environ.get("SYNC_API_KEY", "ascollab_master_sync_key_2026")
ASCOLLAB_SYNC_URLS = [
    "https://ascollab.in/api/sync/growth-inquiry",
    "https://as-collab-brand-portal.onrender.com/api/sync/growth-inquiry",
]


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


def _send_email_async(lead):
    smtp_pass = os.environ.get("GMAIL_APP_PASSWORD") or os.environ.get("SMTP_AGENT_PASSWORD")
    if not smtp_pass or not ADMIN_EMAIL:
        return
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[AS Collab Political Lead] {lead['cand_name']} — {lead['constituency']}"
        msg["From"] = ADMIN_EMAIL
        msg["To"] = ADMIN_EMAIL
        msg.set_content(
            f"New Confidential Political Inquiry (poll.ascollab.in)\n\n"
            f"Candidate / Coordinator: {lead['cand_name']}\n"
            f"Phone / WhatsApp: {lead['phone']}\n"
            f"Constituency / Area: {lead['constituency']}\n"
            f"Election Level: {lead['election_type']}\n"
            f"Selected Package: {lead['selected_package'] or 'Not specified'}\n"
            f"Selected Services: {lead['selected_services'] or 'Not specified'}\n"
            f"Notes: {lead['notes'] or '-'}\n"
            f"Submitted At (UTC): {lead['created_at']}\n"
        )
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
            server.login(ADMIN_EMAIL, smtp_pass)
            server.send_message(msg)
    except Exception:
        pass


def _sync_to_ascollab_admin(lead):
    payload = json.dumps(
        {
            "sync_key": SYNC_API_KEY,
            "brand_name": f"[POLITICAL] {lead['cand_name']} — {lead['constituency']}",
            "contact_name": lead["cand_name"],
            "contact_email": "",
            "contact_phone": lead["phone"],
            "website_url": "https://poll.ascollab.in",
            "niche": "Political Campaign",
            "sub_category": lead["election_type"],
            "primary_marketplace": lead["selected_package"] or "Custom Political Plan",
            "notes": f"Constituency: {lead['constituency']} | Services: {lead['selected_services'] or '-'} | Notes: {lead['notes'] or '-'}",
            "status": "New Political Lead",
            "payment_status": "NDA Consultation",
            "payment_amount": 0,
        }
    ).encode("utf-8")

    for sync_url in ASCOLLAB_SYNC_URLS:
        try:
            req = urllib.request.Request(
                sync_url,
                data=payload,
                headers={"Content-Type": "application/json", "X-Sync-Key": SYNC_API_KEY},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    break
        except Exception:
            continue


def save_inquiry(data):
    cand_name = (data.get("cand_name") or "").strip()
    constituency = (data.get("constituency") or "").strip()
    election_type = (data.get("election_type") or "Vidhan Sabha (Assembly)").strip()
    selected_services = (data.get("selected_services") or "").strip()
    selected_package = (data.get("selected_package") or "").strip()
    phone = (data.get("phone") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not cand_name or not constituency or not phone:
        return False, "Please fill Candidate Name, Constituency / Area, and WhatsApp / Phone Number.", None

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

    lead = {
        "cand_name": cand_name,
        "constituency": constituency,
        "election_type": election_type,
        "selected_services": selected_services,
        "selected_package": selected_package,
        "phone": phone,
        "notes": notes,
        "created_at": created_at,
    }
    threading.Thread(target=_send_email_async, args=(lead,), daemon=True).start()
    threading.Thread(target=_sync_to_ascollab_admin, args=(lead,), daemon=True).start()

    return (
        True,
        f"Thank you {cand_name}! Your confidential strategy request for {constituency} ({election_type}) has been logged under bilateral NDA. Our Senior Political Strategist will connect within 2 hours.",
        lead,
    )


@app.route("/", methods=["GET", "POST"])
def home():
    status_msg = ""
    status_ok = False
    if request.method == "POST":
        status_ok, status_msg, _ = save_inquiry(request.form)
    return render_template("index.html", status_msg=status_msg, status_ok=status_ok)


@app.route("/api/inquiry", methods=["POST"])
def api_inquiry():
    payload = request.get_json(silent=True) or request.form
    ok, msg, lead = save_inquiry(payload)
    return jsonify({"ok": ok, "message": msg, "lead": lead}), (200 if ok else 400)


@app.route("/admin", methods=["GET", "POST"])
@app.route("/admin/leads", methods=["GET", "POST"])
def admin_leads():
    key = request.args.get("key") or request.form.get("key") or ""
    if key != ADMIN_PASSWORD:
        return (
            """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Admin Leads — AS Collab Political</title>
            <script src="https://cdn.tailwindcss.com"></script></head>
            <body class="bg-[#050811] text-slate-100 min-h-screen flex items-center justify-center p-4">
            <form method="POST" class="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-sm space-y-4">
                <h1 class="text-lg font-extrabold text-white">AS Collab Political — Leads Vault</h1>
                <input type="password" name="key" required placeholder="Enter Admin Password" class="w-full bg-slate-950 border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-white">
                <button type="submit" class="w-full py-2.5 rounded-xl bg-amber-400 text-slate-950 font-bold text-sm">Unlock Leads</button>
            </form></body></html>""",
            401 if request.method == "POST" else 200,
        )

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM inquiries ORDER BY id DESC").fetchall()

    rows_html = ""
    for r in rows:
        rows_html += f"""
        <tr class="border-b border-slate-800 hover:bg-slate-900/60">
            <td class="p-3 text-xs text-slate-400">#{r['id']}</td>
            <td class="p-3 text-sm font-bold text-white">{r['cand_name']}</td>
            <td class="p-3 text-sm text-emerald-300">{r['phone']}</td>
            <td class="p-3 text-sm text-slate-200">{r['constituency']}</td>
            <td class="p-3 text-xs text-amber-300">{r['election_type']}</td>
            <td class="p-3 text-xs text-slate-300">{r['selected_package'] or '-'}</td>
            <td class="p-3 text-xs text-slate-300">{r['selected_services'] or '-'}</td>
            <td class="p-3 text-xs text-slate-400">{r['notes'] or '-'}</td>
            <td class="p-3 text-xs text-slate-500">{r['created_at'][:19].replace('T', ' ')} UTC</td>
        </tr>"""

    if not rows_html:
        rows_html = '<tr><td colspan="9" class="p-6 text-center text-sm text-slate-400">Abhi tak koi form submission nahi aaya hai.</td></tr>'

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Admin Leads — AS Collab Political</title>
    <script src="https://cdn.tailwindcss.com"></script></head>
    <body class="bg-[#050811] text-slate-100 min-h-screen p-4 sm:p-8">
        <div class="max-w-7xl mx-auto">
            <div class="flex flex-wrap items-center justify-between gap-4 mb-6">
                <div>
                    <h1 class="text-2xl font-black text-white">Confidential Political Leads ({len(rows)})</h1>
                    <p class="text-xs text-slate-400 mt-1">Stored in political_leads.db + emailed to {ADMIN_EMAIL} when SMTP is configured.</p>
                </div>
                <a href="/" class="px-4 py-2 rounded-xl bg-slate-800 text-xs font-bold text-white">&larr; Back to Site</a>
            </div>
            <div class="overflow-x-auto bg-slate-900/80 border border-slate-800 rounded-2xl">
                <table class="w-full text-left border-collapse">
                    <thead><tr class="border-b border-slate-700 text-[11px] uppercase text-slate-400">
                        <th class="p-3">ID</th><th class="p-3">Name</th><th class="p-3">Phone</th><th class="p-3">Constituency</th>
                        <th class="p-3">Level</th><th class="p-3">Package</th><th class="p-3">Services</th><th class="p-3">Notes</th><th class="p-3">Time</th>
                    </tr></thead>
                    <tbody>{rows_html}</tbody>
                </table>
            </div>
        </div>
    </body></html>"""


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
