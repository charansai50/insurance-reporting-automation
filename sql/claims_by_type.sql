-- Claim mix and severity by type.
SELECT claim_type,
       COUNT(*)                                            AS claim_count,
       ROUND(SUM(claim_amount), 2)                         AS incurred,
       ROUND(SUM(paid_amount), 2)                          AS paid,
       ROUND(AVG(paid_amount), 2)                          AS avg_paid,
       ROUND(AVG(settlement_days), 1)                      AS avg_settlement_days,
       SUM(CASE WHEN status = 'DECLINED' THEN 1 ELSE 0 END) AS declined
FROM claims
GROUP BY claim_type
ORDER BY paid DESC;
