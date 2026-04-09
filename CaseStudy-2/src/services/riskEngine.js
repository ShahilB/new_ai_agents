import { HIGH_RISK_KEYWORDS, SENSITIVE_INTENTS } from "../config.js";

export function evaluateRisk({ intent, message, session }) {
  const normalizedMessage = message.toLowerCase();
  let score = 0;
  const reasons = [];

  if (SENSITIVE_INTENTS.has(intent)) {
    score += 45;
    reasons.push("Sensitive intent");
  }

  if (!session.isVerified && SENSITIVE_INTENTS.has(intent)) {
    score += 30;
    reasons.push("Identity not yet verified");
  }

  const triggeredKeywords = HIGH_RISK_KEYWORDS.filter((keyword) =>
    normalizedMessage.includes(keyword)
  );

  if (triggeredKeywords.length > 0) {
    score += Math.min(triggeredKeywords.length * 10, 30);
    reasons.push(`High-risk keywords: ${triggeredKeywords.join(", ")}`);
  }

  if (intent === "unknown" && /\b(card|account|transaction|transfer)\b/.test(normalizedMessage)) {
    score += 25;
    reasons.push("Unknown banking workflow");
  }

  if (intent === "report_lost_card") {
    score += 20;
    reasons.push("Fraud-adjacent card issue");
  }

  const level = score >= 70 ? "high" : score >= 35 ? "medium" : "low";
  const requiresVerification = SENSITIVE_INTENTS.has(intent) && !session.isVerified;
  const shouldEscalate = level === "high" || intent === "report_lost_card";

  return {
    level,
    score,
    reasons,
    requiresVerification,
    shouldEscalate
  };
}
