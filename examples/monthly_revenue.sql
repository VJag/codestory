-- Monthly active revenue by customer tier (excludes refunded invoices)
WITH paid_invoices AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', paid_at) AS billing_month,
        amount_cents / 100.0 AS amount_usd
    FROM invoices
    WHERE status = 'paid'
      AND refunded_at IS NULL
      AND paid_at >= CURRENT_DATE - INTERVAL '12 months'
)
SELECT
    c.tier,
    p.billing_month,
    COUNT(DISTINCT p.customer_id) AS active_customers,
    ROUND(SUM(p.amount_usd), 2) AS total_revenue_usd
FROM paid_invoices p
JOIN customers c ON c.id = p.customer_id
GROUP BY c.tier, p.billing_month
HAVING SUM(p.amount_usd) > 0
ORDER BY p.billing_month DESC, total_revenue_usd DESC;
