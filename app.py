"""Brew Hut — Full-stack Flask application for Chai · Coffee · More."""

from __future__ import annotations

import csv
import hmac
import io
import os
import re
import secrets
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any

from flask import (
    Flask,
    Response,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
IST = timezone(timedelta(hours=5, minutes=30))

# Central cafe configuration — swap these values to customize Brew Hut for your branch
CAFE_INFO: dict[str, Any] = {
    "name": "Brew Hut",
    "tagline": "Chai · Coffee · More",
    "established": "2026",
    "street": "14 Temple Road, Vontikoppal",
    "city": "Mysuru",
    "region": "Karnataka",
    "postal_code": "570002",
    "country": "India",
    "phone_display": "+91 821 412 8840",
    "phone_href": "+918214128840",
    "whatsapp_href": "https://wa.me/918214128840?text=Hello%20Brew%20Hut%2C%20I%20would%20like%20to%20enquire%20about%20an%20order.",
    "instagram_handle": "@brewhut.mysuru",
    "instagram_href": "https://www.instagram.com/",
    "facebook_href": "https://www.facebook.com/",
    "youtube_href": "https://www.youtube.com/",
    "email": "hello@brewhut.in",
    "hours_display": "Daily, 7:30 AM – 9:30 PM",
    "opening_time": "07:30",
    "closing_time": "21:30",
    "map_embed_url": (
        "https://www.openstreetmap.org/export/embed.html"
        "?bbox=76.6210%2C12.3130%2C76.6350%2C12.3250&layer=mapnik&marker=12.3190%2C76.6280"
    ),
    "map_link_url": "https://www.openstreetmap.org/?mlat=12.3190&mlon=76.6280#map=16/12.3190/76.6280",
}

CATEGORIES = ("Chai", "Coffee", "Snacks", "Bakery")
ORDER_STATUSES = ("new", "preparing", "ready", "completed", "cancelled")

SEED_MENU = [
    (
        "kadak-masala-chai",
        "Kadak Masala Chai",
        "Chai",
        60,
        "Assam CTC simmered slow with crushed green cardamom, fresh ginger, and whole cloves in a clay kulhad.",
        "/static/img/masala-chai.png",
        1,
        1,
    ),
    (
        "spiced-sulaimani-tea",
        "Spiced Sulaimani Tea",
        "Chai",
        75,
        "Amber-clear Malabar black tea infused with Ceylon cinnamon, fresh lemon, jaggery, and garden mint.",
        "/static/img/sulaimani-chai.png",
        1,
        2,
    ),
    (
        "kesar-badam-chai",
        "Kesar Badam Chai",
        "Chai",
        95,
        "Velvety milk chai steeped with Kashmiri saffron threads and toasted slivered almonds.",
        "/static/img/about-cup.png",
        1,
        3,
    ),
    (
        "mysuru-filter-kaapi",
        "Mysuru Filter Kaapi",
        "Coffee",
        70,
        "Chikmagalur 80:20 peaberry decoction poured frothy into a traditional brass davara and tumbler.",
        "/static/img/filter-kaapi.png",
        1,
        4,
    ),
    (
        "jaggery-hazelnut-latte",
        "Jaggery Hazelnut Latte",
        "Coffee",
        155,
        "Double-shot estate espresso folded into steamed milk, palm jaggery syrup, and roasted hazelnut.",
        "/static/img/creamy-latte.png",
        1,
        5,
    ),
    (
        "coorg-estate-cold-brew",
        "Coorg Estate Cold Brew",
        "Coffee",
        165,
        "18-hour cold-steeped shade-grown Arabica over crystal ice with an optional splash of sweet cream.",
        "/static/img/cold-brew.png",
        1,
        6,
    ),
    (
        "irani-bun-maska",
        "Irani Bun Maska",
        "Snacks",
        85,
        "Pillowy sweet milk bun lightly toasted on cast iron and slathered with cultured white butter.",
        "/static/img/bun-maska.png",
        1,
        7,
    ),
    (
        "coorg-pepper-toast",
        "Chai & Bun Pairing",
        "Snacks",
        135,
        "A steaming clay kulhad of our house masala chai served alongside warm buttered bun maska.",
        "/static/img/chai-bun-combo.png",
        1,
        8,
    ),
    (
        "herb-butter-platter",
        "Artisan Breakfast Plate",
        "Snacks",
        145,
        "Warm toasted bun maska paired with rosemary-garlic butter and a crisp house bake.",
        "/static/img/about-plate.png",
        1,
        9,
    ),
    (
        "flaky-butter-croissant",
        "Flaky Butter Croissant",
        "Bakery",
        140,
        "27-layer laminated sourdough pastry baked golden every morning with cultured Normandy-style butter.",
        "/static/img/butter-croissant.png",
        1,
        10,
    ),
    (
        "cardamom-walnut-cake",
        "Cardamom Walnut Cake",
        "Bakery",
        160,
        "Tender tea-time crumb scented with freshly ground green cardamom and topped with roasted walnuts.",
        "/static/img/cardamom-cake.png",
        1,
        11,
    ),
    (
        "dark-chocolate-brownie",
        "Kaapi & Tea Cake Pairing",
        "Bakery",
        210,
        "Frothy Mysuru brass-davara filter kaapi paired with a generous slice of cardamom walnut tea cake.",
        "/static/img/kaapi-cake-combo.png",
        1,
        12,
    ),
]

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s.]+\.[^@\s]{2,}$")


