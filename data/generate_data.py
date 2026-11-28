import os
import hashlib
import numpy as np
import pandas as pd


def generate_pesapap_extended(seed: int = 77, out_dir: str = "data") -> dict[str, pd.DataFrame]:
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(seed)

    n_users = 4500
    n_txns = 18000

    raw_phones = [f"+2547{rng.integers(10000000, 99999999)}" for _ in range(n_users)]
    # Simulated identifier column to be stripped/pseudonymised during cleaning & privacy step
    raw_identifier_token = [hashlib.sha256(f"salt77:{p}".encode()).hexdigest()[:16] for p in raw_phones]

    signup_dates = pd.to_datetime("2026-01-01") + pd.to_timedelta(
        rng.integers(0, 150, n_users), unit="D"
    )

    users = pd.DataFrame({
        "user_id": np.arange(1, n_users + 1),
        "raw_contact_token": raw_identifier_token,
        "signup_date": signup_dates.strftime("%Y-%m-%d"),
        "county": rng.choice(
            ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret"],
            n_users,
            p=[0.36, 0.18, 0.16, 0.16, 0.14],
        ),
        "acquisition_channel": rng.choice(
            ["Referral", "Social", "Agent", "Search"],
            n_users,
            p=[0.28, 0.27, 0.25, 0.20],
        ),
        "kyc_tier": rng.choice(["Tier 1", "Tier 2", "Tier 3"], n_users, p=[0.55, 0.30, 0.15]),
    })

    txn_dates = pd.to_datetime("2026-01-15") + pd.to_timedelta(
        rng.integers(0, 180, n_txns), unit="D"
    )
    products = rng.choice(
        ["Airtime", "Bill Pay", "Send Money", "Merchant Pay"],
        n_txns,
        p=[0.30, 0.20, 0.35, 0.15],
    )
    amounts = rng.lognormal(6.8, 0.9, n_txns).round(0)

    txns = pd.DataFrame({
        "txn_id": np.arange(100001, 100001 + n_txns),
        "user_id": rng.integers(1, n_users + 1, n_txns),
        "txn_date": txn_dates.strftime("%Y-%m-%d"),
        "product": products,
        "amount": amounts,
        "status": rng.choice(["Completed", "Failed", "Pending"], n_txns, p=[0.93, 0.04, 0.03]),
    })

    exp = pd.DataFrame({
        "user_id": np.arange(1, n_users + 1),
        "experiment_group": rng.choice(["A", "B"], n_users),
    })
    is_b = exp["experiment_group"] == "B"
    exp["converted"] = np.where(
        is_b,
        rng.random(n_users) < 0.145,
        rng.random(n_users) < 0.110,
    ).astype(int)
    exp["assigned_date"] = users["signup_date"]

    # ------------------------------------------------------------------
    # Inject realistic dirty data for the Six-Dimension Quality Audit
    # ------------------------------------------------------------------
    # 1. Uniqueness: duplicate txn_ids and duplicate user_ids
    dup_txn_idx = rng.choice(n_txns, size=120, replace=False)
    txns.loc[dup_txn_idx[:60], "txn_id"] = txns.loc[dup_txn_idx[60:], "txn_id"].values

    dup_user_idx = rng.choice(n_users, size=30, replace=False)
    users.loc[dup_user_idx[:15], "user_id"] = users.loc[dup_user_idx[15:], "user_id"].values

    # 2. Completeness: missing values in key columns
    users.loc[rng.choice(n_users, size=65, replace=False), "county"] = np.nan
    users.loc[rng.choice(n_users, size=50, replace=False), "acquisition_channel"] = np.nan
    txns.loc[rng.choice(n_txns, size=90, replace=False), "amount"] = np.nan
    txns.loc[rng.choice(n_txns, size=45, replace=False), "product"] = None

    # 3. Validity: negative/zero amounts, invalid product/group values, bad date string
    txns.loc[rng.choice(n_txns, size=55, replace=False), "amount"] = -250.0
    txns.loc[rng.choice(n_txns, size=25, replace=False), "amount"] = 0.0
    txns.loc[rng.choice(n_txns, size=20, replace=False), "product"] = "CryptoSwap"
    txns.loc[rng.choice(n_txns, size=15, replace=False), "txn_date"] = "2026-13-45"
    exp.loc[rng.choice(n_users, size=15, replace=False), "experiment_group"] = "C"

    # 4. Accuracy: extreme outlier spikes & pre-signup transactions
    txns.loc[rng.choice(n_txns, size=18, replace=False), "amount"] = 85000000.0
    # Force some transactions earlier than signup_date
    early_idx = rng.choice(n_txns, size=350, replace=False)
    txns.loc[early_idx, "txn_date"] = "2026-01-05"

    # 5. Consistency: casing/whitespace variants & orphan user_id
    users.loc[rng.choice(n_users, size=80, replace=False), "county"] = " nairobi "
    txns.loc[rng.choice(n_txns, size=95, replace=False), "product"] = "send_money"
    txns.loc[rng.choice(n_txns, size=20, replace=False), "user_id"] = 99999

    # 6. Timeliness: future / out-of-window transaction dates
    txns.loc[rng.choice(n_txns, size=30, replace=False), "txn_date"] = "2027-03-10"

    users.to_csv(os.path.join(out_dir, "users_raw.csv"), index=False)
    txns.to_csv(os.path.join(out_dir, "transactions_raw.csv"), index=False)
    exp.to_csv(os.path.join(out_dir, "onboarding_experiment_raw.csv"), index=False)

    return {"users": users, "transactions": txns, "experiment": exp}


if __name__ == "__main__":
    tables = generate_pesapap_extended(seed=77, out_dir="data")
    print(
        f"Generated users={len(tables['users'])}, "
        f"transactions={len(tables['transactions'])}, "
        f"experiment={len(tables['experiment'])}"
    )
