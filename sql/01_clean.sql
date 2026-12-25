-- Run from repo root (python run.py). Raw files in raw/.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('raw/orders.csv', header=true, types={'created_at':'VARCHAR'});

-- 1. UTC -> IST (legacy_pos stamps UTC), 2. city spellings
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at),
  CASE WHEN source_system='legacy_pos'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL 330 MINUTE
       ELSE CAST(created_at AS TIMESTAMP) END AS ts,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city
FROM raw;

-- 3. duplicates: same order_id loaded twice (keep the app copy), 4. QA test orders
CREATE OR REPLACE TABLE dedup AS SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;
CREATE OR REPLACE TABLE clean AS SELECT * FROM dedup WHERE NOT is_test;

-- 5. refunds: negative rows with id '<order_id>-R'
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM clean WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE cost AS SELECT * FROM read_json_auto('raw/cost_sheet.json');
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv', header=true);
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv('raw/experiment_assignment.csv', header=true);

-- every night-enabled store, every night since launch (including empty ones)
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, d.d::DATE AS night_date
FROM stores s, generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) d(d)
WHERE s.night_enabled;

CREATE OR REPLACE TABLE orders AS
WITH x AS (
  SELECT c.order_id, c.customer_id, c.store_id, c.city, c.ts, c.gmv, c.discount, c.delivery_fee,
    c.promised_minutes, c.delivered_minutes, coalesce(r.refund,0) AS refund, e.experiment_group,
    hour(c.ts) AS hr, hour(c.ts)<4 AS is_night, c.ts >= TIMESTAMP '2026-09-28' AS since_launch,
    CAST(date_diff('day', DATE '2026-08-03', c.ts::DATE)/7 AS INT) AS wk0,
    (date_diff('day', DATE '2026-08-03', c.ts::DATE) // 7) + 1 AS week
  FROM clean c LEFT JOIN refunds r USING(order_id) LEFT JOIN exp e USING(customer_id)
  WHERE c.status='DELIVERED')
SELECT x.* EXCLUDE (wk0),
  CASE WHEN hr<4 THEN '00-04 night' WHEN hr<6 THEN '04-06' WHEN hr<12 THEN '06-12'
       WHEN hr<18 THEN '12-18' WHEN hr<22 THEN '18-22' ELSE '22-24' END AS hour_band,
  k.gross_margin_on_goods*(gmv-discount)+delivery_fee AS net_revenue,
  r.rider_cost_per_order AS rider_cost, k.packaging_cost_per_order AS packaging,
  CASE WHEN is_night AND since_launch
       THEN k.night_store_cost_per_store_per_night_inr / count(*) OVER (PARTITION BY x.store_id, x.ts::DATE, is_night)
       ELSE 0 END AS store_cost
FROM x JOIN rider r ON r.hour=x.hr, cost k;
