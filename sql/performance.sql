-- The purchase month identifies the cohort. Refund settlement dates are unavailable.
CREATE VIEW monthly AS
WITH totals AS (
    SELECT substr(purchased, 1, 7) AS month,
           COUNT(*) AS orders,
           SUM(paid_cents) AS sales_cents,
           SUM(refund_cents) AS refunds_cents,
           SUM(paid_cents - refund_cents) AS net_cents
    FROM orders
    GROUP BY month
)
SELECT *,
       ROUND(100.0 * refunds_cents / sales_cents, 3) AS refund_pct,
       net_cents - LAG(net_cents) OVER (ORDER BY month) AS net_change_cents
FROM totals
ORDER BY month;

-- Separate refund concentration from refund intensity.
CREATE VIEW segments AS
WITH totals AS (
    SELECT channel, category, COUNT(*) AS orders,
           SUM(paid_cents) AS sales_cents,
           SUM(refund_cents) AS refunds_cents
    FROM orders
    GROUP BY channel, category
)
SELECT *, sales_cents - refunds_cents AS net_cents,
       ROUND(100.0 * refunds_cents / sales_cents, 3) AS refund_pct,
       ROUND(100.0 * refunds_cents / NULLIF(SUM(refunds_cents) OVER (), 0), 3) AS refund_share_pct,
       DENSE_RANK() OVER (ORDER BY refunds_cents DESC) AS refund_rank
FROM totals
ORDER BY refund_rank, channel, category;
