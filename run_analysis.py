import duckdb
import pandas as pd
import json

con = duckdb.connect()

con.execute("""
CREATE TABLE orders AS SELECT * FROM read_csv_auto('orders.csv');
CREATE TABLE customers AS SELECT * FROM read_csv_auto('customers.csv');
CREATE TABLE stores AS SELECT * FROM read_csv_auto('stores.csv');
CREATE TABLE riders AS SELECT * FROM read_csv_auto('riders.csv');
CREATE TABLE experiment_assignment AS SELECT * FROM read_csv_auto('experiment_assignment.csv');
CREATE TABLE rider_costs AS SELECT * FROM read_csv_auto('cost_rider_by_hour.csv');
""")


with open('cost_sheet.json', 'r') as f:
    costs = json.load(f)
PACKAGING_COST = costs['packaging_cost_per_order']
NIGHT_STORE_FIXED = costs['night_store_cost_per_store_per_night_inr']
GROSS_MARGIN_RATE = costs['gross_margin_on_goods']

con.execute("""
CREATE TABLE cleaned_orders AS
SELECT 
    order_id,
    customer_id,
    store_id,
    rider_id,
    CASE 
        WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
        WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
        WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
        WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
        ELSE UPPER(LEFT(TRIM(city), 1)) || LOWER(SUBSTRING(TRIM(city), 2)) 
    END AS city_clean,
    CASE 
        WHEN source_system = 'legacy_pos' THEN 
            CAST(created_at AS TIMESTAMP) AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata'
        ELSE 
            CAST(created_at AS TIMESTAMP) AT TIME ZONE 'Asia/Kolkata'
    END AS order_time_ist,
    status, gmv, discount, delivery_fee, promised_minutes, delivered_minutes, promo_code, is_test, source_system
FROM orders
WHERE is_test = FALSE;
""")

con.execute("""
CREATE TABLE final_orders AS
SELECT DISTINCT ON (order_id) * 
FROM cleaned_orders
WHERE status = 'DELIVERED'
ORDER BY order_id, order_time_ist DESC;
""")


q1 = con.execute("SELECT COUNT(*) FROM final_orders").fetchone()[0]
q10 = con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders WHERE is_test = FALSE").fetchone()[0]
q11 = con.execute("SELECT COUNT(*) FROM orders WHERE source_system = 'legacy_pos'").fetchone()[0]

print(f"Q1 (Delivered Orders): {q1}")
print(f"Q10 (Duplicates Removed): {q10}")
print(f"Q11 (Raw UTC Rows): {q11}")


con.execute(f"""
CREATE TABLE night_stores AS 
SELECT store_id, 
       CASE 
           WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
           WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
           WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
           WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
           ELSE UPPER(LEFT(TRIM(city), 1)) || LOWER(SUBSTRING(TRIM(city), 2)) 
       END AS city_clean
FROM stores 
WHERE night_enabled = TRUE;

CREATE TABLE date_series AS 
SELECT unnest(generate_series('2026-09-28'::DATE, '2026-12-27'::DATE, INTERVAL '1 day'))::DATE AS order_date;

CREATE TABLE store_night_spine AS 
SELECT ns.store_id, ns.city_clean, ds.order_date
FROM night_stores ns
CROSS JOIN date_series ds;
""")

con.execute(f"""
CREATE TABLE order_aggregates AS
SELECT 
    f.store_id,
    f.order_time_ist::DATE AS order_date,
    COUNT(*) AS order_count,
    SUM(f.gmv) AS total_gmv,
    SUM(f.discount) AS total_discount,
    SUM(f.delivery_fee) AS total_delivery_fee,
    SUM(rc.rider_cost_per_order) AS total_rider_cost
FROM final_orders f
JOIN rider_costs rc ON EXTRACT(HOUR FROM f.order_time_ist) = rc.hour
WHERE f.order_time_ist >= '2026-09-28'
GROUP BY f.store_id, f.order_time_ist::DATE;
""")


