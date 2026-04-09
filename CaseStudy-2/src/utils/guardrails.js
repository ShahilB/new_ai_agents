const LONG_NUMBER_PATTERN = /\b(?:\d[ -]?){12,19}\b/g;
const CVV_PATTERN = /\bcvv\s*[:=-]?\s*\d{3,4}\b/gi;
const OTP_PATTERN = /\botp\s*[:=-]?\s*\d{4,8}\b/gi;
const PIN_PATTERN = /\bpin\s*[:=-]?\s*\d{4,6}\b/gi;

function matches(pattern, text) {
  const regex = new RegExp(pattern.source, pattern.flags);
  return regex.test(text);
}

export function redactSensitiveText(text) {
  return text
    .replace(LONG_NUMBER_PATTERN, "<redacted-number>")
    .replace(CVV_PATTERN, "cvv <redacted>")
    .replace(OTP_PATTERN, "otp <redacted>")
    .replace(PIN_PATTERN, "pin <redacted>");
}

export function hasRestrictedFinancialData(text) {
  return (
    matches(LONG_NUMBER_PATTERN, text) ||
    matches(CVV_PATTERN, text) ||
    matches(OTP_PATTERN, text) ||
    matches(PIN_PATTERN, text)
  );
}

export function normalizeMessage(message) {
  return message.trim().replace(/\s+/g, " ");
}
