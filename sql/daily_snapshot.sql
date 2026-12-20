-- Single-day operational snapshot for :report_date (YYYY-MM-DD).
SELECT
  :report_date AS report_date,
  (SELECT COUNT(*) FROM policies WHERE sale_date = :report_date)                        AS policies_sold,
  ROUND((SELECT COALESCE(SUM(gross_premium),0) FROM policies WHERE sale_date = :report_date), 2) AS gross_premium,
  ROUND((SELECT COALESCE(SUM(net_premium),0)   FROM policies WHERE sale_date = :report_date), 2) AS net_premium,
  (SELECT COUNT(*) FROM claims WHERE claim_date = :report_date)                         AS claims_reported,
  ROUND((SELECT COALESCE(SUM(paid_amount),0) FROM claims WHERE claim_date = :report_date), 2)    AS claims_paid;
