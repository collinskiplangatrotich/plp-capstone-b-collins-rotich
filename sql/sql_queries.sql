-- ============================================================================
-- PesaPap Mobile Money Analytics — Analytical SQL Queries (Track B Capstone)
-- Author: Collins Rotich
-- Database: data/pesapap_clean.db (SQLite 3)
-- ============================================================================

-- Query 1: Product Mix, Completion Reliability & Average Ticket Size
-- Purpose: Evaluate completed Gross Transaction Volume (GTV), share of GTV,
--          average/median proxy ticket, and completion rate by payment product.
SELECT
    product,
    COUNT(*) AS total_post_signup_txns,
    SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_txns,
    ROUND(100.0 * SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) / COUNT(*), 2) AS completion_rate_pct,
    ROUND(SUM(CASE WHEN status = 'Completed' THEN amount ELSE 0 END), 2) AS completed_gtv_kes,
    ROUND(
        100.0 * SUM(CASE WHEN status = 'Completed' THEN amount ELSE 0 END) /
        (SELECT SUM(amount) FROM transactions WHERE is_pre_signup = 0 AND status = 'Completed'),
        2
    ) AS gtv_share_pct,
    ROUND(AVG(CASE WHEN status = 'Completed' THEN amount END), 2) AS avg_ticket_kes
FROM transactions
WHERE is_pre_signup = 0
GROUP BY product
HAVING COUNT(*) >= 100
ORDER BY completed_gtv_kes DESC;


-- Query 2: Acquisition Channel Unit Economics (LEFT JOIN to include non-transacting users)
-- Purpose: Measure registered users, active user conversion (activation rate),
--          completed GTV, ARPU (all registered users), and ARPAU (active users).
SELECT
    u.acquisition_channel,
    COUNT(DISTINCT u.user_id) AS registered_users,
    COUNT(DISTINCT CASE WHEN t.txn_id IS NOT NULL THEN u.user_id END) AS active_users,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN t.txn_id IS NOT NULL THEN u.user_id END) / COUNT(DISTINCT u.user_id),
        2
    ) AS activation_rate_pct,
    COALESCE(COUNT(t.txn_id), 0) AS completed_txns,
    ROUND(COALESCE(SUM(t.amount), 0), 2) AS completed_gtv_kes,
    ROUND(COALESCE(SUM(t.amount), 0) / COUNT(DISTINCT u.user_id), 2) AS arpu_kes,
    ROUND(
        COALESCE(SUM(t.amount), 0) / NULLIF(COUNT(DISTINCT CASE WHEN t.txn_id IS NOT NULL THEN u.user_id END), 0),
        2
    ) AS arpau_kes
FROM users u
LEFT JOIN transactions t
    ON u.user_id = t.user_id
    AND t.is_pre_signup = 0
    AND t.status = 'Completed'
GROUP BY u.acquisition_channel
HAVING COUNT(DISTINCT u.user_id) >= 50
ORDER BY arpu_kes DESC;


-- Query 3: Monthly GTV Trend & Month-over-Month Growth Rate (LAG Window Function)
-- Purpose: Track monthly completed transaction volume and MoM % growth.
WITH monthly_gtv AS (
    SELECT
        SUBSTR(txn_date, 1, 7) AS txn_month,
        COUNT(DISTINCT user_id) AS monthly_active_users,
        COUNT(*) AS completed_txns,
        ROUND(SUM(amount), 2) AS completed_gtv_kes
    FROM transactions
    WHERE is_pre_signup = 0
      AND status = 'Completed'
    GROUP BY SUBSTR(txn_date, 1, 7)
)
SELECT
    txn_month,
    monthly_active_users,
    completed_txns,
    completed_gtv_kes,
    LAG(completed_gtv_kes) OVER (ORDER BY txn_month) AS prev_month_gtv_kes,
    ROUND(
        100.0 * (completed_gtv_kes - LAG(completed_gtv_kes) OVER (ORDER BY txn_month)) /
        NULLIF(LAG(completed_gtv_kes) OVER (ORDER BY txn_month), 0),
        2
    ) AS mom_gtv_growth_pct
FROM monthly_gtv
ORDER BY txn_month;


-- Query 4: Regional & KYC Tier Performance Matrix (JOIN + GROUP BY HAVING)
-- Purpose: Identify high-value county and KYC tier combinations driving GTV.
SELECT
    u.county,
    u.kyc_tier,
    COUNT(DISTINCT u.user_id) AS registered_users,
    COUNT(DISTINCT CASE WHEN t.txn_id IS NOT NULL THEN u.user_id END) AS active_users,
    ROUND(COALESCE(SUM(t.amount), 0), 2) AS completed_gtv_kes,
    ROUND(COALESCE(SUM(t.amount), 0) / COUNT(DISTINCT u.user_id), 2) AS arpu_kes
FROM users u
LEFT JOIN transactions t
    ON u.user_id = t.user_id
    AND t.is_pre_signup = 0
    AND t.status = 'Completed'
GROUP BY u.county, u.kyc_tier
HAVING COUNT(DISTINCT u.user_id) >= 30
ORDER BY completed_gtv_kes DESC;


-- Query 5: Onboarding A/B Experiment Conversion Summary by Arm & Channel
-- Purpose: Compare Control (A) vs. Simplified Onboarding (B) conversion rates.
SELECT
    e.experiment_group,
    u.acquisition_channel,
    COUNT(*) AS assigned_users,
    SUM(e.converted) AS converted_users,
    ROUND(100.0 * SUM(e.converted) / COUNT(*), 2) AS conversion_rate_pct
FROM experiment e
INNER JOIN users u
    ON e.user_id = u.user_id
GROUP BY e.experiment_group, u.acquisition_channel
HAVING COUNT(*) >= 50
ORDER BY u.acquisition_channel, e.experiment_group;


-- Query 6: Top 3 Highest-Spending Pseudonymised Users per County (DENSE_RANK Window Function)
-- Purpose: Benchmark power-user spend concentration using salted SHA-256 pseudonyms (no PII).
WITH user_spend AS (
    SELECT
        u.county,
        u.contact_pseudonym_id,
        u.acquisition_channel,
        u.kyc_tier,
        COUNT(t.txn_id) AS completed_txns,
        ROUND(SUM(t.amount), 2) AS total_spend_kes,
        DENSE_RANK() OVER (
            PARTITION BY u.county
            ORDER BY SUM(t.amount) DESC
        ) AS county_spend_rank
    FROM users u
    INNER JOIN transactions t
        ON u.user_id = t.user_id
    WHERE t.is_pre_signup = 0
      AND t.status = 'Completed'
    GROUP BY u.county, u.contact_pseudonym_id, u.acquisition_channel, u.kyc_tier
    HAVING COUNT(t.txn_id) >= 2
)
SELECT
    county,
    county_spend_rank,
    contact_pseudonym_id,
    acquisition_channel,
    kyc_tier,
    completed_txns,
    total_spend_kes
FROM user_spend
WHERE county_spend_rank <= 3
ORDER BY county, county_spend_rank;
