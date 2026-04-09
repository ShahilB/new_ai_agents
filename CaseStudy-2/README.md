# Case Study 2: AI Customer Support Agent for Banking

This repository contains a runnable sample backend for a banking support agent that automates Tier-0 and Tier-1 customer support queries while enforcing secure handling for sensitive requests.

## What the sample covers

- Secure chat session creation with short-lived sessions
- Rule-based intent classification for common banking support journeys
- Risk scoring to decide whether the request can be answered, must be verified, or should be escalated
- Guardrails that stop customers from sending full card numbers, OTPs, PINs, or CVVs in chat
- Identity verification before sensitive workflows
- A secure debit card unblocking request flow
- Automated tests for the main support journeys

## Architecture

The service is intentionally lightweight and dependency-free so it can run in restricted environments:

- `src/app.js`: HTTP routing and JSON request handling
- `src/services/supportAgent.js`: orchestration for support workflows
- `src/services/intentClassifier.js`: intent classification rules
- `src/services/riskEngine.js`: risk evaluation and escalation rules
- `src/services/knowledgeBase.js`: approved support responses
- `src/services/sessionStore.js`: in-memory secure session management
- `src/services/auditLogger.js`: redacted audit trail
- `src/utils/guardrails.js`: sensitive data detection and redaction

## API endpoints

- `GET /api/health`
- `POST /api/sessions`
- `POST /api/support/message`
- `POST /api/support/verify`
- `POST /api/support/actions/unblock-card`

## Run locally

```powershell
npm start
```

The service listens on `http://localhost:3000`.

## Run tests

```powershell
npm test
```

## Example flow

Create a session:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/sessions -ContentType "application/json" -Body '{"customerReference":"CUST-994321","channel":"web"}'
```

Ask about a pending transaction:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/support/message -ContentType "application/json" -Body '{"sessionId":"<session-id>","message":"Why is my card transaction still pending?"}'
```

Ask about a blocked debit card:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/support/message -ContentType "application/json" -Body '{"sessionId":"<session-id>","message":"My debit card is blocked."}'
```

Verify identity for sensitive flows:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/support/verify -ContentType "application/json" -Body '{"sessionId":"<session-id>","customerIdLast4":"4321","oneTimePasscode":"246810"}'
```

Submit a secure unblock request:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/support/actions/unblock-card -ContentType "application/json" -Body '{"sessionId":"<session-id>","confirmLastFourDigits":"4321"}'
```

## How this maps to the case study

- `Customer initiates a secure chat session`: handled by `POST /api/sessions`
- `Agent classifies intent and evaluates risk`: handled in `intentClassifier` and `riskEngine`
- `Knowledge-based response or validation step is executed`: handled in `knowledgeBase` and `verify`
- `Sensitive requests are escalated if required`: handled through escalation decisions in `supportAgent`

## Role of GitHub Copilot in this case study

GitHub Copilot fits naturally into this workflow by accelerating:

- API scaffolding for support endpoints
- Validation and guardrail logic
- Test generation for secure customer-support flows
- Refactoring repetitive branching logic into reusable services

## Notes

- Sessions and audit events are stored in memory for demonstration only.
- The identity verification flow uses demo factors: customer ID last four digits derived from the customer reference, and OTP `246810`.
- Production deployment should replace in-memory state with encrypted storage, real IAM-backed authentication, and core banking integrations.
