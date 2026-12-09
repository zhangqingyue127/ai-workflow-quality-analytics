# Olist delivery and customer reviews

The full local snapshot contains 99,441 orders placed from 2016-09-04 through 2018-10-17. The order-grain fact table retains 99,441 distinct order IDs. Item, payment and review rows are aggregated independently before joining. This prevents a two-item, two-payment order from multiplying an amount fourfold. Both item and payment totals are available for 98,665 orders.

| Delivery outcome | Orders with usable dates | With a review | Mean order score | Orders scoring ≤2 | Share among reviewed |
| --- | ---: | ---: | ---: | ---: | ---: |
| On time | 89,936 | 89,443 | 4.291 | 8,257 | 9.23% |
| Late | 6,534 | 6,381 | 2.272 | 3,979 | 62.36% |

Eligibility requires delivered status and both actual and estimated delivery dates. Arrival on the promised calendar date counts as on time. The other 2,971 orders stay in the fact table and outside this comparison. Review score is the mean of the available reviews per order. Missing reviews are excluded from the rating denominator.

Late deliveries had a 53.13 percentage-point higher low-score rate among reviewed orders. This association supports investigating missed delivery promises. Customer mix, selection into reviewing, and order characteristics could contribute to the difference. These historical data cannot establish the effect of proactive contact on ratings.

## Quality follow-up

The derived DuckDB tables trim surrounding whitespace and map blank text to SQL NULL. Source CSVs are retained. Amounts use decimal types in the order fact table. Calendar-date comparisons avoid treating delivery later on the promised day as late.

Eight orders flagged by Q12 need a delivery timestamp check before contributing to timeliness metrics. For 303 of 98,665 comparable orders, recorded payments differ from merchandise plus freight by more than one centavo. Preserve both recorded amounts and investigate the differences before using them for financial reconciliation. The dataset does not establish why they differ. The other 776 orders lack at least one side of the comparison. Duplicate-key checks count excess rows after the first occurrence. Review uniqueness is checked on the order and review ID pair. Optional review comments and timestamps for shipments in progress can legitimately be empty.

The reproducible SQL is in [orders.sql](../sql/orders.sql) and the delivery summary in [analytics.py](../workflow/analytics.py). The dashboard shows monthly totals and supports filtering by state.
