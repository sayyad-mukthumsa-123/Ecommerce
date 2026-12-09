# Deployment Guide

This guide describes how to deploy the Olist E-Commerce Analytics API using:

- GitHub for source-code hosting and deployment integration;
- Render Web Service for the FastAPI backend;
- TiDB Cloud Starter in MySQL-compatible mode for the database;
- Power BI Desktop or Power BI Service as the reporting layer.

The repository does not contain a separate web frontend. Render hosts the API only. The Power BI report is a separate reporting artifact.

## 1. Deployment architecture

```text
GitHub repository
        |
        v
Render Web Service
        |
        v
FastAPI + Uvicorn
        |
        v
TiDB Cloud Starter (MySQL-compatible)
        |
        +--> data/analytics/*.csv bundled with the API
        +--> Power BI report, refreshed separately
```

## 2. Current deployment status

The project is suitable for a demonstration or portfolio deployment after the database has been provisioned and populated.

Available deployment components:

- FastAPI application in [backend/main.py](../backend/main.py);
- SQLAlchemy/PyMySQL connection handling in [backend/database.py](../backend/database.py);
- health endpoints at /health and /health/database;
- analytics extracts under [data/analytics/](../data/analytics/);
- table creation script [scripts/create_tables.py](../scripts/create_tables.py);
- prepared-data importer [scripts/import_prepared_data.py](../scripts/import_prepared_data.py);
- Render-compatible startup command using the PORT environment variable.

Important limitations:

- authentication and authorization are not implemented;
- database migrations are not implemented;
- analytics CSV files do not regenerate automatically on Render;
- Render free services sleep after inactivity;
- the Power BI report is not hosted by Render.

## 3. Prerequisites

Install or create accounts for:

1. Git and a GitHub account;
2. Python 3.14 or the version used by the project;
3. TiDB Cloud;
4. Render;
5. Power BI Desktop if the report will be refreshed.

Use the local virtual-environment interpreter directly if the python command is not available:

```powershell
cd "C:\Users\mukth\OneDrive\Desktop\E-commerce\E-commerce"
.\.venv\Scripts\python.exe --version
```

Never commit .env, passwords, or other credentials.

## 4. Prepare the GitHub repository

Confirm that the repository contains:

```text
backend/
data/analytics/
data/prepared/
scripts/create_tables.py
scripts/import_prepared_data.py
requirements.txt
.env.example
```

The analytics CSV files under data/analytics/ must be committed because the analytics routes read them at runtime.

After deployment changes:

```powershell
git add backend requirements.txt scripts docs README.md
git commit -m "Prepare project for Render and TiDB deployment"
git push origin main
```

## 5. Create the TiDB Cloud database

1. Sign in to TiDB Cloud.
2. Select Create Resource.
3. Select the Starter plan.
4. Select MySQL Compatible mode.
5. Choose a region near the Render region.
6. Name the instance, for example olist-ecommerce.
7. Use the free or limited usage option.
8. Create the instance.

Open the instance Connect dialog and generate a password. Save it securely. TiDB usernames include an instance-specific prefix, so use the exact username shown by TiDB Cloud.

Create the application database in the TiDB SQL Editor:

```sql
CREATE DATABASE ecommerce;
```

## 6. Configure the local database URL

In the project-root .env, use a PyMySQL URL:

```text
DATABASE_URL=mysql+pymysql://USERNAME:PASSWORD@HOST:4000/ecommerce?ssl_verify_cert=true&ssl_verify_identity=true
ALLOWED_ORIGINS=http://127.0.0.1:8001,http://localhost:3000
```

Use the real TiDB username, password, and host. Do not copy placeholder values.

If the password contains characters such as @, :, /, ?, or #, URL-encode the password first.

## 7. Create the database tables

Run from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\create_tables.py
```

Expected output:

```text
Creating database tables...
All tables created successfully.
```

The script creates these tables:

```text
category_translation
customers
geolocation
order_items
orders
payments
products
reviews
sellers
```

The script creates structure only; it does not import rows.

## 8. Import the prepared data automatically

The importer uses validated CSV files under [data/prepared/](../data/prepared/). It validates headers, converts NULL and typed values, inserts rows in batches, and does not drop tables.

Run the complete import on an empty database:

```powershell
.\.venv\Scripts\python.exe scripts\import_prepared_data.py
```

The import order is:

```text
category_translation
geolocation
customers
sellers
products
orders
order_items
payments
reviews
```

If an import stops, resume from the failed table:

```powershell
.\.venv\Scripts\python.exe scripts\import_prepared_data.py --start-table orders
```

Do not rerun a completed table against a populated database unless it has been intentionally emptied. The importer does not delete existing rows.

Verify row counts:

```sql
USE ecommerce;

