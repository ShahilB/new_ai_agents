const INTENT_RULES = [
  {
    intent: "pending_transaction",
    confidence: 0.93,
    keywords: ["pending", "hold", "authorization", "merchant", "transaction"]
  },
  {
    intent: "blocked_debit_card",
    confidence: 0.97,
    keywords: ["debit card", "card", "blocked", "locked", "frozen", "unblock"]
  },
  {
    intent: "report_lost_card",
    confidence: 0.98,
    keywords: ["lost card", "stolen card", "card missing", "stolen"]
  },
  {
    intent: "account_balance",
    confidence: 0.88,
    keywords: ["balance", "available funds", "account balance"]
  },
  {
    intent: "transfer_issue",
    confidence: 0.86,
    keywords: ["transfer", "beneficiary", "neft", "imps", "rtgs"]
  }
];

function scoreRule(normalizedMessage, keywords) {
  return keywords.reduce((matches, keyword) => {
    return normalizedMessage.includes(keyword) ? matches + 1 : matches;
  }, 0);
}

export function classifyIntent(message) {
  const normalizedMessage = message.toLowerCase();
  let bestMatch = null;

  for (const rule of INTENT_RULES) {
    const matchedKeywords = rule.keywords.filter((keyword) =>
      normalizedMessage.includes(keyword)
    );

    if (matchedKeywords.length === 0) {
      continue;
    }

    const score = scoreRule(normalizedMessage, rule.keywords);

    if (!bestMatch || score > bestMatch.score) {
      bestMatch = {
        intent: rule.intent,
        confidence: rule.confidence,
        matchedKeywords,
        score
      };
    }
  }

  if (!bestMatch) {
    return {
      intent: "unknown",
      confidence: 0.35,
      matchedKeywords: []
    };
  }

  return {
    intent: bestMatch.intent,
    confidence: bestMatch.confidence,
    matchedKeywords: bestMatch.matchedKeywords
  };
}
