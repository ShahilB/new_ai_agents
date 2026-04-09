import http from "node:http";
import { MAX_BODY_BYTES, SERVICE_NAME } from "./config.js";
import { AuditLogger } from "./services/auditLogger.js";
import { SessionStore } from "./services/sessionStore.js";
import { SupportAgent } from "./services/supportAgent.js";

function sendJson(response, statusCode, payload) {
  response.writeHead(statusCode, {
    "content-type": "application/json; charset=utf-8"
  });
  response.end(JSON.stringify(payload, null, 2));
}

function readJsonBody(request) {
  return new Promise((resolve, reject) => {
    let raw = "";

    request.on("data", (chunk) => {
      raw += chunk;

      if (Buffer.byteLength(raw) > MAX_BODY_BYTES) {
        const error = new Error("Request body too large.");
        error.statusCode = 413;
        reject(error);
        request.destroy();
      }
    });

    request.on("end", () => {
      if (!raw) {
        resolve({});
        return;
      }

      try {
        resolve(JSON.parse(raw));
      } catch {
        const error = new Error("Request body must be valid JSON.");
        error.statusCode = 400;
        reject(error);
      }
    });

    request.on("error", reject);
  });
}

export function createApp() {
  const sessionStore = new SessionStore();
  const auditLogger = new AuditLogger();
  const supportAgent = new SupportAgent({
    sessionStore,
    auditLogger
  });

  return http.createServer(async (request, response) => {
    try {
      const url = new URL(request.url, "http://localhost");

      if (request.method === "GET" && url.pathname === "/api/health") {
        sendJson(response, 200, {
          status: "ok",
          service: SERVICE_NAME,
          timestamp: new Date().toISOString()
        });
        return;
      }

      if (request.method === "POST" && url.pathname === "/api/sessions") {
        const body = await readJsonBody(request);
        sendJson(response, 201, supportAgent.createSession(body));
        return;
      }

      if (request.method === "POST" && url.pathname === "/api/support/message") {
        const body = await readJsonBody(request);
        sendJson(response, 200, supportAgent.handleMessage(body));
        return;
      }

      if (request.method === "POST" && url.pathname === "/api/support/verify") {
        const body = await readJsonBody(request);
        sendJson(response, 200, supportAgent.verifyIdentity(body));
        return;
      }

      if (request.method === "POST" && url.pathname === "/api/support/actions/unblock-card") {
        const body = await readJsonBody(request);
        sendJson(response, 202, supportAgent.submitCardUnblock(body));
        return;
      }

      sendJson(response, 404, {
        error: "Not found"
      });
    } catch (error) {
      sendJson(response, error.statusCode ?? 500, {
        error: error.message,
        details: error.details
      });
    }
  });
}
