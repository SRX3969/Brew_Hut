# Brew Hut — Chai · Coffee · More

Full-stack cafe web application built with **Python / Flask**, **SQLite**, semantic HTML5, hand-crafted watercolor-parchment CSS, and vanilla JavaScript.

## Features
- **Menu & Category Filtering:** `GET /api/menu` grouped across `Chai`, `Coffee`, `Snacks`, and `Bakery` with INR (`₹`) pricing and availability.
- **Persistent Order Bag & Server-Verified Checkout:** Cart persisted in `sessionStorage` inside a native modal `<dialog>` drawer. `POST /api/order` recalculates all item prices and totals strictly server-side from SQLite.
- **Table Reservations & Contact:** `POST /api/reserve` (rejects past dates, enforces cafe hours and `1–30` guest limit) and `POST /api/contact`.
- **Password-Protected Staff Desk (`/admin`):** Reads `ADMIN_PASSWORD` and `SECRET_KEY` from environment variables; lists orders, reservations, and contact messages; supports order status updates and CSV export.
- **SEO & Accessibility:** `LocalBusiness` (`CafeOrCoffeeShop`) JSON-LD, Open Graph metadata, `/sitemap.xml`, `/robots.txt`, keyboard-accessible dialogs, `aria-live` status updates, and `prefers-reduced-motion` support.

## Project Structure
```
Brew_Hut/
├── app.py                  # Flask app, SQLite schema/seed, REST APIs, /admin
├── requirements.txt        # Python dependencies (Flask, gunicorn)
├── .env.example            # Environment variable template
├── templates/
│   ├── index.html          # Main Brew Hut storefront
│   ├── admin.html          # Staff admin desk
│   └── 404.html            # Branded error page
└── public/
    └── static/
        ├── style.css       # Watercolor-parchment design system
        ├── app.js          # Cart, filtering, carousel, accessible validation
        ├── logo.png        # Circular Brew Hut badge
        ├── favicon.png
        └── img/            # Watercolor dish & scene illustrations
```

## Local Setup (Windows / macOS / Linux)
1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set environment variables (needed for `/admin` sign-in and persistent sessions):
   ```powershell
   $env:SECRET_KEY = "change-me-to-a-long-random-string"
   $env:ADMIN_PASSWORD = "choose-a-strong-password"
   ```
4. Run the development server:
   ```bash
   python app.py
   ```
   Visit `http://127.0.0.1:5000` (and `http://127.0.0.1:5000/admin`).

## Production Deployment
- **Vercel (Zero-Config Flask):**
  - Static assets live under `public/static/` so Vercel serves `/static/*` from its Edge CDN while `app.py` runs as a Python serverless function.
  - On serverless runtimes without an explicit `DATABASE_PATH`, SQLite automatically initializes in `/tmp/brew_hut.db` (ephemeral per-instance storage; connect an external database such as Postgres or Turso for persistent orders/feedback across cold starts).
  - Set `SECRET_KEY` and `ADMIN_PASSWORD` in **Project Settings → Environment Variables**.
- **Render / Railway (`gunicorn app:app`):**
  - Build command: `pip install -r requirements.txt`
  - Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2`
  - Environment variables: `SECRET_KEY`, `ADMIN_PASSWORD`, and optional `DATABASE_PATH` (point to a persistent disk if your host uses ephemeral filesystems).
- **PythonAnywhere:**
  - Install packages into your virtualenv via `pip install -r requirements.txt`.
  - Point your WSGI file to `from app import app as application`.
  - Set `SECRET_KEY`, `ADMIN_PASSWORD`, and `DATABASE_PATH` in the WSGI/Web config.

## What to Customize
1. **Cafe Details (`CAFE_INFO` in `app.py`):** Update street address, city, phone, email, WhatsApp link, Instagram handle, opening hours, and map coordinates.
2. **Menu Items (`SEED_MENU` in `app.py`):** Edit dish names, descriptions, categories, INR prices, or image paths (delete `brew_hut.db` before restarting if you want `SEED_MENU` to re-seed from scratch).
3. **Brand Visuals (`public/static/logo.png`, `public/static/style.css`):** Swap `logo.png` or adjust the CSS tokens (`--bg-parchment`, `--bg-tan`, `--ink-roast`, `--ink-espresso`) at the top of `public/static/style.css`.
