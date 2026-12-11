# SmartBiz AI 2.0 — Expo Edition

A deploy-ready small-business assistant and management dashboard built with Flask. It includes a customer FAQ/product chatbot, product and inventory management, sales recording, stock deduction, low-stock alerts, business profile settings, sales reports and CSV export.

## Deploy (no laptop or Termux required)

1. Download and extract this ZIP on your phone.
2. In GitHub mobile browser/app, create a new repository named `smartbiz-ai`. Upload the **contents** of this folder (not the ZIP file). Keep it private if you prefer.
3. Open https://render.com and sign in. Choose **New + → Blueprint** and connect the GitHub repository. Render reads `render.yaml`.
4. When asked for `ADMIN_PASSWORD`, enter a strong password. Set `ADMIN_USERNAME` if you want to change `admin`. Deploy.
5. Open the generated `https://....onrender.com` URL and sign in.

### Important database note

The default SQLite database is suitable for a quick demonstration, but many free hosting services use temporary filesystems. For data that must survive redeploys/restarts, create a PostgreSQL database and set `DATABASE_URL` in the web service environment to its **Internal Database URL**. The app supports PostgreSQL automatically.

## Features

- Admin login and protected management pages
- Dashboard: today's revenue, sales count, stock units, inventory value and low-stock alerts
- Product catalogue: add, edit, delete (sales-linked products are protected), SKU/category/price/quantity/reorder threshold
- Sales checkout: customer name, quantity validation, automatic stock deduction and transaction history
- SmartBiz assistant: product/price/availability answers, catalogue listing, low-stock summary and FAQ matching
- FAQ knowledge base: add and remove customer Q&A
- Reports: sales totals, units, product performance and CSV export
- Business name/type settings and `/health` status endpoint

## Demo login

Defaults for a fresh deployment: username `admin`; password `SmartBiz@123`. **Set `ADMIN_PASSWORD` in Render before deployment** to replace the demo password. Do not use the default for a public deployment.

## Local run (optional)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.
