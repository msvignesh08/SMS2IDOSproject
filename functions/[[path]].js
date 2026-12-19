/**
 * Cloudflare Pages catch-all API proxy.
 *
 * Static frontend files are served by Pages. Dynamic/API requests that do not
 * resolve to a static asset are forwarded to the existing FastAPI service.
 * Set SMS2_BACKEND_ORIGIN in Pages project variables, e.g.
 * https://sms2-idos.onrender.com
 */
export async function onRequest({ request, env }) {
  const origin = (env.SMS2_BACKEND_ORIGIN || "").trim().replace(/\/$/, "");
  if (!origin) {
    return new Response("Backend is not configured. Set SMS2_BACKEND_ORIGIN in Cloudflare Pages.", {
      status: 503,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  }

  const incoming = new URL(request.url);
  const target = new URL(incoming.pathname + incoming.search, origin);
  const headers = new Headers(request.headers);
  headers.set("X-Forwarded-Host", incoming.host);
  headers.set("X-Forwarded-Proto", incoming.protocol.replace(":", ""));

  const init = {
    method: request.method,
    headers,
    redirect: "manual",
  };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = request.body;
  }

  return fetch(new Request(target.toString(), init));
}
