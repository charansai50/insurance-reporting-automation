-- Single-month summary for :month (YYYY-MM).
SELECT
  :month AS month_year,
  (SELECT COUNT(*) FROM policies WHERE strftime('%Y-%m', sale_date) = :month)                            AS policies_sold,
  ROUND((SELECT COALESCE(SUM(gross_premium),0) FROM policies WHERE strftime('%Y-%m', sale_date) = :month), 2) AS gross_premium,
  ROUND((SELECT COALESCE(SUM(net_premium),0)   FROM policies WHERE strftime('%Y-%m', sale_date) = :month), 2) AS net_premium,
  (SELECT COUNT(*) FROM claims WHERE strftime('%Y-%m', claim_date) = :month)                             AS claims_reported,
  ROUND((SELECT COALESCE(SUM(paid_amount),0) FROM claims WHERE strftime('%Y-%m', claim_date) = :month), 2)    AS claims_paid,
  ROUND(100.0 * (SELECT COALESCE(SUM(paid_amount),0) FROM claims   WHERE strftime('%Y-%m', claim_date) = :month)
              / NULLIF((SELECT SUM(gross_premium) FROM policies WHERE strftime('%Y-%m', sale_date) = :month), 0), 2) AS loss_ratio_pct;
