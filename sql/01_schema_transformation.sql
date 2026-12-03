-- Corbel Group: cleaning, star schema and ledger reconciliation
-- Written for SQLite.
-- The Python pipeline in /python does the same steps and exports the tables to CSV for Power BI.

-- 1. Entities: strip stray spaces from the codes so joins don't silently drop rows
CREATE TABLE IF NOT EXISTS dim_entities AS
SELECT
    TRIM(entity_code) AS entity_code,
    TRIM(entity_name) AS entity_name,
    service_focus,
    region,
    currency
FROM entities;

-- 2. Projects: one name per service line ('M&E' and 'Consulting' were duplicates)
CREATE TABLE IF NOT EXISTS dim_projects AS
SELECT
    project_id,
    client_id,
    TRIM(entity_code) AS entity_code,
    project_name,
    CASE
        WHEN service_line = 'M&E'        THEN 'Mechanical & Electrical'
        WHEN service_line = 'Consulting' THEN 'Advisory'
        ELSE service_line
    END AS clean_service_line,
    start_date,
    end_date,
    contract_value,
    status
FROM projects;

-- 3. Timesheets: contractor rows have no cost rate.
--    Keep two versions of cost:
--      known_cost_usd   = cost as recorded (missing rates count as zero)
--      imputed_cost_usd = missing rates filled with the average permanent rate for the same grade
CREATE TABLE IF NOT EXISTS fact_timesheets_clean AS
WITH perm_grade_averages AS (
    SELECT
        s.grade,
        AVG(t.cost_rate) AS avg_perm_cost_rate
    FROM timesheets t
    JOIN staff s ON t.staff_id = s.staff_id
    WHERE s.engagement_type = 'Permanent'
      AND t.cost_rate IS NOT NULL
    GROUP BY s.grade
)
SELECT
    t.timesheet_id,
    t.project_id,
    t.staff_id,
    t.week_commencing,
    t.hours,
    t.charge_rate,
    t.cost_rate                                                     AS known_cost_rate,
    COALESCE(t.cost_rate, pga.avg_perm_cost_rate, 0.0)              AS imputed_cost_rate,
    t.hours * COALESCE(t.cost_rate, 0.0)                            AS known_cost_usd,
    t.hours * COALESCE(t.cost_rate, pga.avg_perm_cost_rate, 0.0)    AS imputed_cost_usd
FROM timesheets t
JOIN staff s ON t.staff_id = s.staff_id
LEFT JOIN perm_grade_averages pga ON s.grade = pga.grade;

-- 4. FY2025 reconciliation: invoiced revenue vs revenue recognised in the general ledger, by entity
WITH invoiced AS (
    SELECT
        p.entity_code,
        SUM(i.invoice_amount) AS invoiced_revenue
    FROM invoices i
    JOIN dim_projects p ON i.project_id = p.project_id
    WHERE i.invoice_date LIKE '2025%'
    GROUP BY p.entity_code
),
ledger AS (
    SELECT
        TRIM(entity_code)       AS entity_code,
        SUM(revenue_recognised) AS gl_revenue
    FROM gl_revenue_summary
    WHERE period_month LIKE '2025%'
    GROUP BY TRIM(entity_code)
)
SELECT
    e.entity_code,
    e.entity_name,
    inv.invoiced_revenue,
    gl.gl_revenue,
    inv.invoiced_revenue - gl.gl_revenue                                         AS variance_usd,
    ROUND((inv.invoiced_revenue - gl.gl_revenue) * 100.0 / NULLIF(gl.gl_revenue, 0), 2) AS variance_pct
FROM dim_entities e
LEFT JOIN invoiced inv ON e.entity_code = inv.entity_code
LEFT JOIN ledger   gl  ON e.entity_code = gl.entity_code
ORDER BY variance_usd DESC;
