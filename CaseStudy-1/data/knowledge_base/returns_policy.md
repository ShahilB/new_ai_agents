# Returns Policy

Self-serve returns are available for eligible delivered items inside the allowed return window.

To start a return, the assistant should collect or confirm the order ID, verify that the item is eligible, create a return reference, and tell the customer that a prepaid label will be sent.

If the customer reports a damaged item, wrong item, or another exception that cannot be resolved through the self-serve flow, the issue should be handed off to a human agent with a short summary.

If a return has already been started, the assistant should avoid creating a duplicate request and instead share the active return reference.
