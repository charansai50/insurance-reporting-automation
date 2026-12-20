-- Data-quality control checks run on every pipeline execution (reliability).
SELECT 'premium_not_null' AS check_name, 'policies' AS table_name, COUNT(*) AS failed_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM policies WHERE gross_premium IS NULL
UNION ALL
SELECT 'premium_positive', 'policies', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM policies WHERE gross_premium <= 0
UNION ALL
SELECT 'paid_le_incurred', 'claims', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM claims WHERE paid_amount > claim_amount
UNION ALL
SELECT 'claim_within_coverage', 'claims', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM claims c JOIN policies p ON p.policy_id = c.policy_id
WHERE c.claim_date < p.start_date
UNION ALL
SELECT 'settlement_non_negative', 'claims', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM claims WHERE settlement_days < 0
UNION ALL
SELECT 'orphan_claims', 'claims', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM claims c LEFT JOIN policies p ON p.policy_id = c.policy_id
WHERE p.policy_id IS NULL;