con.execute(f"""
CREATE TABLE margin_final AS
SELECT 
    sns.store_id,
    sns.city_clean,
    sns.order_date,
    COALESCE(oa.order_count, 0) AS order_count,
    
    -- Net Revenue: 22% of (GMV - Discount) + Delivery Fee
    ({GROSS_MARGIN_RATE} * (COALESCE(oa.total_gmv, 0) - COALESCE(oa.total_discount, 0))) + COALESCE(oa.total_delivery_fee, 0) AS net_revenue,
    
    -- Total Variable Cost: Rider + Packaging
    COALESCE(oa.total_rider_cost, 0) + ({PACKAGING_COST} * COALESCE(oa.order_count, 0)) AS total_variable_cost,
    
    -- Fixed Cost
    {NIGHT_STORE_FIXED} AS fixed_store_cost,
    
    -- Total Margin
    ({GROSS_MARGIN_RATE} * (COALESCE(oa.total_gmv, 0) - COALESCE(oa.total_discount, 0))) + COALESCE(oa.total_delivery_fee, 0) 
    - COALESCE(oa.total_rider_cost, 0) 
    - ({PACKAGING_COST} * COALESCE(oa.order_count, 0)) 
    - {NIGHT_STORE_FIXED} AS total_margin

FROM store_night_spine sns
LEFT JOIN order_aggregates oa ON sns.store_id = oa.store_id AND sns.order_date = oa.order_date;
""")


q2 = con.execute("""
WITH all_relevant_orders AS (
    SELECT city_clean, gmv FROM final_orders WHERE order_time_ist >= '2026-09-28'
    UNION ALL
    SELECT 
        CASE 
            WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
            WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
            WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
            WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
            ELSE UPPER(LEFT(TRIM(city), 1)) || LOWER(SUBSTRING(TRIM(city), 2)) 
        END AS city_clean, 
        gmv 
    FROM orders 
    WHERE status = 'REFUNDED' 
      AND is_test = FALSE
      AND (
          CASE 
              WHEN source_system = 'legacy_pos' THEN 
                  CAST(created_at AS TIMESTAMP) AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata'
              ELSE 
                  CAST(created_at AS TIMESTAMP) AT TIME ZONE 'Asia/Kolkata'
          END
      ) >= '2026-09-28'
)
SELECT city_clean, SUM(gmv) AS net_gmv 
FROM all_relevant_orders
GROUP BY city_clean 
ORDER BY net_gmv DESC;
""").df()
print("\nQ2 (Net GMV by City):\n", q2)


q3 = con.execute("""
SELECT COUNT(CASE WHEN EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3 THEN 1 END) * 100.0 / COUNT(*) AS night_share_pct
FROM final_orders
WHERE order_time_ist >= '2026-09-28';
""").fetchone()[0]
print(f"\nQ3 (Night Order Share %): {q3:.2f}%")


q4 = con.execute("""
SELECT 
    CASE WHEN EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS time_band,
    AVG(gmv) AS aov
FROM final_orders
WHERE order_time_ist >= '2026-09-28'
GROUP BY time_band;
""").df()
print("\nQ4 (AOV Night vs Day):\n", q4)


q5 = con.execute("""
SELECT 
    CASE WHEN EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS time_band,
    AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) * 100 AS on_time_pct
FROM final_orders
WHERE order_time_ist >= '2026-09-28'
GROUP BY time_band;
""").df()
print("\nQ5 (On-Time %):\n", q5)


q6 = con.execute("""
SELECT 
    CASE WHEN fo.is_night THEN 'Night' ELSE 'Day' END AS time_band,
    SUM(mf.total_margin) / SUM(mf.order_count) AS avg_margin_per_order
FROM margin_final mf
JOIN (
    SELECT DISTINCT store_id, order_time_ist::DATE AS order_date, 
           CASE WHEN EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3 THEN TRUE ELSE FALSE END AS is_night
    FROM final_orders
    WHERE order_time_ist >= '2026-09-28'
) fo ON mf.store_id = fo.store_id AND mf.order_date = fo.order_date
WHERE mf.order_count > 0
GROUP BY time_band;
""").df()
print("\nQ6 (Avg Margin Per Order):\n", q6)


