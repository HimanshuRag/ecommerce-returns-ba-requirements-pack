-- =====================================================================
-- Northstar Retail - Returns & Refund Automation: KPI queries (SQLite)
-- Source table: returns (loaded from data/returns_baseline_synthetic.csv)
-- ALL DATA IS SYNTHETIC. Each named block starts with "-- name: <file_stem>"
-- and is executed by data/generate_and_analyze.py; results are written to
-- artifacts/<file_stem>.csv.
-- =====================================================================

-- name: kpi_baseline_vs_tobe
-- Headline KPIs: one row, As-Is vs simulated To-Be.
WITH base AS (
    SELECT
        COUNT(*)                                                   AS returns,
        AVG(asis_refund_cycle_hours)                               AS asis_avg_cycle_h,
        AVG(tobe_refund_cycle_hours)                               AS tobe_avg_cycle_h,
        100.0 * SUM(CASE WHEN tobe_route = 'Auto-approve' THEN 1 ELSE 0 END) / COUNT(*) AS auto_rate,
        100.0 * SUM(CASE WHEN asis_manual_touches > 0 THEN 1 ELSE 0 END) / COUNT(*)     AS asis_manual_touch_rate,
        100.0 * SUM(CASE WHEN tobe_manual_touches > 0 THEN 1 ELSE 0 END) / COUNT(*)     AS tobe_manual_touch_rate,
        SUM(asis_handle_minutes) / 60.0                            AS asis_agent_hours,
        SUM(tobe_handle_minutes) / 60.0                            AS tobe_agent_hours,
        100.0 * SUM(CASE WHEN asis_customer_contacts > 0 THEN 1 ELSE 0 END) / COUNT(*)  AS asis_repeat_contact_rate,
        100.0 * SUM(CASE WHEN tobe_customer_contacts > 0 THEN 1 ELSE 0 END) / COUNT(*)  AS tobe_repeat_contact_rate,
        100.0 * SUM(CASE WHEN asis_refund_cycle_hours > asis_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*) AS asis_sla_breach_rate,
        100.0 * SUM(CASE WHEN tobe_refund_cycle_hours > tobe_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*) AS tobe_sla_breach_rate,
        100.0 * SUM(asis_refund_rework) / COUNT(*)                 AS asis_rework_rate,
        100.0 * SUM(tobe_refund_rework) / COUNT(*)                 AS tobe_rework_rate,
        SUM(asis_manual_touches)                                   AS asis_touches,
        SUM(tobe_manual_touches)                                   AS tobe_touches
    FROM returns
),
ranked_asis AS (
    SELECT asis_refund_cycle_hours AS h,
           ROW_NUMBER() OVER (ORDER BY asis_refund_cycle_hours) AS rn,
           COUNT(*) OVER () AS n
    FROM returns
),
ranked_tobe AS (
    SELECT tobe_refund_cycle_hours AS h,
           ROW_NUMBER() OVER (ORDER BY tobe_refund_cycle_hours) AS rn,
           COUNT(*) OVER () AS n
    FROM returns
),
med AS (
    SELECT
        (SELECT AVG(h) FROM ranked_asis WHERE rn IN ((n + 1) / 2, (n + 2) / 2)) AS asis_median_cycle_h,
        (SELECT AVG(h) FROM ranked_tobe WHERE rn IN ((n + 1) / 2, (n + 2) / 2)) AS tobe_median_cycle_h,
        (SELECT MIN(h) FROM ranked_asis WHERE rn >= 0.90 * n)                   AS asis_p90_cycle_h,
        (SELECT MIN(h) FROM ranked_tobe WHERE rn >= 0.90 * n)                   AS tobe_p90_cycle_h
)
SELECT
    b.returns,
    ROUND(b.asis_avg_cycle_h, 2)          AS asis_avg_refund_cycle_hours,
    ROUND(b.tobe_avg_cycle_h, 2)          AS tobe_avg_refund_cycle_hours,
    ROUND(m.asis_median_cycle_h, 2)       AS asis_median_refund_cycle_hours,
    ROUND(m.tobe_median_cycle_h, 2)       AS tobe_median_refund_cycle_hours,
    ROUND(m.asis_p90_cycle_h, 2)          AS asis_p90_refund_cycle_hours,
    ROUND(m.tobe_p90_cycle_h, 2)          AS tobe_p90_refund_cycle_hours,
    ROUND(b.auto_rate, 2)                 AS auto_approval_rate_pct,
    ROUND(b.asis_manual_touch_rate, 2)    AS asis_manual_touch_rate_pct,
    ROUND(b.tobe_manual_touch_rate, 2)    AS tobe_manual_touch_rate_pct,
    ROUND(b.asis_agent_hours, 2)          AS asis_agent_hours_quarter,
    ROUND(b.tobe_agent_hours, 2)          AS tobe_agent_hours_quarter,
    ROUND(b.asis_repeat_contact_rate, 2)  AS asis_repeat_contact_rate_pct,
    ROUND(b.tobe_repeat_contact_rate, 2)  AS tobe_repeat_contact_rate_pct,
    ROUND(b.asis_sla_breach_rate, 2)      AS asis_sla_breach_rate_pct,
    ROUND(b.tobe_sla_breach_rate, 2)      AS tobe_sla_breach_rate_pct,
    ROUND(b.asis_rework_rate, 2)          AS asis_refund_rework_rate_pct,
    ROUND(b.tobe_rework_rate, 2)          AS tobe_refund_rework_rate_pct,
    b.asis_touches,
    b.tobe_touches
