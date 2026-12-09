CREATE TABLE order_facts AS
WITH items AS (
    SELECT order_id, count(*) AS item_count, sum(price::DECIMAL(16,2)) AS merchandise,
           sum(freight_value::DECIMAL(16,2)) AS freight FROM order_items GROUP BY order_id
), payments AS (
    SELECT order_id, sum(payment_value::DECIMAL(16,2)) AS paid FROM order_payments GROUP BY order_id
), reviews AS (
    SELECT order_id, avg(review_score::INTEGER) AS score FROM order_reviews GROUP BY order_id
)
SELECT o.order_id, o.order_status, c.customer_state AS state,
       o.order_purchase_timestamp::DATE AS purchased,
       o.order_delivered_customer_date::DATE AS delivered,
       o.order_estimated_delivery_date::DATE AS promised,
       CASE WHEN o.order_status = 'delivered' THEN delivered > promised END AS late,
       i.item_count, i.merchandise, i.freight, p.paid, r.score
FROM orders o
LEFT JOIN customers c USING(customer_id)
LEFT JOIN items i USING(order_id)
LEFT JOIN payments p USING(order_id)
LEFT JOIN reviews r USING(order_id);
