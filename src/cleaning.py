import hashlib
import os
import numpy as np
import pandas as pd

VALID_COUNTIES = {"Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret"}
VALID_CHANNELS = {"Referral", "Social", "Agent", "Search"}
VALID_KYC_TIERS = {"Tier 1", "Tier 2", "Tier 3"}
VALID_PRODUCTS = {"Airtime", "Bill Pay", "Send Money", "Merchant Pay"}
VALID_STATUSES = {"Completed", "Failed", "Pending"}
VALID_GROUPS = {"A", "B"}


def _pseudonymise_series(series: pd.Series, salt: str = "pesapap_track_b_2026") -> pd.Series:
    """Apply salted SHA-256 hashing to personal/contact identifiers."""
    return (
        series.fillna("MISSING")
        .astype(str)
        .map(lambda val: hashlib.sha256(f"{salt}:{val}".encode("utf-8")).hexdigest()[:12])
    )


def clean_pesapap_data(
    users_df: pd.DataFrame,
    txns_df: pd.DataFrame,
    exp_df: pd.DataFrame,
    observation_cutoff: str = "2026-07-15",
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """
    Audit and clean PesaPap users, transactions, and onboarding experiment tables.

    Parameters
    ----------
    users_df : pd.DataFrame
        Raw users extract.
    txns_df : pd.DataFrame
        Raw transactions extract.
    exp_df : pd.DataFrame
        Raw onboarding experiment extract.
    observation_cutoff : str, default "2026-07-15"
        Upper date bound for valid in-window transactions.

    Returns
    -------
    tuple[dict[str, pd.DataFrame], pd.DataFrame]
        A dictionary containing cleaned DataFrames ('users', 'transactions', 'experiment')
        and a structured cleaning_log DataFrame recording every step and row impact.
    """
    log_entries: list[dict] = []

    users = users_df.copy()
    txns = txns_df.copy()
    exp = exp_df.copy()

    # 1. Privacy & Pseudonymisation (Section 3.23)
    if "raw_contact_token" in users.columns:
        users["contact_pseudonym_id"] = _pseudonymise_series(users["raw_contact_token"])
        users = users.drop(columns=["raw_contact_token"])
        log_entries.append({
            "step": 1,
            "table": "users",
            "dimension": "Privacy & Compliance",
            "rule": "Salted SHA-256 pseudonymisation of raw_contact_token into contact_pseudonym_id and removal of raw identifier",
            "rows_affected": len(users),
            "rows_remaining": len(users),
        })

    # 2. Consistency: Normalise whitespace and casing on categorical fields
    county_before = users["county"].copy()
    county_map = {c.lower(): c for c in VALID_COUNTIES}
    users["county"] = (
        users["county"]
        .where(users["county"].notna(), np.nan)
        .map(lambda v: county_map.get(str(v).strip().lower(), str(v).strip()) if pd.notna(v) else np.nan)
    )
    county_fixed = int((county_before.fillna("__NA__") != users["county"].fillna("__NA__")).sum())
    log_entries.append({
        "step": 2,
        "table": "users",
        "dimension": "Consistency",
        "rule": "Trimmed whitespace and standardised casing on county (e.g. ' nairobi ' -> 'Nairobi')",
        "rows_affected": county_fixed,
        "rows_remaining": len(users),
    })

    prod_before = txns["product"].copy()
    prod_map = {
        "airtime": "Airtime",
        "bill pay": "Bill Pay",
        "bill_pay": "Bill Pay",
        "send money": "Send Money",
        "send_money": "Send Money",
        "merchant pay": "Merchant Pay",
        "merchant_pay": "Merchant Pay",
    }
    txns["product"] = (
        txns["product"]
        .where(txns["product"].notna(), np.nan)
        .map(lambda v: prod_map.get(str(v).strip().lower(), str(v).strip()) if pd.notna(v) else np.nan)
    )
    prod_fixed = int((prod_before.fillna("__NA__") != txns["product"].fillna("__NA__")).sum())
    log_entries.append({
        "step": 3,
        "table": "transactions",
        "dimension": "Consistency",
        "rule": "Standardised product naming and casing (e.g. 'send_money' -> 'Send Money')",
        "rows_affected": prod_fixed,
        "rows_remaining": len(txns),
    })

    # 3. Uniqueness: Deduplicate primary keys (user_id, txn_id)
    before_u_dup = len(users)
    users = users.drop_duplicates(subset=["user_id"], keep="first").copy()
    log_entries.append({
        "step": 4,
        "table": "users",
        "dimension": "Uniqueness",
        "rule": "Removed duplicate user_id records keeping first occurrence",
        "rows_affected": before_u_dup - len(users),
        "rows_remaining": len(users),
    })

    before_t_dup = len(txns)
    txns = txns.drop_duplicates(subset=["txn_id"], keep="first").copy()
    log_entries.append({
        "step": 5,
        "table": "transactions",
        "dimension": "Uniqueness",
        "rule": "Removed duplicate txn_id records keeping first occurrence",
        "rows_affected": before_t_dup - len(txns),
        "rows_remaining": len(txns),
    })

    # 4. Completeness & Validity on users
    before_u_val = len(users)
    users["signup_dt"] = pd.to_datetime(users["signup_date"], format="%Y-%m-%d", errors="coerce")
    valid_user_mask = (
        users["user_id"].notna()
        & users["signup_dt"].notna()
        & users["county"].isin(VALID_COUNTIES)
        & users["acquisition_channel"].isin(VALID_CHANNELS)
        & users["kyc_tier"].isin(VALID_KYC_TIERS)
    )
    users = users[valid_user_mask].copy()
    users["signup_date"] = users["signup_dt"].dt.strftime("%Y-%m-%d")
    users = users.drop(columns=["signup_dt"])
    log_entries.append({
        "step": 6,
        "table": "users",
        "dimension": "Completeness & Validity",
        "rule": "Dropped user rows with null/invalid county, acquisition_channel, kyc_tier, or signup_date",
        "rows_affected": before_u_val - len(users),
        "rows_remaining": len(users),
    })

    # 5. Completeness, Validity & Timeliness on transactions
    before_t_val = len(txns)
    txns["txn_dt"] = pd.to_datetime(txns["txn_date"], format="%Y-%m-%d", errors="coerce")
    txns["amount"] = pd.to_numeric(txns["amount"], errors="coerce")
    cutoff_dt = pd.Timestamp(observation_cutoff)

    valid_txn_mask = (
        txns["txn_id"].notna()
        & txns["user_id"].notna()
        & txns["txn_dt"].notna()
        & (txns["txn_dt"] <= cutoff_dt)
        & txns["product"].isin(VALID_PRODUCTS)
        & txns["status"].isin(VALID_STATUSES)
        & txns["amount"].notna()
        & (txns["amount"] > 0)
    )
    txns = txns[valid_txn_mask].copy()
    txns["txn_date"] = txns["txn_dt"].dt.strftime("%Y-%m-%d")
    txns = txns.drop(columns=["txn_dt"])
    log_entries.append({
        "step": 7,
        "table": "transactions",
        "dimension": "Completeness, Validity & Timeliness",
        "rule": f"Dropped rows with null/non-positive amount, invalid product/status, unparseable date, or txn_date > {observation_cutoff}",
        "rows_affected": before_t_val - len(txns),
        "rows_remaining": len(txns),
    })

    # 6. Consistency (Referential Integrity) on transactions
    valid_user_ids = set(users["user_id"].unique())
    before_t_fk = len(txns)
    txns = txns[txns["user_id"].isin(valid_user_ids)].copy()
    log_entries.append({
        "step": 8,
        "table": "transactions",
        "dimension": "Consistency (Referential Integrity)",
        "rule": "Dropped orphan transactions whose user_id does not exist in clean users table",
        "rows_affected": before_t_fk - len(txns),
        "rows_remaining": len(txns),
    })

    # 7. Accuracy: Flag pre-signup transactions & cap extreme amount outliers
    txns = txns.merge(users[["user_id", "signup_date"]], on="user_id", how="left")
    txns["is_pre_signup"] = (txns["txn_date"] < txns["signup_date"]).astype(int)
    pre_signup_count = int(txns["is_pre_signup"].sum())
    txns = txns.drop(columns=["signup_date"])
    log_entries.append({
        "step": 9,
        "table": "transactions",
        "dimension": "Accuracy (Temporal Ordering)",
        "rule": "Flagged pre-signup transactions (txn_date < signup_date) via is_pre_signup without silent deletion",
        "rows_affected": pre_signup_count,
        "rows_remaining": len(txns),
    })

    p995 = float(txns["amount"].quantile(0.995))
    outlier_mask = txns["amount"] > p995
    outlier_count = int(outlier_mask.sum())
    txns["is_amount_capped"] = outlier_mask.astype(int)
    txns["amount"] = np.where(outlier_mask, p995, txns["amount"]).round(2)
    log_entries.append({
        "step": 10,
        "table": "transactions",
        "dimension": "Accuracy (Outlier Control)",
        "rule": f"Capped extreme amount spikes above 99.5th percentile ({p995:,.2f}) and flagged via is_amount_capped",
        "rows_affected": outlier_count,
        "rows_remaining": len(txns),
    })

    # 8. Clean onboarding_experiment table
    before_exp = len(exp)
    exp["assigned_dt"] = pd.to_datetime(exp["assigned_date"], format="%Y-%m-%d", errors="coerce")
    exp = exp.drop_duplicates(subset=["user_id"], keep="first").copy()
    valid_exp_mask = (
        exp["user_id"].isin(valid_user_ids)
        & exp["experiment_group"].isin(VALID_GROUPS)
        & exp["converted"].isin([0, 1])
        & exp["assigned_dt"].notna()
    )
    exp = exp[valid_exp_mask].copy()
    exp["assigned_date"] = exp["assigned_dt"].dt.strftime("%Y-%m-%d")
    exp = exp.drop(columns=["assigned_dt"])
    log_entries.append({
        "step": 11,
        "table": "experiment",
        "dimension": "Validity & Consistency",
        "rule": "Deduplicated experiment rows and retained valid user_ids, groups (A/B), binary conversions, and valid dates",
        "rows_affected": before_exp - len(exp),
        "rows_remaining": len(exp),
    })

    cleaning_log = pd.DataFrame(log_entries)
    clean_tables = {
        "users": users.reset_index(drop=True),
        "transactions": txns.reset_index(drop=True),
        "experiment": exp.reset_index(drop=True),
    }
    return clean_tables, cleaning_log


if __name__ == "__main__":
    users_in = pd.read_csv(os.path.join("data", "users_raw.csv"))
    txns_in = pd.read_csv(os.path.join("data", "transactions_raw.csv"))
    exp_in = pd.read_csv(os.path.join("data", "onboarding_experiment_raw.csv"))

    cleaned, log = clean_pesapap_data(users_in, txns_in, exp_in)
    print(log.to_string(index=False))
