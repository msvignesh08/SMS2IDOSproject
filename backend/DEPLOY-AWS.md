# SMS2IDOS on AWS: Amplify + API Gateway + Lambda + SQS + S3 + PostgreSQL

## Deployment boundary

Amplify Hosting serves the zero-build vanilla-JavaScript frontend only. The API is a separate FastAPI Lambda behind an API Gateway HTTP API. PostgreSQL is the system of record. S3 stores uploaded Excel workbooks, analysis caches, and generated report files. SQS runs long Excel-import analysis outside the API request.

Do not configure Lambda to use SQLite. Lambda's `/tmp` is a temporary cache, not durable storage.

## 1. Prepare the AWS resources

Create these resources in one AWS Region:

1. **S3 bucket** for application objects. Keep Block Public Access enabled, enable default server-side encryption (SSE-S3 or SSE-KMS), and enable versioning if the retention/cost trade-off is acceptable. Do not make the bucket public. Set bucket default encryption to SSE-S3 (or configure your chosen KMS policy consistently). Add this S3 CORS rule, replacing the origin with the exact Amplify HTTPS domain:

```json
[
  {
    "AllowedOrigins": ["https://YOUR_BRANCH.YOUR_APP_ID.amplifyapp.com"],
    "AllowedMethods": ["POST"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3000
  }
]
```

This CORS rule is required for the browser's short-lived, size-limited presigned S3 POST upload; it does not make the bucket public.
2. **SQS standard queue** for import analysis and a dead-letter queue. Configure a redrive policy (for example, 3 receives) and a visibility timeout of at least six times the worker Lambda timeout (for example, 90 minutes for a 15-minute worker).
3. **PostgreSQL database** reachable from Lambda. A third-party free PostgreSQL provider can reduce cost, but it is not an AWS-managed durability guarantee. Use its pooled connection URL where available.
4. **Two Lambda functions** from the same deployment ZIP:
   - API function handler: `lambda_handler.handler`
   - import worker handler: `import_worker.handler`
5. **API Gateway HTTP API** with Lambda proxy integration, a `$default` route, and stage auto-deploy enabled.
6. **SQS event source mapping** from the import queue to the worker Lambda. Set worker timeout up to 15 minutes and memory initially to 2048 MB; tune from real workbook measurements. Configure a batch size of 1 initially.

## 2. Build the Lambda ZIP

Use Linux x86_64 with Python 3.12 (AWS CloudShell or an equivalent Amazon Linux environment). From the repository root:

```bash
cd backend
rm -rf package sms2idos-lambda.zip
python3.12 -m pip install --only-binary=:all: --platform manylinux2014_x86_64 \
  --implementation cp --python-version 3.12 --abi cp312 \
  -r requirements-lambda.txt -t package
cp -R app package/
cp lambda_handler.py import_worker.py package/
cd package
zip -qr ../sms2idos-lambda.zip .
```

