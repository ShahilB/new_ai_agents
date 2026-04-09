import { redactSensitiveText } from "../utils/guardrails.js";

export class AuditLogger {
  #events = [];

  record(event) {
    const safeEvent = {
      ...event,
      timestamp: new Date().toISOString(),
      message: event.message ? redactSensitiveText(event.message) : undefined
    };

    this.#events.push(safeEvent);
    return safeEvent;
  }

  list() {
    return [...this.#events];
  }
}
