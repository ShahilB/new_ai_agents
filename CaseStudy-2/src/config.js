export const SERVICE_NAME = "banking-support-agent";
export const PORT = Number.parseInt(process.env.PORT ?? "3000", 10);
export const MAX_BODY_BYTES = 8 * 1024;
export const SESSION_TTL_MINUTES = 15;
export const MAX_MESSAGE_LENGTH = 500;
export const SUPPORTED_CHANNELS = new Set(["web", "mobile", "ivr"]);
export const HIGH_RISK_KEYWORDS = [
  "otp",
  "pin",
  "cvv",
  "password",
  "beneficiary",
  "wire transfer",
  "reset",
  "change mobile",
  "stolen",
  "fraud"
];
export const SENSITIVE_INTENTS = new Set([
  "blocked_debit_card",
  "account_balance",
  "report_lost_card",
  "transfer_issue"
]);
