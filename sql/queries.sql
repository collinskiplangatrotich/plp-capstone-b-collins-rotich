-- ============================================================================
-- PesaPap Capstone Analytics (Track B: Fintech & Mobile Money)
-- File: sql/queries.sql
-- Dialect: SQLite 3
-- Purpose: Answer core stakeholder analytical questions on product mix,
--          acquisition channel value, high-performing segments, monthly growth,
--          onboarding experiment lift, and top user concentration.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Query 1: Post-Signup Transaction Performance & Completion Rate by Product
-- Business Question: Which payment products generate the highest completed
--                    transaction volume and completion reliability?
-- ----------------------------------------------------------------------------
SELECT
    product,
    COUNT(*) AS total_txns,
    SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_txns,
    ROUND(100.0 * SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) / COUNT(*), 2) AS completion_rate_pct,
    ROUND(SUM(CASE WHEN status = 'Completed' THEN amount ELSE 0 END), 2) AS completed_volume_kes,
    ROUND(AVG(CASE WHEN status = 'Completed' THEN amount END), 2) AS avg_completed_amount_kes
FROM transactions
WHERE is_pre_signup = 0
GROUP BY product
ORDER BY completed_volume_kes DESC;


-- ----------------------------------------------------------------------------
-- Query 2: Acquisition Channel Activation & Revenue per Registered User (LEFT JOIN)
-- Business Question: Which acquisition channels bring the highest share of
--                    active transacting users and completed payment volume?
-- ----------------------------------------------------------------------------
SELECT
    u.acquisition_channel,
    COUNT(DISTINCT u.user_id) AS total_users,
    COUNT(DISTINCT CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.user_id END) AS active_transacting_users,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.user_id END)
        / COUNT(DISTINCT u.user_id),
        2
    ) AS active_user_rate_pct,
    COUNT(CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.txn_id END) AS completed_txns,
    ROUND(COALESCE(SUM(CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.amount ELSE 0 END), 0), 2) AS total_completed_kes,
    ROUND(
        COALESCE(SUM(CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.amount ELSE 0 END), 0)
        / COUNT(DISTINCT u.user_id),
        2
    ) AS revenue_per_registered_user_kes
FROM users u
LEFT JOIN transactions t
    ON u.user_id = t.user_id
GROUP BY u.acquisition_channel
ORDER BY total_completed_kes DESC;


-- ----------------------------------------------------------------------------
-- Query 3: High-Volume County & KYC Tier Segments (INNER JOIN + GROUP BY + HAVING)
-- Business Question: Which county and KYC tier segments exceed 400 completed
--                    transactions and KES 500,000 in post-signup volume?
-- ----------------------------------------------------------------------------
SELECT
    u.county,
    u.kyc_tier,
    COUNT(DISTINCT u.user_id) AS segment_users,
    COUNT(t.txn_id) AS completed_txns,
    ROUND(SUM(t.amount), 2) AS total_volume_kes,
    ROUND(AVG(t.amount), 2) AS avg_txn_kes
FROM users u
INNER JOIN transactions t
    ON u.user_id = t.user_id
WHERE t.status = 'Completed'
  AND t.is_pre_signup = 0
GROUP BY u.county, u.kyc_tier
HAVING COUNT(t.txn_id) >= 400
   AND SUM(t.amount) >= 500000
ORDER BY total_volume_kes DESC;


-- ----------------------------------------------------------------------------
-- Query 4: Monthly Transaction Volume, MoM Growth & Cumulative Trend (Window Function)
-- Business Question: How has post-signup completed volume scaled month over month,
--                    and what is the cumulative trajectory across the window?
-- Note: July 2026 reflects a partial month through the 2026-07-15 cutoff.
-- ----------------------------------------------------------------------------
WITH monthly_metrics AS (
    SELECT
        SUBSTR(txn_date, 1, 7) AS txn_month,
        COUNT(*) AS completed_txns,
        COUNT(DISTINCT user_id) AS monthly_active_users,
        ROUND(SUM(amount), 2) AS monthly_volume_kes
    FROM transactions
    WHERE status = 'Completed'
      AND is_pre_signup = 0
    GROUP BY SUBSTR(txn_date, 1, 7)
)
SELECT
    txn_month,
    completed_txns,
    monthly_active_users,
    monthly_volume_kes,
    LAG(monthly_volume_kes) OVER (ORDER BY txn_month) AS prev_month_volume_kes,
    ROUND(
        100.0 * (monthly_volume_kes - LAG(monthly_volume_kes) OVER (ORDER BY txn_month))
        / NULLIF(LAG(monthly_volume_kes) OVER (ORDER BY txn_month), 0),
        2
    ) AS mom_volume_growth_pct,
    ROUND(
        SUM(monthly_volume_kes) OVER (
            ORDER BY txn_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS cumulative_volume_kes
FROM monthly_metrics
ORDER BY txn_month;


-- ----------------------------------------------------------------------------
-- Query 5: Onboarding Experiment Conversion Rate by Group & Channel (Multi-Table JOIN)
-- Business Question: Does the simplified onboarding variant (Group B) outperform
--                    Control (Group A) consistently across acquisition channels?
-- ----------------------------------------------------------------------------
SELECT
    e.experiment_group,
    u.acquisition_channel,
    COUNT(DISTINCT e.user_id) AS assigned_users,
    SUM(e.converted) AS converted_users,
    ROUND(100.0 * SUM(e.converted) / COUNT(DISTINCT e.user_id), 2) AS conversion_rate_pct,
    COUNT(DISTINCT CASE WHEN t.status = 'Completed' AND t.is_pre_signup = 0 THEN t.user_id END) AS post_signup_transacting_users
FROM experiment e
INNER JOIN users u
    ON e.user_id = u.user_id
LEFT JOIN transactions t
    ON e.user_id = t.user_id
GROUP BY e.experiment_group, u.acquisition_channel
ORDER BY u.acquisition_channel, e.experiment_group;


-- ----------------------------------------------------------------------------
-- Query 6: Top 3 Highest-Spending Pseudonymised Users per County (Partitioned Window)
-- Business Question: What share of each county's completed volume comes from its
--                    top three transacting users (using pseudonymised IDs only)?
-- ----------------------------------------------------------------------------
WITH user_spend AS (
    SELECT
        u.user_id,
        u.contact_pseudonym_id,
        u.county,
        u.acquisition_channel,
        COUNT(t.txn_id) AS completed_txns,
        ROUND(SUM(t.amount), 2) AS total_spend_kes
    FROM users u
    INNER JOIN transactions t
        ON u.user_id = t.user_id
    WHERE t.status = 'Completed'
      AND t.is_pre_signup = 0
    GROUP BY u.user_id, u.contact_pseudonym_id, u.county, u.acquisition_channel
),
ranked_users AS (
    SELECT
        contact_pseudonym_id,
        county,
        acquisition_channel,
        completed_txns,
        total_spend_kes,
        DENSE_RANK() OVER (PARTITION BY county ORDER BY total_spend_kes DESC) AS county_spend_rank,
        ROUND(100.0 * total_spend_kes / SUM(total_spend_kes) OVER (PARTITION BY county), 2) AS pct_of_county_volume
    FROM user_spend
)
SELECT
    contact_pseudonym_id,
    county,
    acquisition_channel,
    completed_txns,
    total_spend_kes,
    county_spend_rank,
    pct_of_county_volume
FROM ranked_users
WHERE county_spend_rank <= 3
ORDER BY county, county_spend_rank;