q7 = con.execute("""
SELECT mf.city_clean, SUM(mf.total_margin) / SUM(mf.order_count) AS avg_night_margin
FROM margin_final mf
JOIN (
    SELECT DISTINCT store_id, order_time_ist::DATE AS order_date
    FROM final_orders
    WHERE order_time_ist >= '2026-09-28' AND EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3
) fo ON mf.store_id = fo.store_id AND mf.order_date = fo.order_date
WHERE mf.order_count > 0
GROUP BY mf.city_clean
ORDER BY avg_night_margin ASC
LIMIT 1;
""").fetchone()
print(f"\nQ7 (Most Negative Night Margin City): {q7[0]} with margin {q7[1]:.2f}")


q8 = con.execute("""
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_order_count
    FROM final_orders
    WHERE order_time_ist >= '2026-09-28' AND EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT COUNT(CASE WHEN night_order_count >= 2 THEN 1 END) * 100.0 / COUNT(*) AS repeat_rate_pct
FROM night_customers;
""").fetchone()[0]
print(f"\nQ8 (Night Repeat Rate %): {q8:.2f}%")

# Q9: Refund Rate Night vs Day (vs Total GMV)
q9 = con.execute("""
WITH total_gmv_by_band AS (
    SELECT 
        CASE WHEN EXTRACT(HOUR FROM order_time_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS time_band,
        SUM(gmv) AS total_gmv
    FROM final_orders
    WHERE order_time_ist >= '2026-09-28'
    GROUP BY time_band
),
refunded_gmv_by_band AS (
    SELECT 
        CASE WHEN EXTRACT(HOUR FROM o.order_time_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS time_band,
        SUM(r.gmv) AS total_refunded_gmv
    FROM orders r
    JOIN final_orders o ON REPLACE(r.order_id, '-R', '') = o.order_id
    WHERE r.status = 'REFUNDED' 
    AND o.order_time_ist >= '2026-09-28'
    GROUP BY time_band
)
SELECT 
    t.time_band,
    t.total_gmv,
    r.total_refunded_gmv,
    (ABS(r.total_refunded_gmv) / t.total_gmv) * 100 AS refund_rate_pct
FROM total_gmv_by_band t
JOIN refunded_gmv_by_band r ON t.time_band = r.time_band;
""").df()

print("\nQ9 (Refund Rate % vs Total GMV):\n", q9)
q12 = con.execute("""
WITH exp_users AS (
    SELECT ea.customer_id, ea.experiment_group
    FROM experiment_assignment ea
),
exp_night_orders AS (
    SELECT 
        eu.experiment_group,
        COUNT(f.order_id) AS night_orders,
        COUNT(DISTINCT eu.customer_id) AS assigned_users
    FROM exp_users eu
    LEFT JOIN final_orders f ON eu.customer_id = f.customer_id 
        AND f.order_time_ist >= '2026-09-28' 
        AND EXTRACT(HOUR FROM f.order_time_ist) BETWEEN 0 AND 3
    GROUP BY eu.experiment_group
)
SELECT 
    MAX(CASE WHEN experiment_group='free_delivery' THEN night_orders::FLOAT/assigned_users END) AS free_del_orders_per_user,
    MAX(CASE WHEN experiment_group='control' THEN night_orders::FLOAT/assigned_users END) AS control_orders_per_user,
    ((MAX(CASE WHEN experiment_group='free_delivery' THEN night_orders::FLOAT/assigned_users END) / 
      NULLIF(MAX(CASE WHEN experiment_group='control' THEN night_orders::FLOAT/assigned_users END), 0)) - 1) * 100 AS pct_lift
FROM exp_night_orders;
""").df()
print("\nQ12 (Experiment Lift):\n", q12)

con.close()