FROM base b CROSS JOIN med m;

-- name: kpi_by_tobe_route
-- Routing mix and performance of each To-Be triage route.
SELECT
    tobe_route,
    COUNT(*)                                                            AS returns,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM returns), 2)         AS share_pct,
    ROUND(AVG(tobe_refund_cycle_hours), 2)                              AS avg_cycle_hours,
    ROUND(AVG(asis_refund_cycle_hours), 2)                              AS asis_avg_cycle_hours_same_returns,
    ROUND(AVG(tobe_manual_touches), 2)                                  AS avg_manual_touches,
    ROUND(100.0 * SUM(CASE WHEN tobe_refund_cycle_hours > tobe_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*), 2) AS sla_breach_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN tobe_customer_contacts > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_contact_rate_pct,
    ROUND(AVG(item_value_gbp), 2)                                       AS avg_item_value_gbp
FROM returns
GROUP BY tobe_route
ORDER BY returns DESC;

-- name: kpi_by_channel
-- As-Is vs To-Be refund cycle time and SLA breach by return channel.
SELECT
    channel,
    COUNT(*)                                   AS returns,
    ROUND(AVG(asis_refund_cycle_hours), 2)     AS asis_avg_cycle_hours,
    ROUND(AVG(tobe_refund_cycle_hours), 2)     AS tobe_avg_cycle_hours,
    ROUND(100.0 * SUM(CASE WHEN tobe_route = 'Auto-approve' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auto_approval_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN asis_refund_cycle_hours > asis_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*), 2) AS asis_sla_breach_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN tobe_refund_cycle_hours > tobe_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*), 2) AS tobe_sla_breach_rate_pct
FROM returns
GROUP BY channel
ORDER BY returns DESC;

-- name: kpi_weekly_trend
-- Weekly As-Is volume, cycle time and SLA breach (baseline stability check).
SELECT
    STRFTIME('%Y-%W', request_ts)              AS iso_year_week,
    COUNT(*)                                   AS returns,
    ROUND(AVG(asis_refund_cycle_hours), 2)     AS asis_avg_cycle_hours,
    ROUND(100.0 * SUM(CASE WHEN asis_refund_cycle_hours > asis_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*), 2) AS asis_sla_breach_rate_pct,
    ROUND(AVG(tobe_refund_cycle_hours), 2)     AS tobe_avg_cycle_hours
FROM returns
GROUP BY iso_year_week
ORDER BY iso_year_week;

-- name: kpi_asis_bottleneck_drivers
-- As-Is drivers of long cycle time: unmatched orders and missing evidence.
SELECT
    CASE
        WHEN order_matched = 0 THEN 'Order not matched'
        WHEN return_reason IN ('Damaged on arrival', 'Faulty') AND photo_evidence = 0 THEN 'Damage/fault claim without photo'
        ELSE 'Standard request'
    END                                        AS asis_request_type,
    COUNT(*)                                   AS returns,
    ROUND(AVG(asis_refund_cycle_hours), 2)     AS asis_avg_cycle_hours,
    ROUND(AVG(asis_manual_touches), 2)         AS asis_avg_touches,
    ROUND(100.0 * SUM(CASE WHEN asis_customer_contacts > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS asis_repeat_contact_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN asis_refund_cycle_hours > asis_sla_target_hours THEN 1 ELSE 0 END) / COUNT(*), 2) AS asis_sla_breach_rate_pct
FROM returns
GROUP BY asis_request_type
ORDER BY asis_avg_cycle_hours DESC;