SELECT COUNT(*) FROM category_translation;
SELECT COUNT(*) FROM geolocation;
SELECT COUNT(*) FROM customers;
SELECT COUNT(*) FROM sellers;
SELECT COUNT(*) FROM products;
SELECT COUNT(*) FROM orders;
SELECT COUNT(*) FROM order_items;
SELECT COUNT(*) FROM payments;
SELECT COUNT(*) FROM reviews;
```

Compare the counts with [data/quality/load_qa_results.md](../data/quality/load_qa_results.md).

## 9. Test locally before Render

Test the database connection:

```powershell
.\.venv\Scripts\python.exe -c "from backend.database import check_database_connection; check_database_connection(); print('TiDB connection: OK')"
```

Start the API on local port 8001:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8001 --reload
```

Open:

```text
http://127.0.0.1:8001/docs
http://127.0.0.1:8001/health
http://127.0.0.1:8001/health/database
```

Test representative routes:

```text
http://127.0.0.1:8001/api/v1/products?limit=10&offset=0
http://127.0.0.1:8001/api/v1/customers?limit=10&offset=0
http://127.0.0.1:8001/api/v1/orders?limit=10&offset=0
http://127.0.0.1:8001/api/v1/analytics/summary
```

## 10. Render Web Service configuration

1. Sign in to Render with GitHub.
2. Select New, then Web Service.
3. Select the GitHub repository.
4. Select the main branch.
5. Use these settings:

```text
Name: olist-ecommerce-api
Runtime: Python 3
Root Directory: leave blank
Build Command: pip install -r requirements.txt
Start Command: uvicorn backend.main:app --host 0.0.0.0 --port $PORT
Plan: Free
```

Do not use --reload on Render. It is for local development only.

Set the health check path to:

```text
/health
```

Configure Render environment variables before expecting the health check to pass.

## 11. Render environment variables

In Render, open the service and select Environment, then Add Environment Variable.

Add:

```text
Key: DATABASE_URL
Value: mysql+pymysql://USERNAME:PASSWORD@HOST:4000/ecommerce?ssl_verify_cert=true&ssl_verify_identity=true
```

Add:

```text
Key: ALLOWED_ORIGINS
Value: http://127.0.0.1:8001,http://localhost:3000,https://YOUR-SERVICE-NAME.onrender.com
```

Replace YOUR-SERVICE-NAME with the exact service URL shown by Render. Do not include DATABASE_URL= or ALLOWED_ORIGINS= in the value field.

Save using Save, rebuild, and deploy.

## 12. Deploy and verify on Render

1. Watch the build logs.
2. Confirm dependency installation completes.
3. Confirm Uvicorn starts on PORT.
4. Confirm the health check passes.
5. Open the Render URL.

Verify:

```text
https://YOUR-SERVICE-NAME.onrender.com/
https://YOUR-SERVICE-NAME.onrender.com/health
https://YOUR-SERVICE-NAME.onrender.com/health/database
https://YOUR-SERVICE-NAME.onrender.com/docs
https://YOUR-SERVICE-NAME.onrender.com/api/v1/analytics/summary
```

## 13. Common deployment problems

### Render fails while installing pywinpty

pywinpty is Windows-only. The repository uses this environment marker:

```text
pywinpty==3.0.5; platform_system == "Windows"
```

Push the updated [requirements.txt](../requirements.txt), then use Manual Deploy, followed by Clear build cache and deploy.

### Render cannot import backend.main

Confirm:

- Root Directory is blank;
- the repository root contains backend/;
- the start command is exactly:

```text
uvicorn backend.main:app --host 0.0.0.0 --port $PORT
```

### /health returns 503

Check:

- DATABASE_URL exists in Render;
- the URL begins with mysql+pymysql://;
- the TiDB host, port, password, and database name are correct;
- all nine tables exist;
- TLS query parameters are present for the public endpoint.

### Analytics endpoints report missing files

Confirm that these files are committed:

```text
data/analytics/rfm_step6.csv
data/analytics/cohort_retention_step6.csv
data/analytics/delivery_metrics_step6.csv
data/analytics/clv_transactions_step6.csv
```

### The first request is slow

Render Free services sleep after inactivity. The first request starts the service and can take longer.

## 14. Updating the deployment

For code or dependency changes:

```powershell
git add .
git commit -m "Update deployment"
git push origin main
```

For database updates:

1. Validate new data locally.
2. Export or back up TiDB.
3. Import through a controlled process.
4. Regenerate analytics extracts with [Python/run_post_load_pipeline.py](../Python/run_post_load_pipeline.py).
5. Commit updated analytics extracts if repository-managed.
6. Push the new commit to trigger Render deployment.

## 15. Security and cost notes

- Never commit .env or database credentials.
- The API is read-only but currently has no authentication.
- Add authentication before exposing private or sensitive customer data.
- Monitor TiDB Cloud Starter usage quotas.
- Render Free is suitable for a demonstration, not a guaranteed production service.
- The Power BI report requires separate Power BI hosting or local Power BI Desktop use.

