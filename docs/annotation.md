# Synthetic ticket annotation guide

Each English ticket contains one primary request, an invented order ID, a supplied fulfillment status, one intent label and an expected next action. The 150 distinct messages were authored specifically for this project. The development split has 105 messages (15 per class); the test split has 45 messages (6–7 per class). All seven classes occur in both splits. The two splits share vocabulary, source author and business conventions. They are a functional benchmark with limited independence.

| Label | Primary customer request | Reference action |
| --- | --- | --- |
| tracking | Locate a parcel, obtain a scan or estimated arrival | show_status |
| late | Investigate an explicitly missed delivery promise | trace_delivery |
| cancel | Stop an existing purchase | request_cancel while processing, otherwise review_cancel |
| refund | Return merchandise or recover the payment for a return | review_return |
| damage | Report physical damage | request_evidence |
| wrong | Resolve a mismatch in contents, quantity, model or size received | verify_contents |
| billing | Resolve a receipt, fee, installment or charge issue | review_payment |

Use the requested remedy for borderline cases. An invoice with the wrong amount is billing; a parcel containing the wrong model is wrong. A delayed delivery explicitly mentions a missed expectation. A status inquiry by itself is tracking. A request to stop dispatch is cancel. A request to send back delivered goods is refund. Route an ambiguous or unsupported live request to manual review.

For independent review, hide the stored intent/action, label the message and context, compare labels, and record disputed case IDs with the chosen rationale before issuing a revised dataset version. Human agreement has not been measured. The acceptance tests verify uniqueness, split coverage and compatibility of reference actions with the policy.
