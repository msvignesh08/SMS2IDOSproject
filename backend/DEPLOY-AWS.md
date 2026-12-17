# AWS deployment notes: Amplify Hosting + Lambda

## Compatibility boundary

This is a FastAPI application with a vanilla-JavaScript frontend. Amplify Hosting publishes the frontend; it does not run the existing long-lived Uvicorn process. The root `amplify.yml` therefore publishes `frontend/` only. `lambda_handler.py` is the adapter entry point for an API Gateway HTTP API (payload v2).

## Amplify Hosting

- Connect this repository and select branch `aws-amplify-lambda` for the first test.
- Keep the app root at the repository root.
- Use the committed `amplify.yml` build specification.
- Set Amplify environment variable `SMS2_API_BASE_URL` to the HTTPS API Gateway invoke URL (no trailing slash).
- The frontend is zero-build; `runtime-config.js` is generated during the build.

## Lambda package

Build from `backend/` in a Linux-compatible Python 3.12 environment. Install `requirements-lambda.txt` into the deployment package and include the `app/` package plus `lambda_handler.py` at the ZIP root. Configure Lambda handler as `lambda_handler.handler` and use an API Gateway HTTP API with Lambda proxy integration and a `$default` route. Set `SMS2_DATABASE_URL` to a managed PostgreSQL connection string, `SMS2_PLANT_TZ` to the plant IANA timezone, and `SMS2_CORS_ORIGINS` to the exact Amplify domain (for example `https://main.xxxxx.amplifyapp.com`, without a trailing slash).

Do not use the default SQLite database in Lambda: `/tmp` is temporary and is not durable. Keep secrets in Lambda environment variables or a secret manager, never in Git.

## Production blockers

This is an adapter foundation, not a complete serverless conversion. The import-review workflow writes uploaded workbooks and analysis caches to `backend/data/imports/`; report generation writes files to a local report directory; backup/recovery assumes local SQLite files. Lambda local storage is ephemeral and is not shared reliably between invocations. These workflows require an S3-backed storage adapter (including lifecycle/retention and access controls) before production use. Do not expose the app publicly until those paths are migrated and tested.

The app also creates the schema and seeds demo users at startup. Review seed behavior and use controlled migrations before connecting a production database. Change demo credentials and verify CORS, TLS, authentication, authorization, and rate limiting before public exposure.

## Cost note

A free allowance is not a guaranteed zero-cost ceiling. Amplify, API Gateway, Lambda, database, S3, logs, and data transfer have separate quotas and billing rules. AWS Budgets and billing alerts are alerts, not hard spending caps. A third-party free PostgreSQL service has its own limits and terms.
