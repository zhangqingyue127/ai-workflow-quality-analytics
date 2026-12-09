-- M9-COHORT-1. First rank valid reviews and seller merchandise independently.
WITH reviews AS (
    SELECT order_id, try_cast(review_score AS INTEGER) AS rating
    FROM order_reviews r WHERE try_cast(review_score AS INTEGER) BETWEEN 1 AND 5
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY
        try_cast(to_json(r)->>'review_answer_timestamp' AS TIMESTAMP) DESC NULLS LAST,
        try_cast(to_json(r)->>'review_creation_date' AS TIMESTAMP) DESC NULLS LAST,
        review_id ASC) = 1
), sellers AS (
    SELECT order_id, seller_id, sum(try_cast(price AS DECIMAL(16,2))) AS goods
    FROM order_items GROUP BY order_id, seller_id
    QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY goods DESC NULLS LAST, seller_id ASC NULLS LAST) = 1
), dates AS (
    SELECT order_id, try_cast(order_purchase_timestamp AS TIMESTAMP) AS bought,
           try_cast(to_json(o)->>'order_delivered_carrier_date' AS TIMESTAMP) AS shipped,
           try_cast(order_delivered_customer_date AS TIMESTAMP) AS arrived FROM orders o
)
SELECT substr(sha256(f.order_id),1,16) AS order_ref, f.purchased, f.state,
       substr(sha256(s.seller_id),1,16) AS primary_seller, f.order_status, f.paid,
       f.score AS legacy_rating, r.rating,
       CASE WHEN f.order_status='delivered' AND arrived >= bought
                 AND f.promised >= f.purchased THEN f.delivered-f.promised END AS delay_days,
       CASE WHEN f.order_status='delivered' AND arrived>=bought THEN epoch(arrived-bought)/86400 END AS delivery_days,
       CASE WHEN shipped>=bought THEN epoch(shipped-bought)/86400 END AS processing_days,
       CASE WHEN arrived>=shipped THEN epoch(arrived-shipped)/86400 END AS shipping_days
FROM order_facts f LEFT JOIN reviews r USING(order_id)
LEFT JOIN sellers s USING(order_id) LEFT JOIN dates USING(order_id)
ORDER BY f.purchased, order_ref