def create_app() -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__, static_folder="public/static", static_url_path="/static")
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    secret_key = os.environ.get("SECRET_KEY", "").strip()
    if not secret_key:
        secret_key = secrets.token_hex(32)
    app.config["SECRET_KEY"] = secret_key
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    db_path = resolve_database_path()
    try:
        init_db(db_path)
    except (OSError, sqlite3.OperationalError):
        fallback_path = os.path.join(tempfile.gettempdir(), "brew_hut.db")
        if os.path.abspath(db_path) != os.path.abspath(fallback_path):
            db_path = fallback_path
            init_db(db_path)
        else:
            raise
    app.config["DATABASE_PATH"] = db_path

    @app.teardown_appcontext
    def close_db(_exc: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        return {
            "cafe": CAFE_INFO,
            "current_year": datetime.now(IST).year,
        }

    # --- Public Pages & SEO ---

    @app.get("/")
    def index() -> str:
        grouped = fetch_grouped_menu()
        recent_feedback = fetch_recent_feedback(limit=4)
        return render_template(
            "index.html",
            grouped_menu=grouped,
            categories=CATEGORIES,
            recent_feedback=recent_feedback,
        )

    @app.get("/favicon.ico")
    def favicon_ico() -> Response:
        return redirect(url_for("static", filename="favicon.png"), code=308)

    @app.get("/robots.txt")
    def robots_txt() -> Response:
        sitemap_url = url_for("sitemap_xml", _external=True)
        body = (
            "User-agent: *\n"
            "Allow: /\n"
            "Disallow: /admin\n"
            f"Sitemap: {sitemap_url}\n"
        )
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap_xml() -> Response:
        base = request.url_root.rstrip("/")
        lastmod = datetime.now(IST).date().isoformat()
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            "  <url>\n"
            f"    <loc>{base}/</loc>\n"
            f"    <lastmod>{lastmod}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            "    <priority>1.0</priority>\n"
            "  </url>\n"
            "</urlset>\n"
        )
        return Response(xml, mimetype="application/xml")

    # --- JSON REST API ---

    @app.get("/api/menu")
    def api_menu() -> Response:
        grouped = fetch_grouped_menu()
        return jsonify({"categories": list(CATEGORIES), "menu": grouped})

    @app.post("/api/order")
    def api_order() -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        try:
            customer_name = clean_text(payload.get("name"), "Name", min_len=2, max_len=80)
            phone = validate_phone(payload.get("phone"))
            notes = clean_text(
                payload.get("notes", ""), "Order notes", min_len=0, max_len=300
            )
            raw_items = payload.get("items")
            if not isinstance(raw_items, list) or not raw_items:
                raise ValueError("Your cart is empty. Add at least one item before ordering.")
            if len(raw_items) > 30:
                raise ValueError("Too many line items in a single order.")

            requested_qty: dict[int, int] = {}
            for entry in raw_items:
                if not isinstance(entry, dict):
                    raise ValueError("Invalid item format in cart.")
                item_id = parse_int(entry.get("id"), "Menu item ID", minimum=1)
                qty = parse_int(entry.get("qty"), "Quantity", minimum=1, maximum=20)
                requested_qty[item_id] = requested_qty.get(item_id, 0) + qty
                if requested_qty[item_id] > 20:
                    raise ValueError("Maximum 20 units per item in a single order.")
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

        db = get_db()
        placeholders = ",".join("?" for _ in requested_qty)
        rows = db.execute(
            f"SELECT id, name, price_inr, available FROM menu_items WHERE id IN ({placeholders})",
            tuple(requested_qty.keys()),
        ).fetchall()
        items_by_id = {row["id"]: row for row in rows}

        verified_lines: list[tuple[int, str, int, int, int]] = []
        total_inr = 0
        for item_id, qty in requested_qty.items():
            row = items_by_id.get(item_id)
            if row is None or not row["available"]:
                return (
                    jsonify(
                        {
                            "error": "One or more selected items are currently unavailable. Please refresh the menu."
                        }
                    ),
                    400,
                )
            unit_price = int(row["price_inr"])
            line_total = unit_price * qty
            total_inr += line_total
            verified_lines.append((item_id, row["name"], unit_price, qty, line_total))

        created_at = now_iso()
        with db:
            cur = db.execute(
                """
                INSERT INTO orders (customer_name, phone, notes, total_inr, status, created_at)
                VALUES (?, ?, ?, ?, 'new', ?)
                """,
                (customer_name, phone, notes, total_inr, created_at),
            )
            order_id = int(cur.lastrowid)
            db.executemany(
                """
                INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price_inr, quantity, line_total_inr)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (order_id, mid, mname, uprice, qty, ltotal)
                    for mid, mname, uprice, qty, ltotal in verified_lines
                ],
            )

        return (
            jsonify(
                {
                    "order_id": order_id,
                    "customer_name": customer_name,
                    "total_inr": total_inr,
                    "status": "new",
                    "created_at": created_at,
                    "items": [
                        {
                            "id": mid,
                            "name": mname,
                            "unit_price_inr": uprice,
                            "qty": qty,
                            "line_total_inr": ltotal,
                        }
                        for mid, mname, uprice, qty, ltotal in verified_lines
                    ],
                }
            ),
            201,
        )

    @app.get("/api/feedback")
    def api_feedback_list() -> Response:
        return jsonify({"feedback": fetch_recent_feedback(limit=6)})

    @app.post("/api/feedback")
    def api_feedback_create() -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        try:
            name = clean_text(payload.get("name"), "Name", min_len=2, max_len=80)
            rating = parse_int(payload.get("rating"), "Rating", minimum=1, maximum=5)
            favorite_item = clean_text(
                payload.get("favorite_item", ""), "Favourite item", min_len=0, max_len=80
            )
            comment = clean_text(
                payload.get("comment"), "Feedback", min_len=5, max_len=600
            )
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

        created_at = now_iso()
        db = get_db()
        with db:
            cur = db.execute(
                """
                INSERT INTO feedbacks (name, rating, favorite_item, comment, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, rating, favorite_item, comment, created_at),
            )
            fb_id = int(cur.lastrowid)

        return (
            jsonify(
                {
                    "feedback_id": fb_id,
                    "item": {
                        "id": fb_id,
                        "name": name,
                        "rating": rating,
                        "favorite_item": favorite_item,
                        "comment": comment,
                        "created_at": created_at,
                    },
                    "message": "Thank you for sharing your visit with Brew Hut.",
                }
            ),
            201,
        )

    @app.post("/api/contact")
    def api_contact() -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        try:
            name = clean_text(payload.get("name"), "Name", min_len=2, max_len=80)
            email = validate_email(payload.get("email"))
            message = clean_text(
                payload.get("message"), "Message", min_len=10, max_len=1200
            )
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

        created_at = now_iso()
        db = get_db()
        with db:
            cur = db.execute(
                """
                INSERT INTO contacts (name, email, message, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (name, email, message, created_at),
            )
            contact_id = int(cur.lastrowid)

        return (
            jsonify(
                {
                    "contact_id": contact_id,
                    "message": "Thank you for writing to Brew Hut. We will reply within a day.",
                }
            ),
            201,
        )

    # --- Admin Portal ---

    @app.route("/admin", methods=["GET", "POST"])
    def admin() -> Response | str:
        admin_password = os.environ.get("ADMIN_PASSWORD", "")
        error: str | None = None

        if request.method == "POST":
            verify_csrf(request.form.get("csrf_token"))
            submitted = request.form.get("password", "")
            if not admin_password:
                error = (
                    "ADMIN_PASSWORD is not configured in the server environment. "
                    "Set ADMIN_PASSWORD and restart the app."
                )
            elif hmac.compare_digest(submitted, admin_password):
                session["admin_authenticated"] = True
                return redirect(url_for("admin"))
            else:
                error = "Incorrect admin password."

        if not session.get("admin_authenticated"):
            return render_template(
                "admin.html",
                authenticated=False,
                env_configured=bool(admin_password),
                error=error,
                csrf_token=get_csrf_token(),
            )

        db = get_db()
        orders_rows = db.execute(
            """
            SELECT o.*, GROUP_CONCAT(oi.quantity || '× ' || oi.item_name, ', ') AS summary
            FROM orders o
            LEFT JOIN order_items oi ON oi.order_id = o.id
            GROUP BY o.id
            ORDER BY o.id DESC
            LIMIT 100
            """
        ).fetchall()
        feedback_rows = db.execute(
            "SELECT * FROM feedbacks ORDER BY id DESC LIMIT 100"
        ).fetchall()
        contacts_rows = db.execute(
            "SELECT * FROM contacts ORDER BY id DESC LIMIT 100"
        ).fetchall()

        return render_template(
            "admin.html",
            authenticated=True,
            orders=orders_rows,
            feedbacks=feedback_rows,
            contacts=contacts_rows,
            statuses=ORDER_STATUSES,
            csrf_token=get_csrf_token(),
        )

    @app.post("/admin/logout")
    def admin_logout() -> Response:
        verify_csrf(request.form.get("csrf_token"))
        session.pop("admin_authenticated", None)
        return redirect(url_for("admin"))

    @app.post("/admin/orders/<int:order_id>/status")
    @require_admin
    def admin_update_order_status(order_id: int) -> Response:
        verify_csrf(request.form.get("csrf_token"))
        new_status = request.form.get("status", "").strip()
        if new_status not in ORDER_STATUSES:
            abort(400)
        db = get_db()
        with db:
            db.execute(
                "UPDATE orders SET status = ? WHERE id = ?",
                (new_status, order_id),
            )
        return redirect(url_for("admin"))

    @app.get("/admin/export/<string:dataset>.csv")
    @require_admin
    def admin_export_csv(dataset: str) -> Response:
        db = get_db()
        output = io.StringIO()
        writer = csv.writer(output)

        if dataset == "orders":
            writer.writerow(
                ["ID", "Customer Name", "Phone", "Items", "Total INR", "Status", "Notes", "Created At"]
            )
            rows = db.execute(
                """
                SELECT o.id, o.customer_name, o.phone,
                       COALESCE(GROUP_CONCAT(oi.quantity || 'x ' || oi.item_name, '; '), '') AS summary,
                       o.total_inr, o.status, o.notes, o.created_at
                FROM orders o
                LEFT JOIN order_items oi ON oi.order_id = o.id
                GROUP BY o.id
                ORDER BY o.id DESC
                """
            ).fetchall()
        elif dataset == "feedback":
            writer.writerow(
                ["ID", "Name", "Rating", "Favourite Item", "Comment", "Submitted At"]
            )
            rows = db.execute(
                """
                SELECT id, name, rating, favorite_item, comment, created_at
                FROM feedbacks ORDER BY id DESC
                """
            ).fetchall()
        elif dataset == "contacts":
            writer.writerow(["ID", "Name", "Email", "Message", "Created At"])
            rows = db.execute(
                "SELECT id, name, email, message, created_at FROM contacts ORDER BY id DESC"
            ).fetchall()
        else:
            abort(404)

        for row in rows:
            writer.writerow([sanitize_csv_cell(v) for v in row])

        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="brew_hut_{dataset}.csv"'
            },
        )

    # --- Error Handlers ---

    @app.errorhandler(404)
    def not_found(_err: Exception) -> tuple[Response | str, int]:
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(_err: Exception) -> tuple[Response | str, int]:
        if request.path.startswith("/api/"):
            return jsonify({"error": "Unexpected server error. Please try again."}), 500
        return render_template("404.html", is_server_error=True), 500

    return app


# --- Database & Helpers ---


def resolve_database_path() -> str:
    """Return a writable SQLite path, using the temp directory on serverless hosts."""
    configured = os.environ.get("DATABASE_PATH", "").strip()
    is_serverless = bool(
        os.environ.get("VERCEL")
        or os.environ.get("VERCEL_ENV")
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    )
    if configured:
        if is_serverless and not os.path.isabs(configured):
            return os.path.join(tempfile.gettempdir(), configured)
        return configured
    if is_serverless or not os.access(BASE_DIR, os.W_OK):
        return os.path.join(tempfile.gettempdir(), "brew_hut.db")
    return os.path.join(BASE_DIR, "brew_hut.db")


def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection with row factory and FK enforcement."""
    if "db" not in g:
        from flask import current_app

        db_path = current_app.config["DATABASE_PATH"]
        if not os.path.exists(db_path):
            init_db(db_path)
        conn = sqlite3.connect(db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def init_db(db_path: str) -> None:
    """Initialize SQLite schema and idempotently seed the Brew Hut menu."""
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price_inr INTEGER NOT NULL CHECK (price_inr > 0),
            description TEXT NOT NULL,
            image_url TEXT NOT NULL,
            available INTEGER NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            total_inr INTEGER NOT NULL CHECK (total_inr > 0),
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
            item_name TEXT NOT NULL,
            unit_price_inr INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            line_total_inr INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS feedbacks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            favorite_item TEXT NOT NULL DEFAULT '',
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.executemany(
        """
        INSERT OR IGNORE INTO menu_items (slug, name, category, price_inr, description, image_url, available, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        SEED_MENU,
    )
    for item in SEED_MENU:
        conn.execute(
            """
            UPDATE menu_items
            SET name = ?, category = ?, price_inr = ?, description = ?, image_url = ?, sort_order = ?
            WHERE slug = ?
            """,
            (item[1], item[2], item[3], item[4], item[5], item[7], item[0]),
        )
    conn.commit()
    conn.close()


def fetch_grouped_menu() -> dict[str, list[dict[str, Any]]]:
    """Fetch menu items grouped in display order by category."""
    db = get_db()
    rows = db.execute(
        """
        SELECT id, slug, name, category, price_inr, description, image_url, available
        FROM menu_items
        ORDER BY sort_order ASC, id ASC
        """
    ).fetchall()
    grouped: dict[str, list[dict[str, Any]]] = {cat: [] for cat in CATEGORIES}
    for row in rows:
        item = {
            "id": int(row["id"]),
            "slug": row["slug"],
            "name": row["name"],
            "category": row["category"],
            "price_inr": int(row["price_inr"]),
            "description": row["description"],
            "image_url": row["image_url"],
            "available": bool(row["available"]),
        }
        grouped.setdefault(row["category"], []).append(item)
    return grouped


def fetch_recent_feedback(limit: int = 6) -> list[dict[str, Any]]:
    """Fetch recent guest feedback entries newest-first."""
    db = get_db()
    rows = db.execute(
        """
        SELECT id, name, rating, favorite_item, comment, created_at
        FROM feedbacks
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [
        {
            "id": int(row["id"]),
            "name": row["name"],
            "rating": int(row["rating"]),
            "favorite_item": row["favorite_item"],
            "comment": row["comment"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def clean_text(value: Any, label: str, min_len: int = 1, max_len: int = 200) -> str:
    """Normalize whitespace and enforce length bounds on string inputs."""
    if value is None:
        text = ""
    elif isinstance(value, str):
        text = " ".join(value.strip().split())
    else:
        raise ValueError(f"{label} must be text.")
    if len(text) < min_len:
        if min_len == 1:
            raise ValueError(f"{label} is required.")
        raise ValueError(f"{label} must be at least {min_len} characters.")
    if len(text) > max_len:
        raise ValueError(f"{label} must be {max_len} characters or fewer.")
    return text


def validate_phone(value: Any) -> str:
    """Validate phone string allowing formatting characters and 7-15 digits."""
    raw = clean_text(value, "Phone number", min_len=7, max_len=24)
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 7 or len(digits) > 15:
        raise ValueError("Enter a valid phone number (7 to 15 digits).")
    if not re.match(r"^[+\d\s().-]+$", raw):
        raise ValueError("Phone number contains unsupported characters.")
    return raw


def validate_email(value: Any) -> str:
    """Validate email syntax and length."""
    email = clean_text(value, "Email", min_len=5, max_len=160).lower()
    if not EMAIL_RE.match(email):
        raise ValueError("Enter an email address in the format you@example.com.")
    return email


def parse_int(
    value: Any, label: str, minimum: int = 0, maximum: int | None = None
) -> int:
    """Parse integer strictly (rejecting booleans/floats) within bounds."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number.")
    try:
        num = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a whole number.") from exc
    if num < minimum or (maximum is not None and num > maximum):
        if maximum is not None:
            raise ValueError(f"{label} must be between {minimum} and {maximum}.")
        raise ValueError(f"{label} must be at least {minimum}.")
    return num


def now_iso() -> str:
    """Return current IST timestamp formatted cleanly."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def get_csrf_token() -> str:
    """Return or initialize per-session CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(24)
        session["_csrf_token"] = token
    return token


def verify_csrf(submitted_token: str | None) -> None:
    """Abort with 400 if admin form CSRF token does not match session."""
    expected = session.get("_csrf_token")
    if not expected or not submitted_token or not hmac.compare_digest(expected, submitted_token):
        abort(400)


def require_admin(view):
    """Protect admin mutation and export routes."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_authenticated"):
            return redirect(url_for("admin"))
        return view(*args, **kwargs)

    return wrapped


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection on exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
