import os

readme_content = """# PesaPap Dataset Documentation, Data Dictionary & Privacy Statement

**Repository:** `plp-capstone-b-collins-rotich`  
**Track:** Track B — Fintech and Mobile Money  
**Generator Script:** `data/generate_data.py` (`seed = 77`)  

---

## 1. Data Provenance & Reproduction
* **Source:** Extended synthetic fintech dataset modelled on the Week 5 PesaPap mobile-money schema (`users`, `transactions`, and `onboarding_experiment`), generated reproducibly via `data/generate_data.py` using NumPy's `default_rng(77)`.
* **Licence:** Educational / Open Synthetic Capstone Dataset (MIT-compatible for academic portfolio use).
* **Generation / Observation Window:** `2026-01-01` through `2026-07-15` (`observation_cutoff = "2026-07-15"`).
* **Scale:**
  * `users_raw.csv`: **4,500** rows -> **4,371** clean rows (`users` table in SQLite)
  * `transactions_raw.csv`: **18,000** rows -> **17,132** clean rows (`transactions` table in SQLite; **10,252** post-signup completed transactions)
  * `onboarding_experiment_raw.csv`: **4,500** rows -> **4,357** clean rows (`experiment` table in SQLite)

### How to Reproduce the Raw & Clean Datasets
1. **Generate raw CSV files (`data/users_raw.csv`, `data/transactions_raw.csv`, `data/onboarding_experiment_raw.csv`):**
   ```bash
   python data/generate_data.py
