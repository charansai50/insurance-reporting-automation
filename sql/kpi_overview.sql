-- Headline KPIs across the whole book.
SELECT
  (SELECT COUNT(*) FROM policies)                                   AS policies,
  (SELECT COUNT(*) FROM policies WHERE status = 'ACTIVE')           AS active_policies,
  ROUND((SELECT SUM(gross_premium) FROM policies), 2)               AS gross_written_premium,
  ROUND((SELECT SUM(net_premium)   FROM policies), 2)               AS net_written_premium,
  ROUND((SELECT AVG(gross_premium) FROM policies), 2)               AS avg_premium,
  (SELECT COUNT(*) FROM claims)                                     AS claims,
  ROUND((SELECT SUM(paid_amount) FROM claims), 2)                   AS claims_paid,
  ROUND(100.0 * (SELECT COUNT(*) FROM claims)
              / (SELECT COUNT(*) FROM policies), 2)                 AS claim_frequency_pct,
  ROUND(100.0 * (SELECT SUM(paid_amount)   FROM claims)
              / (SELECT SUM(gross_premium) FROM policies), 2)       AS loss_ratio_pct;
