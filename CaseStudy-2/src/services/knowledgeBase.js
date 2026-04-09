export function getKnowledgeResponse(intent, { isVerified }) {
  switch (intent) {
    case "pending_transaction":
      return {
        status: "resolved",
        reply:
          "Pending transactions are usually temporary merchant authorization holds and often settle within a few business days.",
        nextSteps: [
          "Check again after 3 business days.",
          "If the transaction is still pending after that window, contact support with the merchant name and date."
        ]
      };
    case "blocked_debit_card":
      return isVerified
        ? {
            status: "action_ready",
            reply:
              "Your identity has been verified. I can now continue with a secure debit card unblocking request or route you to an agent if policy review is needed.",
            nextSteps: [
              "Submit a secure unblock request.",
              "Escalate to a human agent if the card was blocked for suspected fraud."
            ]
          }
        : {
            status: "verification_required",
            reply:
              "For security reasons, I need to verify your identity before helping you unblock the card or escalating this request.",
            nextSteps: [
              "Complete the verification step with your customer ID last four digits and one-time passcode."
            ]
          };
    case "account_balance":
      return isVerified
        ? {
            status: "escalation_required",
            reply:
              "Your identity is verified, but live balance requests should continue in a core-banking backed workflow.",
            nextSteps: [
              "Transfer this chat to a secure balance service or a human agent."
            ]
          }
        : {
            status: "verification_required",
            reply:
              "I need to verify your identity before discussing account-specific information.",
            nextSteps: ["Complete the verification step to continue."]
          };
    case "transfer_issue":
      return isVerified
        ? {
            status: "escalation_required",
            reply:
              "Transfer issues can involve beneficiary validation and transaction risk checks, so I’m routing this to a secure review flow.",
            nextSteps: [
              "Keep your reference number ready for the specialist workflow."
            ]
          }
        : {
            status: "verification_required",
            reply:
              "I need to verify your identity before handling transfer-related support.",
            nextSteps: ["Complete the verification step to continue."]
          };
    default:
      return {
        status: "escalation_required",
        reply:
          "I could not confidently resolve that request in self-service, so I recommend escalating it to a human agent.",
        nextSteps: ["Escalate this session for manual review."]
      };
  }
}
