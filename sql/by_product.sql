-- Product profitability. Claims are aggregated per policy first to avoid
-- join fan-out double-counting premium.
SELECT p.product,
       p.trip_type,
       p.coverage_tier,
       COUNT(*)                                             AS policies_sold,
       ROUND(SUM(p.gross_premium), 2)                       AS gross_premium,
       ROUND(SUM(COALESCE(cc.paid, 0)), 2)                  AS claims_paid,
       ROUND(100.0 * SUM(COALESCE(cc.paid, 0))
                   / NULLIF(SUM(p.gross_premium), 0), 2)    AS loss_ratio_pct
FROM policies p
LEFT JOIN (
    SELECT policy_id, SUM(paid_amount) AS paid FROM claims GROUP BY policy_id
) cc ON cc.policy_id = p.policy_id
GROUP BY p.product, p.trip_type, p.coverage_tier
ORDER BY gross_premium DESC;
