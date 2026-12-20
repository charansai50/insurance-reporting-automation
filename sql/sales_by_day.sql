-- Daily sales between :start_date and :end_date (inclusive). Powers the
-- "last 30 days" trend on the daily report.
SELECT sale_date                       AS day,
       COUNT(*)                        AS policies_sold,
       ROUND(SUM(gross_premium), 2)    AS gross_premium
FROM policies
WHERE sale_date BETWEEN :start_date AND :end_date
GROUP BY sale_date
ORDER BY sale_date;