Upload the same ZIP to both Lambda functions. Configure both for Python 3.12 and x86_64. Start with API timeout 29 seconds (API Gateway HTTP API integration limit) and 1024 MB memory. Set the worker timeout to the maximum needed for workbook analysis (up to Lambda's 15-minute limit) and size memory based on actual workbook tests.

## 3. API Lambda environment variables

Set these on the API function:

| Variable | Value |
|---|---|
| `SMS2_DATABASE_URL` | PostgreSQL URL, preferably pooled; use `postgresql+psycopg://...` |
| `SMS2_CORS_ORIGINS` | Exact Amplify HTTPS origin(s), comma-separated, no trailing slash |
| `SMS2_ADMIN_PASSWORD` | New random secret, at least 12 characters |
| `SMS2_SEED_PASSWORD` | Different new random secret, at least 12 characters |
| `SMS2_S3_BUCKET` | Private bucket name |
| `SMS2_S3_PREFIX` | `sms2idos/` |
| `SMS2_IMPORT_QUEUE_URL` | SQS import queue URL |
| `SMS2_PLANT_TZ` | `Asia/Kolkata` for an Indian plant |
| `SMS2_DATA_DIR` | `/tmp/sms2-data` |
| `SMS2_BACKUP_DIR` | `/tmp/sms2-data/backups` |

The Lambda entry point deliberately fails at cold start if required production configuration or non-default passwords are missing. Store secrets in Lambda environment encryption or Secrets Manager; never commit them.

Set the same `SMS2_DATABASE_URL`, `SMS2_S3_BUCKET`, `SMS2_S3_PREFIX`, `SMS2_DATA_DIR`, and `SMS2_BACKUP_DIR` on the worker Lambda. The worker does not need the public CORS origin or admin seed secrets.

## 4. IAM permissions

Use execution roles, not access keys in environment variables.

- API Lambda: `s3:PutObject`, `s3:GetObject`, and `s3:DeleteObject` limited to `arn:aws:s3:::YOUR_BUCKET/sms2idos/*`; `s3:ListBucket` on the bucket with an `s3:prefix` condition for `sms2idos/*`; `sqs:SendMessage` limited to the import queue; CloudWatch Logs permissions.
- Worker Lambda: `s3:GetObject` and `s3:PutObject` limited to the same object prefix, plus `s3:ListBucket` with the same prefix condition; CloudWatch Logs permissions. The bucket-list permission lets S3 distinguish a missing staged object (404) from an access-denied response (403) when the app checks whether an import cache exists.
- SQS event source mapping: grant the worker role the receive/delete/get-attributes permissions required by Lambda's SQS integration.
- Do not grant public bucket access or broad `s3:*` permissions.

If PostgreSQL is inside a VPC, attach the Lambda functions to the correct subnets/security groups and permit database traffic only from the Lambda security group. A third-party hosted database normally uses outbound internet access instead.

## 5. Amplify Hosting

1. Connect the GitHub repository and choose branch `aws-amplify-lambda` for the initial test.
2. Keep the app root at the repository root and use the committed `amplify.yml`.
3. Add Amplify environment variable `SMS2_API_BASE_URL` with the API Gateway HTTPS invoke URL (no trailing slash).
4. Deploy. The build creates the static asset paths expected by the existing HTML and writes `runtime-config.js`.
5. Copy the exact deployed Amplify origin into the API Lambda's `SMS2_CORS_ORIGINS`. If that variable changes, redeploy/restart the API function as required.

## 6. Database initialization and credentials

On the first API cold start, the current application startup creates tables and idempotently seeds roles/master data/users. The Lambda handler requires strong seed passwords to prevent the repository's public demo passwords from being used. Log in with OWNER / ADMIN and the configured administrator password, then rotate/manage accounts from the application.

This is **not a substitute for schema migrations**. Before production use, establish a controlled migration process and test upgrades against a copy of the database. Do not treat `create_all` as a versioned migration system.

## 7. Data durability and feature boundaries

- Import workbooks and analysis caches are stored in S3; large workbook analysis is dispatched to SQS, not a fire-and-forget Lambda thread.
- Generated Excel reports are stored in S3 and downloaded from there.
- PostgreSQL is the durable database. Lambda's local `/tmp` copy is only a cache.
- The existing backup engine makes SQLite snapshots only. It does not back up PostgreSQL. Configure database-provider automated backups / point-in-time recovery and test a restore. Do not rely on Lambda's local backup list as a PostgreSQL backup.
- Keep S3 lifecycle/retention policies aligned with plant record-retention requirements. Do not automatically expire production evidence without approval.

## 8. Required pre-production tests

Do not expose the system to real plant data until all are passed:

- [ ] API Gateway `/health` returns HTTP 200 and correct plant timezone/day/shift.
- [ ] Login, session persistence, logout, password change/reset, and RBAC verified.
- [ ] Create/edit/approve/lock/unlock a test heat; verify audit/timeline records in PostgreSQL.
- [ ] Upload a representative Excel workbook; confirm SQS worker completes analysis, findings load, decisions persist, and approved commit writes expected heats.
- [ ] Generate daily, heat, and date-range XLSX reports; download them after a fresh Lambda invocation.
- [ ] Restart/redeploy both Lambdas and confirm imports/reports remain available from S3 and records remain in PostgreSQL.
- [ ] Verify CORS from the deployed Amplify origin, TLS, rate limits/WAF strategy, log redaction, and IAM least privilege.
- [ ] Restore PostgreSQL from a provider backup into a separate database and verify records.
- [ ] Run load tests with realistic concurrent operators and the largest expected workbook.

## 9. Cost warning

This architecture can be assembled with free-tier or third-party free allowances, but **₹0 forever cannot be guaranteed**. API Gateway, Lambda, Amplify, S3, logs, network transfer, and the database have independent quotas and billing. Free tiers may expire or change; AWS Budgets and billing alerts notify you but do not enforce a hard spending cap. Set AWS billing alerts before enabling public traffic.
