-- Monthly sales trend across the whole book.
SELECT strftime('%Y-%m', sale_date)   AS month_year,
       COUNT(*)                        AS policies_sold,
       ROUND(SUM(gross_premium), 2)    AS gross_premium,
       ROUND(SUM(net_premium), 2)      AS net_premium
FROM policies
GROUP BY month_year
ORDER BY month_year;
