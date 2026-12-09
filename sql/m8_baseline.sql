-- Run from the repository root against the V1 warehouse, read-only.
SELECT count(*) AS rows, count(DISTINCT order_id) AS unique_orders,
       count(late) AS delivery_eligible, count(*) FILTER (WHERE late) AS late_orders,
       count(score) AS reviewed, count(*) FILTER (WHERE score <= 2) AS low_v1,
       count(paid) AS paid_orders, sum(paid) AS paid_brl, sum(item_count) AS items,
       sum(merchandise) AS merchandise_brl, sum(freight) AS freight_brl,
       min(purchased) AS first_purchase, max(purchased) AS last_purchase
FROM order_facts;

SELECT sum(payment_value::DECIMAL(16,2)) AS raw_paid_brl
FROM read_csv_auto('data/raw/olist_order_payments_dataset.csv', all_varchar=true);

SELECT sum(price::DECIMAL(16,2)) AS raw_merchandise_brl,
       sum(freight_value::DECIMAL(16,2)) AS raw_freight_brl
FROM read_csv_auto('data/raw/olist_order_items_dataset.csv', all_varchar=true);

-- Sensitivity analysis only. This retrospective candidate is pending owner review.
WITH candidates AS (
    SELECT order_id, review_score::INTEGER AS selected_score,
           count(*) OVER (PARTITION BY order_id) AS review_count
    FROM order_reviews
    WHERE try_cast(review_score AS INTEGER) BETWEEN 1 AND 5
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY try_cast(review_answer_timestamp AS TIMESTAMP) DESC NULLS LAST,
        try_cast(review_creation_date AS TIMESTAMP) DESC NULLS LAST, review_id ASC
    ) = 1
)
SELECT count(*) AS reviewed, count(*) FILTER (WHERE review_count > 1) AS multi_review,
       count(*) FILTER (WHERE selected_score <= 2) AS low_candidate,
       count(*) FILTER (WHERE score <= 2 AND selected_score > 2) AS leave_low,
       count(*) FILTER (WHERE score > 2 AND selected_score <= 2) AS enter_low
FROM candidates JOIN order_facts USING (order_id);
