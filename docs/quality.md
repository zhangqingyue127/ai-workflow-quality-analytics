# Data quality audit — raw

| Rule | Check | Checked | Flagged | Flagged % | Example keys (up to 3) |
| --- | --- | ---: | ---: | ---: | --- |
| Q01 | customers key present and unique (customer_id) | 99441 | 0 | 0.0000 |  |
| Q02 | orders key present and unique (order_id) | 99441 | 0 | 0.0000 |  |
| Q03 | order_items key present and unique (order_id, order_item_id) | 112650 | 0 | 0.0000 |  |
| Q04 | order_payments key present and unique (order_id, payment_sequential) | 103886 | 0 | 0.0000 |  |
| Q05 | order_reviews key present and unique (order_id, review_id) | 99224 | 0 | 0.0000 |  |
| Q06 | Order references customer | 99441 | 0 | 0.0000 |  |
| Q07 | Item references order | 112650 | 0 | 0.0000 |  |
| Q08 | Payment references order | 103886 | 0 | 0.0000 |  |
| Q09 | Review references order | 99224 | 0 | 0.0000 |  |
| Q10 | Known order status | 99441 | 0 | 0.0000 |  |
| Q11 | Valid purchase timestamp | 99441 | 0 | 0.0000 |  |
| Q12 | Actual delivery timestamp valid when present and required if delivered | 96484 | 8 | 0.0083 | 2d1e2d5bf4dc7227b3bfebb81328c15f, f5dd62b788049ad9fc0526e3ad11a097, 2ebdfc4f15f23b91474edf87475f108e |
| Q13 | Actual delivery on or after purchase | 96476 | 0 | 0.0000 |  |
| Q14 | Integer review score from 1 to 5 | 99224 | 0 | 0.0000 |  |
| Q15 | Nonnegative item price | 112650 | 0 | 0.0000 |  |
| Q16 | Nonnegative freight | 112650 | 0 | 0.0000 |  |
| Q17 | Nonnegative payment | 103886 | 0 | 0.0000 |  |
| Q18 | Item and freight total matches payment total within BRL 0.01 | 98665 | 303 | 0.3071 | 00789ce015e7e5791c7914f32bb4fad4, 016726239765c18f66826453f39c64e3, 01e51b7c3025655646143d09b911e1d7 |
