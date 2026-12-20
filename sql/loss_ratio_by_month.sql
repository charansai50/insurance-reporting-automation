-- Monthly loss ratio: claims paid in month / gross written premium in month.
-- Month spine is the union of premium and claim months (SQLite-portable; no
-- FULL OUTER JOIN needed).
WITH months AS (
    SELECT DISTINCT strftime('%Y-%m', sale_date)  AS m FROM policies
    UNION
    SELECT DISTINCT strftime('%Y-%m', claim_date) AS m FROM claims
),
prem AS (
    SELECT strftime('%Y-%m', sale_date) AS m, SUM(gross_premium) AS gwp
    FROM policies GROUP BY m
),
clm AS (
    SELECT strftime('%Y-%m', claim_date) AS m, SUM(paid_amount) AS paid, COUNT(*) AS cnt
    FROM claims GROUP BY m
)
SELECT months.m                                 AS month_year,
       ROUND(COALESCE(prem.gwp, 0), 2)          AS gross_written_premium,
       ROUND(COALESCE(clm.paid, 0), 2)          AS claims_paid,
       COALESCE(clm.cnt, 0)                     AS claim_count,
       ROUND(100.0 * COALESCE(clm.paid, 0)
                   / NULLIF(prem.gwp, 0), 2)     AS loss_ratio_pct
FROM months
LEFT JOIN prem ON prem.m = months.m
LEFT JOIN clm  ON clm.m  = months.m
ORDER BY months.m;
