-- name: q1
SELECT count(*) AS delivered_orders FROM orders;
-- name: q2
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- name: q3
SELECT round(100*avg(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- name: q4
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q5
SELECT is_night, round(100*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q6
WITH o AS (SELECT is_night, count(*) n, sum(net_revenue-rider_cost-packaging) c FROM orders WHERE since_launch GROUP BY 1),
s AS (SELECT count(*)*(SELECT night_store_cost_per_store_per_night_inr FROM cost) total FROM store_nights)
SELECT is_night, round((c - CASE WHEN is_night THEN total ELSE 0 END)/n,2) AS cm_per_order FROM o, s ORDER BY 1 DESC;
-- name: q7
WITH o AS (SELECT city, count(*) n, sum(net_revenue-rider_cost-packaging) c FROM orders WHERE since_launch AND is_night GROUP BY 1),
s AS (SELECT city, count(*)*2300.0 sc, count(*) store_nights FROM store_nights GROUP BY 1)
SELECT city, round((c-sc)/n,2) AS cm_per_night_order, round(n*1.0/store_nights,1) AS orders_per_store_night FROM o JOIN s USING(city) ORDER BY 2;
-- name: q8
SELECT round(100*avg((n>=2)::INT),2) AS repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1);
-- name: q9
SELECT is_night, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q10
SELECT (SELECT count(*) FROM std)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- name: q11
SELECT count(*) AS utc_raw_rows FROM raw WHERE created_at LIKE '%Z';
-- name: q12
WITH u AS (SELECT e.customer_id, e.experiment_group g, count(o.order_id) n FROM exp e
  LEFT JOIN orders o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch GROUP BY 1,2),
a AS (SELECT g, count(*) users, sum(n) night_orders, avg(n) per_user FROM u GROUP BY 1)
SELECT g, users, night_orders, round(per_user,4) AS per_user,
  round(100*(per_user/max(per_user) FILTER (WHERE g='control') OVER ()-1),2) AS lift_pct FROM a ORDER BY g;
