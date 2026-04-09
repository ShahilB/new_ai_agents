import crypto from "node:crypto";
import { SESSION_TTL_MINUTES } from "../config.js";

function deriveLastFour(reference) {
  const digits = reference.replace(/\D/g, "");
  return digits.slice(-4).padStart(4, "0");
}

export class SessionStore {
  #sessions = new Map();

  createSession({ customerReference, channel, locale }) {
    const sessionId = crypto.randomUUID();
    const now = Date.now();
    const expiresAt = new Date(now + SESSION_TTL_MINUTES * 60 * 1000).toISOString();

    const session = {
      sessionId,
      customerReference,
      channel,
      locale: locale ?? "en-IN",
      createdAt: new Date(now).toISOString(),
      expiresAt,
      isVerified: false,
      verificationAttempts: 0,
      expectedCustomerIdLast4: deriveLastFour(customerReference),
      expectedOneTimePasscode: "246810"
    };

    this.#sessions.set(sessionId, session);
    return this.#cloneSession(session);
  }

  getSession(sessionId) {
    const session = this.#sessions.get(sessionId);
    if (!session) {
      return null;
    }

    if (Date.parse(session.expiresAt) <= Date.now()) {
      this.#sessions.delete(sessionId);
      return null;
    }

    return this.#cloneSession(session);
  }

  markVerified(sessionId) {
    const session = this.#sessions.get(sessionId);
    if (!session) {
      return null;
    }

    session.isVerified = true;
    return this.#cloneSession(session);
  }

  incrementVerificationAttempts(sessionId) {
    const session = this.#sessions.get(sessionId);
    if (!session) {
      return null;
    }

    session.verificationAttempts += 1;
    return this.#cloneSession(session);
  }

  #cloneSession(session) {
    return structuredClone(session);
  }
}
