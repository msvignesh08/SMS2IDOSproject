import { DurableObject } from "cloudflare:workers";

const PORT = 8080;
const INACTIVITY_TIMEOUT_MS = 15 * 60 * 1000;
const STARTUP_ATTEMPTS = 60;
const STARTUP_RETRY_MS = 1000;

const REQUIRED_SECRETS = [
  "SMS2_DATABASE_URL",
  "SMS2_ADMIN_PASSWORD",
  "SMS2_SEED_PASSWORD",
];

export class Sms2Backend extends DurableObject {
  starting;

  async fetch(request) {
    const missing = REQUIRED_SECRETS.filter((key) => !this.env[key]);
    if (missing.length) {
      return Response.json(
        {
          status: "not_configured",
          message: "SMS2IDOS Cloudflare secrets are not configured.",
          missing,
        },
        { status: 503 },
      );
    }

    await this.startAndWaitForPort();

    const url = new URL(request.url);
    url.protocol = "http:";
    url.host = "container";
    const forwarded = new Request(url, request);
    forwarded.headers.delete("host");

    return this.ctx.container.getTcpPort(PORT).fetch(forwarded);
  }

  startAndWaitForPort() {
    this.starting ??= this.startAndWait().finally(() => {
      this.starting = undefined;
    });
    return this.starting;
  }

  async startAndWait() {
    const container = this.ctx.container;

    if (!container.running) {
      container.start({
        image: container.images.base,
        instance: "basic",
        enableInternet: true,
        env: {
          SMS2_DATABASE_URL: this.env.SMS2_DATABASE_URL,
          SMS2_ADMIN_PASSWORD: this.env.SMS2_ADMIN_PASSWORD,
          SMS2_SEED_PASSWORD: this.env.SMS2_SEED_PASSWORD,
          SMS2_REQUIRE_DATABASE_URL: "1",
          SMS2_PLANT_TZ: "Asia/Kolkata",
          SMS2_CORS_ORIGINS: "",
          SMS2_DATA_DIR: "/tmp/sms2-data",
          SMS2_BACKUP_DIR: "/tmp/sms2-data/backups",
          SMS2_DB_SSLMODE: "require",
          SMS2_DB_POOL_SIZE: "1",
          SMS2_DB_MAX_OVERFLOW: "0",
          SMS2_DB_POOL_RECYCLE: "300",
          SMS2_ENVIRONMENT: "production",
        },
      });
    }

    await container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS);

    const port = container.getTcpPort(PORT);
    let lastError;
    for (let attempt = 0; attempt < STARTUP_ATTEMPTS; attempt++) {
      try {
        const response = await port.fetch("http://container/health", {
          signal: AbortSignal.timeout(3000),
        });
        await response.body?.cancel();
        if (response.ok) return;
        lastError = new Error(`Backend health check returned ${response.status}`);
      } catch (error) {
        lastError = error;
      }
      await new Promise((resolve) => setTimeout(resolve, STARTUP_RETRY_MS));
    }

    throw new Error("SMS2IDOS backend did not become healthy.", {
      cause: lastError,
    });
  }
}

export default {
  fetch(request, env) {
    return env.SMS2_BACKEND.getByName("sms2idos-production").fetch(request);
  },
};
