# Deploy the SMS2IDOS FastAPI backend to AWS Lambda

The frontend remains on AWS Amplify Hosting. This deploys the existing FastAPI
application as a Lambda container and exposes it through an HTTPS Function URL.
It does **not** replace the FastAPI routes with Amplify Gen 3's Data API.

## Prerequisites

- AWS CLI configured for the same AWS account as the Amplify app.
- AWS SAM CLI.
- Docker running locally.
- The PostgreSQL connection URL for the Amplify database branch you intend to use.

Deploy to the same AWS Region as the Amplify backend shown in the console:
`ap-southeast-2`.

## 1. Get the PostgreSQL connection URL

In the AWS Amplify console, open the correct environment and branch, then open
**Database** and retrieve its PostgreSQL connection details. Use the connection
URL for the database that should hold SMS2IDOS application data.

The seed passwords are applied only when the corresponding users are first created. If this database branch already contains SMS2IDOS users, changing these deployment parameters will not reset their existing passwords; use the application's administrator password-management flow instead.

The URL has this general shape:

```text
postgresql://USERNAME:PASSWORD@HOST:5432/DATABASE?sslmode=require
```

Use the actual username, password, host, and database name from the console.
If the password contains URL-reserved characters, percent-encode them before
putting the password into the URL. Do not commit this URL or paste it into a
GitHub issue or pull request.

## 2. Build and deploy the Lambda API

Run these commands from the repository root:

```bash
sam build --template-file backend/template.yaml
sam deploy --guided --template-file .aws-sam/build/template.yaml --region ap-southeast-2
```

When SAM prompts for parameters:

- **Sms2DatabaseUrl:** the PostgreSQL connection URL from step 1.
- **Sms2AdminPassword:** a new, strong initial password for OWNER and ADMIN.
- **Sms2SeedPassword:** a different strong initial password for the seeded employee accounts.
- **AllowedOrigin:** `https://sms2idosproject.amplify.app` (or the exact Amplify frontend origin you use).

Use a stack name such as `sms2idos-api`. Keep the region as `ap-southeast-2`.
When asked whether to save the parameters to a SAM configuration file, choose
**No** so the database URL and passwords are not written to `samconfig.toml`.

The Lambda Function URL is public HTTPS (`AuthType: NONE`) so the browser can
reach it. Application routes still use SMS2IDOS employee login and bearer
sessions. CORS is restricted to the configured frontend origin; CORS is not
an authentication mechanism.

## 3. Set the frontend API URL

After deployment, open the CloudFormation stack **Outputs** and copy
`ApiUrl`. Edit `frontend/api-config.js`:

```js
window.SMS2_API_BASE_URL = "https://YOUR-FUNCTION-URL.lambda-url.ap-southeast-2.on.aws";
```

Commit and push that change to the branch Amplify Hosting deploys. Amplify will
publish the frontend with the correct API endpoint.

## 4. Verify

Open these URLs using the `ApiUrl` output:

- `/health` — should return JSON with `"status":"ok"`.
- `/docs` — should show the FastAPI Swagger UI.
- `/api/auth/login` — POST endpoint used by the existing employee login.

The old `*.backend.amplify.app` endpoint is the Amplify Gen 3 backend API and
is not the FastAPI URL. Do not point the existing SMS2IDOS login client at it.

## Runtime notes

- The container runs the existing FastAPI app through Mangum; route handlers,
  employee sessions, calculations, Excel imports, and RBAC remain in the app.
- PostgreSQL connections use TLS, a one-connection SQLAlchemy pool per Lambda
  execution environment, and connection health checks.
- The Lambda has a 120-second timeout, 1 GB memory, and reserved concurrency
  of 5. Increase these only after observing actual workload and database
  connection limits.
- The existing PostgreSQL backup implementation reports that local SQLite
  snapshots are unavailable for PostgreSQL. This deployment does not silently
  claim that Lambda's temporary filesystem is a durable backup. Configure and
  test a PostgreSQL-to-S3 backup process before using this for production data.
- The Amplify preview and production branches have separate databases. Make
  sure the database URL and frontend origin refer to the same intended
  environment before deploying.
