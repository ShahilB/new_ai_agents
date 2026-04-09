import crypto from "node:crypto";
import { MAX_MESSAGE_LENGTH, SUPPORTED_CHANNELS } from "../config.js";
import { classifyIntent } from "./intentClassifier.js";
import { evaluateRisk } from "./riskEngine.js";
import { getKnowledgeResponse } from "./knowledgeBase.js";
import { hasRestrictedFinancialData, normalizeMessage } from "../utils/guardrails.js";

function createValidationError(message, details = {}) {
  const error = new Error(message);
  error.statusCode = 400;
  error.details = details;
  return error;
}

function createNotFoundError(message) {
  const error = new Error(message);
  error.statusCode = 404;
  return error;
}

function createForbiddenError(message) {
  const error = new Error(message);
  error.statusCode = 403;
  return error;
}

export class SupportAgent {
  constructor({ sessionStore, auditLogger }) {
    this.sessionStore = sessionStore;
    this.auditLogger = auditLogger;
  }

  createSession(payload) {
    const customerReference = payload.customerReference?.trim();
    const channel = payload.channel?.trim().toLowerCase();
    const locale = payload.locale?.trim();

    if (!customerReference || !/^[A-Za-z0-9-]{6,24}$/.test(customerReference)) {
      throw createValidationError("customerReference must be 6-24 characters using letters, digits, or hyphens.");
    }

    if (!channel || !SUPPORTED_CHANNELS.has(channel)) {
      throw createValidationError("channel must be one of: web, mobile, ivr.");
    }

    const session = this.sessionStore.createSession({
      customerReference,
      channel,
      locale
    });

    this.auditLogger.record({
      type: "session.created",
      sessionId: session.sessionId,
      customerReference
    });

    return {
      sessionId: session.sessionId,
      expiresAt: session.expiresAt,
      channel: session.channel,
      secureContext: {
        verificationRequiredForSensitiveFlows: true,
        auditLoggingEnabled: true,
        supportedVerificationFactors: ["customerIdLast4", "oneTimePasscode"]
      }
    };
  }

  handleMessage(payload) {
    const sessionId = payload.sessionId?.trim();
    const message = normalizeMessage(payload.message ?? "");

    if (!sessionId) {
      throw createValidationError("sessionId is required.");
    }

    if (!message) {
      throw createValidationError("message is required.");
    }

    if (message.length > MAX_MESSAGE_LENGTH) {
      throw createValidationError(`message must be ${MAX_MESSAGE_LENGTH} characters or fewer.`);
    }

    const session = this.sessionStore.getSession(sessionId);
    if (!session) {
      throw createNotFoundError("Session not found or expired.");
    }

    if (hasRestrictedFinancialData(message)) {
      this.auditLogger.record({
        type: "guardrail.restricted_data",
        sessionId,
        message
      });

      return {
        sessionId,
        status: "guardrail_triggered",
        reply:
          "Please do not share full card numbers, account numbers, PINs, CVVs, or OTPs in chat. Remove that data and I can continue.",
        nextSteps: ["Resend the request without sensitive numbers or secrets."]
      };
    }

    const intent = classifyIntent(message);
    const risk = evaluateRisk({
      intent: intent.intent,
      message,
      session
    });
    const knowledge = getKnowledgeResponse(intent.intent, {
      isVerified: session.isVerified
    });

    this.auditLogger.record({
      type: "message.processed",
      sessionId,
      message,
      intent: intent.intent,
      riskLevel: risk.level
    });

    if (risk.requiresVerification) {
      return {
        sessionId,
        status: "verification_required",
        intent,
        risk,
        reply: knowledge.reply,
        verification: {
          requiredFactors: ["customerIdLast4", "oneTimePasscode"]
        }
      };
    }

    if (risk.shouldEscalate || knowledge.status === "escalation_required") {
      return {
        sessionId,
        status: "escalated",
        intent,
        risk,
        reply: knowledge.reply,
        escalation: {
          queue: "tier-1-secure-banking",
          reason: risk.reasons[0] ?? "Manual review required"
        }
      };
    }

    return {
      sessionId,
      status: knowledge.status,
      intent,
      risk,
      reply: knowledge.reply,
      nextSteps: knowledge.nextSteps
    };
  }

  verifyIdentity(payload) {
    const sessionId = payload.sessionId?.trim();
    const customerIdLast4 = String(payload.customerIdLast4 ?? "").trim();
    const oneTimePasscode = String(payload.oneTimePasscode ?? "").trim();

    if (!sessionId) {
      throw createValidationError("sessionId is required.");
    }

    if (!/^\d{4}$/.test(customerIdLast4)) {
      throw createValidationError("customerIdLast4 must be exactly 4 digits.");
    }

    if (!/^\d{6}$/.test(oneTimePasscode)) {
      throw createValidationError("oneTimePasscode must be exactly 6 digits.");
    }

    const session = this.sessionStore.getSession(sessionId);
    if (!session) {
      throw createNotFoundError("Session not found or expired.");
    }

    if (
      customerIdLast4 !== session.expectedCustomerIdLast4 ||
      oneTimePasscode !== session.expectedOneTimePasscode
    ) {
      const updatedSession = this.sessionStore.incrementVerificationAttempts(sessionId);

      this.auditLogger.record({
        type: "verification.failed",
        sessionId,
        verificationAttempts: updatedSession?.verificationAttempts ?? 0
      });

      throw createForbiddenError("Verification failed.");
    }

    const verifiedSession = this.sessionStore.markVerified(sessionId);

    this.auditLogger.record({
      type: "verification.completed",
      sessionId
    });

    return {
      sessionId,
      status: "verified",
      verifiedAt: new Date().toISOString(),
      verificationAttempts: verifiedSession.verificationAttempts
    };
  }

  submitCardUnblock(payload) {
    const sessionId = payload.sessionId?.trim();
    const confirmLastFourDigits = String(payload.confirmLastFourDigits ?? "").trim();

    if (!sessionId) {
      throw createValidationError("sessionId is required.");
    }

    if (!/^\d{4}$/.test(confirmLastFourDigits)) {
      throw createValidationError("confirmLastFourDigits must be exactly 4 digits.");
    }

    const session = this.sessionStore.getSession(sessionId);
    if (!session) {
      throw createNotFoundError("Session not found or expired.");
    }

    if (!session.isVerified) {
      throw createForbiddenError("Identity verification is required before card unblocking.");
    }

    if (confirmLastFourDigits !== session.expectedCustomerIdLast4) {
      throw createForbiddenError("Card confirmation digits do not match the secure session.");
    }

    const requestId = `UNBLOCK-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;

    this.auditLogger.record({
      type: "card.unblock_submitted",
      sessionId,
      requestId
    });

    return {
      sessionId,
      status: "submitted",
      requestId,
      reply:
        "Your debit card unblock request has been submitted to the secure operations workflow.",
      nextSteps: [
        "A policy check will review the request.",
        "If additional risk review is needed, a human agent will pick up the case."
      ]
    };
  }
}
