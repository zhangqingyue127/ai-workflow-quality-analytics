"""Classify synthetic English support tickets and propose a reviewable next step."""
import re

INTENTS = ("tracking", "late", "cancel", "refund", "damage", "wrong", "billing")
STATES = ("processing", "shipped", "delivered", "canceled")
PATTERNS = {
    "cancel": r"cancel|void|stop|prevent dispatch|don't send|withdraw|call off",
    "refund": r"return|refund|reimburs|money back|send .*back",
    "damage": r"brok|crack|scratch|dent|tear|shatter|bent|chip|crush|damage|snapped",
    "wrong": r"wrong (?:item|size)|missing|instead|different|left out|short one|incorrect",
    "billing": r"charg|invoic|bill|payment|installment|receipt|debit|statement",
    "late": r"overdue|late\b|deadline|past the promised|delay|longer than promised|missed|beyond the estimate",
    "tracking": r"track|courier|where is my parcel|shipment|arrival|arrive|delivery|package",
}
ACTIONS = dict(tracking="show_status", late="trace_delivery", refund="review_return",
               damage="request_evidence", wrong="verify_contents", billing="review_payment")
GUIDANCE = {
    "show_status": "Share the recorded order status. Check the carrier for a current scan.",
    "trace_delivery": "Compare the promised date with carrier events and open a delivery trace.",
    "request_cancel": "Ask fulfillment to confirm that dispatch can still be stopped.",
    "review_cancel": "Ask an agent to check fulfillment before responding to the cancellation request.",
    "review_return": "Check return eligibility and the payment record with an agent.",
    "request_evidence": "Request a photo of the damage and the packaging for review.",
    "verify_contents": "Compare the packing list with the items the customer received.",
    "review_payment": "Compare the receipt with the recorded payment entries.",
    "manual_review": "Ask an agent to clarify the request.",
}


def validate(text, order_id, status):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
        raise ValueError("Ticket text must contain 1 to 2000 characters.")
    if not isinstance(order_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", order_id):
        raise ValueError("Invalid order identifier.")
    if status not in STATES:
        raise ValueError("Unsupported order status.")


def baseline(text):
    for intent, pattern in PATTERNS.items():
        if re.search(pattern, text, re.I):
            return intent
    return "unknown"


def decide(text, order_id, status, classifier=baseline):
    validate(text, order_id, status)
    intent = classifier(text)
    if intent not in INTENTS:
        intent = "unknown"
    action = ACTIONS.get(intent, "manual_review")
    if intent == "cancel":
        action = "request_cancel" if status == "processing" else "review_cancel"
    return dict(intent=intent, order_id=order_id, status=status, action=action,
                guidance=GUIDANCE[action], needs_review=action != "show_status")
