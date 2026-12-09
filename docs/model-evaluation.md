# After-sales ticket evaluation

All three methods processed the same 45 synthetic English messages. Basic and enhanced use Google's instruction-tuned FLAN-T5-small, local CPU inference, four PyTorch threads and greedy decoding up to eight output tokens. Basic lists the seven labels. Enhanced adds one labeled development example per intent. All methods use the same output validator and state-dependent action policy. Input order ID and status are copied into the response. The full per-case results, timings, expected actions and error counts are in [evaluation](evaluation/).

| Method | Correct intent | Accuracy | Macro-F1 | Reference action match | Automatically routed | Wrong among automatic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 17/45 | 37.8% | 0.456 | 17/45 | 8 | 5 |
| Basic | 16/45 | 35.6% | 0.288 | 16/45 | 8 | 4 |
| Enhanced | 10/45 | 22.2% | 0.170 | 10/45 | 0 | 0 |

The enhanced prompt assigned all seven overdue cases to cancellation. The rules confused four overdue cases with tracking. Context copying matched the supplied ID and status on all 135 predictions by construction. The measured action match is an end-to-end result that includes intent errors. Suggestions come from a finite action catalog. Verifying that an action can actually be executed in a merchant's system requires operational review.

Observed median single-ticket processing times were 0.07 ms for rules, 64.61 ms for basic and 89.95 ms for enhanced. Timing starts after loading the classifier and excludes HTTP, queueing and human review. These are one-run measurements on a shared local machine.

## Disposition and simulated cost

Keep suggested actions advisory. No method demonstrated sufficient evidence for unattended customer replies. For example, at 1,000 tickets/day and four minutes of human review per ticket, the rule experiment projects 54.8 review hours/day versus 66.7 hours for full review. That scenario skips review for 8/45 tickets, five of which were routed incorrectly. Rework, queue handling and model costs are excluded. Enhanced routes every test ticket to review.

## Recorded defects

| ID | Observation | Follow-up and acceptance |
| --- | --- | --- |
| CL-01 | Rules route overdue requests containing delivery vocabulary to tracking. | Add varied development examples; evaluate on newly authored cases after changes. |
| CL-02 | Enhanced misclassified all seven late deliveries as cancellation. | Compare constrained label scoring with generation on development data. |
| CL-03 | Unsupported generated text maps to unknown. | Inspect unknown cases during review; preserve the manual fallback. |
| DQ-01 | Eight Q12 exceptions affect delivery-date coverage. | Exclude missing dates from delivery outcomes and reconcile with source. |
| DQ-02 | 303 comparable orders exceed the amount tolerance. | Preserve both values until reconciliation can explain the differences. |

These are synthetic single-intent cases with no independent human ratings of usefulness. The sample cannot measure Portuguese performance, live service quality or production savings.
