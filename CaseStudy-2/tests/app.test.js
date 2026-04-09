import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { createApp } from "../src/app.js";

async function startServer() {
  const server = createApp();
  server.listen(0);
  await once(server, "listening");

  const address = server.address();
  const baseUrl = `http://127.0.0.1:${address.port}`;

  return {
    baseUrl,
    close: () =>
      new Promise((resolve, reject) => {
        server.close((error) => {
          if (error) {
            reject(error);
            return;
          }

          resolve();
        });
      })
  };
}

test("health endpoint returns service status", async () => {
  const app = await startServer();

  try {
    const response = await fetch(`${app.baseUrl}/api/health`);
    const body = await response.json();

    assert.equal(response.status, 200);
    assert.equal(body.status, "ok");
    assert.equal(body.service, "banking-support-agent");
  } finally {
    await app.close();
  }
});

test("pending transaction query is resolved without verification", async () => {
  const app = await startServer();

  try {
    const sessionResponse = await fetch(`${app.baseUrl}/api/sessions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        customerReference: "CUST-994321",
        channel: "web"
      })
    });
    const session = await sessionResponse.json();

    const response = await fetch(`${app.baseUrl}/api/support/message`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        message: "Why is my card transaction still pending?"
      })
    });
    const body = await response.json();

    assert.equal(response.status, 200);
    assert.equal(body.status, "resolved");
    assert.equal(body.intent.intent, "pending_transaction");
    assert.equal(body.risk.level, "low");
  } finally {
    await app.close();
  }
});

test("blocked debit card flow requires verification and allows secure unblock", async () => {
  const app = await startServer();

  try {
    const sessionResponse = await fetch(`${app.baseUrl}/api/sessions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        customerReference: "CUST-994321",
        channel: "mobile"
      })
    });
    const session = await sessionResponse.json();

    const supportResponse = await fetch(`${app.baseUrl}/api/support/message`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        message: "My debit card is blocked."
      })
    });
    const supportBody = await supportResponse.json();

    assert.equal(supportBody.status, "verification_required");
    assert.equal(supportBody.intent.intent, "blocked_debit_card");

    const verifyResponse = await fetch(`${app.baseUrl}/api/support/verify`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        customerIdLast4: "4321",
        oneTimePasscode: "246810"
      })
    });
    const verifyBody = await verifyResponse.json();

    assert.equal(verifyResponse.status, 200);
    assert.equal(verifyBody.status, "verified");

    const unblockResponse = await fetch(`${app.baseUrl}/api/support/actions/unblock-card`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        confirmLastFourDigits: "4321"
      })
    });
    const unblockBody = await unblockResponse.json();

    assert.equal(unblockResponse.status, 202);
    assert.equal(unblockBody.status, "submitted");
    assert.match(unblockBody.requestId, /^UNBLOCK-/);
  } finally {
    await app.close();
  }
});

test("guardrails reject sensitive data in the chat message", async () => {
  const app = await startServer();

  try {
    const sessionResponse = await fetch(`${app.baseUrl}/api/sessions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        customerReference: "CUST-994321",
        channel: "web"
      })
    });
    const session = await sessionResponse.json();

    const response = await fetch(`${app.baseUrl}/api/support/message`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        message: "My card number is 4111111111111111 and the OTP is 123456."
      })
    });
    const body = await response.json();

    assert.equal(response.status, 200);
    assert.equal(body.status, "guardrail_triggered");

    const secondResponse = await fetch(`${app.baseUrl}/api/support/message`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sessionId: session.sessionId,
        message: "OTP 654321 should never be shared here."
      })
    });
    const secondBody = await secondResponse.json();

    assert.equal(secondResponse.status, 200);
    assert.equal(secondBody.status, "guardrail_triggered");
  } finally {
    await app.close();
  }
});

test("session creation validates the incoming payload", async () => {
  const app = await startServer();

  try {
    const response = await fetch(`${app.baseUrl}/api/sessions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        customerReference: "bad ref!",
        channel: "branch"
      })
    });
    const body = await response.json();

    assert.equal(response.status, 400);
    assert.match(body.error, /customerReference/);
  } finally {
    await app.close();
  }
});
