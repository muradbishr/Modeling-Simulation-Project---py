import random
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from statistics import mean, median
import math
import time

# Optional: try to import scipy for tests and bootstrap utilities
try:
    from scipy.stats import ttest_ind, mannwhitneyu
    SCIPY = True
except Exception:
    SCIPY = False

# -------------------------
# --- Simulation params ---
# -------------------------
NUM_PATIENTS = 100
APP_VISIT_TIME_RANGE = (5, 10)
NO_APP_VISIT_TIME_RANGE = (10, 20)
APP_ERROR_RATE = 0.05
NO_APP_ERROR_RATE = 0.2
APP_EMERGENCY_SUCCESS_RATE = 0.95
NO_APP_EMERGENCY_SUCCESS_RATE = 0.6
RANDOM_SEED = 42
OUT_DIR = Path("simulation_figures")
OUT_DIR.mkdir(exist_ok=True)

random.seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)

# -------------------------
# --- Run simulation ------
# -------------------------
rows = []
for i in range(NUM_PATIENTS):
    uses_app = random.choice([True, False])
    # realistic emergency probability: use 15% if you prefer instead of 50%
    emergency = random.random() < 0.15

    if uses_app:
        visit_time = random.uniform(*APP_VISIT_TIME_RANGE)
        errors = 1 if random.random() < APP_ERROR_RATE else 0
        emergency_success = int(random.random() < APP_EMERGENCY_SUCCESS_RATE) if emergency else None
        diagnosed_correct = int(random.random() >= 0.05)  # example: high correctness with app
    else:
        visit_time = random.uniform(*NO_APP_VISIT_TIME_RANGE)
        errors = 1 if random.random() < NO_APP_ERROR_RATE else 0
        emergency_success = int(random.random() < NO_APP_EMERGENCY_SUCCESS_RATE) if emergency else None
        diagnosed_correct = int(random.random() >= 0.2)  # example: lower correctness without app

    rows.append({
        "patient_index": i,
        "use_app": int(uses_app),
        "visit_time_min": visit_time,
        "had_error": errors,
        "emergency": int(emergency),
        "emergency_success": (emergency_success if emergency else np.nan),
        "diagnosed_correct": diagnosed_correct
    })

df = pd.DataFrame(rows)

# quick group objects
app = df[df["use_app"] == 1].reset_index(drop=True)
no_app = df[df["use_app"] == 0].reset_index(drop=True)

# -------------------------
# --- Helper functions ----
# -------------------------
def bootstrap_mean_ci(arr, n_boot=2000, ci=95):
    """Return mean, (lower, upper) bootstrap CI"""
    arr = np.array(arr)
    if len(arr) == 0:
        return (np.nan, (np.nan, np.nan))
    boots = []
    n = len(arr)
    for _ in range(n_boot):
        sample = np.random.choice(arr, size=n, replace=True)
        boots.append(sample.mean())
    lower = np.percentile(boots, (100 - ci) / 2)
    upper = np.percentile(boots, 100 - (100 - ci) / 2)
    return arr.mean(), (lower, upper)

def permutation_test_mean(a, b, n_perm=5000):
    """Two-sided permutation test for difference of means (returns p-value)."""
    a = np.array(a)
    b = np.array(b)
    obs = abs(a.mean() - b.mean())
    combined = np.concatenate([a, b])
    count = 0
    for _ in range(n_perm):
        np.random.shuffle(combined)
        new_a = combined[:len(a)]
        new_b = combined[len(a):]
        if abs(new_a.mean() - new_b.mean()) >= obs:
            count += 1
    return (count + 1) / (n_perm + 1)

# -------------------------
# --- Compute stats -------
# -------------------------
def summary_stats(series):
    return {
        "n": len(series),
        "mean": float(np.mean(series)) if len(series) else np.nan,
        "median": float(np.median(series)) if len(series) else np.nan,
        "std": float(np.std(series, ddof=1)) if len(series) > 1 else np.nan,
        "min": float(np.min(series)) if len(series) else np.nan,
        "max": float(np.max(series)) if len(series) else np.nan
    }

app_time_stats = summary_stats(app["visit_time_min"])
noapp_time_stats = summary_stats(no_app["visit_time_min"])

# bootstrap CIs
app_mean, app_ci = bootstrap_mean_ci(app["visit_time_min"], n_boot=2000)
noapp_mean, noapp_ci = bootstrap_mean_ci(no_app["visit_time_min"], n_boot=2000)

# p-value for difference of means
if SCIPY:
    tstat, p_val = ttest_ind(app["visit_time_min"], no_app["visit_time_min"], equal_var=False, nan_policy='omit')
else:
    p_val = permutation_test_mean(app["visit_time_min"], no_app["visit_time_min"], n_perm=5000)

# error rates
app_error_rate_emp = app["had_error"].mean()
noapp_error_rate_emp = no_app["had_error"].mean()

# emergency success rates (only among emergencies)
app_emergencies = app[app["emergency"] == 1]
noapp_emergencies = no_app[no_app["emergency"] == 1]
app_emergency_success_rate = app_emergencies["emergency_success"].dropna().mean() if not app_emergencies.empty else np.nan
noapp_emergency_success_rate = noapp_emergencies["emergency_success"].dropna().mean() if not noapp_emergencies.empty else np.nan

# -------------------------
# --- Plot 1: hist & KDE-like lines
# -------------------------
plt.figure(figsize=(8,5))
# histogram for app
plt.hist(app["visit_time_min"], bins=12, alpha=0.6, label=f"With App (n={len(app)})", density=True)
plt.hist(no_app["visit_time_min"], bins=12, alpha=0.5, label=f"Without App (n={len(no_app)})", density=True)
# mean / median lines
plt.axvline(app_time_stats["mean"], linestyle='--', linewidth=1.5, label=f"App mean={app_time_stats['mean']:.2f}min")
plt.axvline(noapp_time_stats["mean"], linestyle='--', linewidth=1.5, label=f"NoApp mean={noapp_time_stats['mean']:.2f}min")
plt.xlabel("Visit time (minutes)")
plt.ylabel("Density")
plt.title("Visit Time Distribution — App vs Non-App")
plt.legend()
plt.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(OUT_DIR / "hist_visit_time.png", dpi=150)
plt.show()

# -------------------------
# --- Plot 2: Boxplots (separate figures)
# -------------------------
plt.figure(figsize=(6,6))
plt.boxplot([app["visit_time_min"].dropna(), no_app["visit_time_min"].dropna()],
            labels=[f"With App (n={len(app)})", f"Without App (n={len(no_app)})"],
            showmeans=True)
plt.ylabel("Visit time (minutes)")
plt.title("Visit Time: Boxplot (median, IQR, outliers, mean)")
plt.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(OUT_DIR / "boxplot_visit_time.png", dpi=150)
plt.show()

# -------------------------
# --- Plot 3: Error rate bar with CI (bootstrap)
# -------------------------
# compute bootstrap CI for proportion via simple resampling
def bootstrap_prop_ci(binary_arr, n_boot=2000, ci=95):
    arr = np.array(binary_arr)
    boots = []
    n = len(arr)
    for _ in range(n_boot):
        sample = np.random.choice(arr, size=n, replace=True)
        boots.append(sample.mean())
    lower = np.percentile(boots, (100 - ci)/2)
    upper = np.percentile(boots, 100-(100-ci)/2)
    return arr.mean(), (lower, upper)

app_err_mean, app_err_ci = bootstrap_prop_ci(app["had_error"])
noapp_err_mean, noapp_err_ci = bootstrap_prop_ci(no_app["had_error"])

plt.figure(figsize=(6,5))
x = np.arange(2)
vals = [app_err_mean*100, noapp_err_mean*100]
errs = [(app_err_mean - app_err_ci[0])*100, (noapp_err_mean - noapp_err_ci[0])*100]  # lower diff for symmetric cap
plt.bar(x, vals, yerr=[errs, errs], capsize=8)
plt.xticks(x, ['With App', 'Without App'])
plt.ylabel("Error rate (%)")
plt.title("Input/Error Rate with 95% bootstrap CI")
for i, v in enumerate(vals):
    plt.text(i, v + 1.5, f"{v:.1f}%", ha='center')
plt.grid(alpha=0.2, axis='y')
plt.tight_layout()
plt.savefig(OUT_DIR / "error_rate_bar_ci.png", dpi=150)
plt.show()

# -------------------------
# --- Plot 4: Emergency outcomes stacked bar
# -------------------------
# Count emergencies and successes
app_em_total = len(app_emergencies)
noapp_em_total = len(noapp_emergencies)
app_em_success = int(app_emergencies["emergency_success"].sum() if not app_emergencies.empty else 0)
noapp_em_success = int(noapp_emergencies["emergency_success"].sum() if not noapp_emergencies.empty else 0)
app_em_fail = app_em_total - app_em_success
noapp_em_fail = noapp_em_total - noapp_em_success

labels = ["With App", "Without App"]
success_counts = [app_em_success, noapp_em_success]
fail_counts = [app_em_fail, noapp_em_fail]

plt.figure(figsize=(6,5))
x = np.arange(len(labels))
plt.bar(x, success_counts, label="Successful", bottom=0)
plt.bar(x, fail_counts, label="Failed", bottom=success_counts)
plt.xticks(x, labels)
plt.ylabel("Number of emergencies")
plt.title("Emergency outcomes (success vs failure)")
plt.legend()
plt.grid(alpha=0.15, axis='y')
for i in x:
    total = success_counts[i] + fail_counts[i]
    plt.text(i, total + 0.2, f"n={total}", ha='center')
plt.tight_layout()
plt.savefig(OUT_DIR / "emergency_outcomes_stacked.png", dpi=150)
plt.show()

# -------------------------
# --- Plot 5: Scatter - visit time vs had_error
# -------------------------
plt.figure(figsize=(7,5))
# jitter the binary had_error to avoid overlap
jitter = (np.random.rand(len(df)) - 0.5) * 0.1
plt.scatter(df["visit_time_min"], df["had_error"] + jitter, alpha=0.6, s=40)
plt.yticks([0,1])
plt.xlabel("Visit time (min)")
plt.ylabel("Had input error (0/1)")
plt.title("Visit time vs. input error (each point = patient)")
plt.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(OUT_DIR / "scatter_time_vs_error.png", dpi=150)
plt.show()

# -------------------------
# --- Plot 6: ECDF (cumulative distribution) for visit times
# -------------------------
def ecdf(data):
    x = np.sort(np.array(data))
    y = np.arange(1, len(x)+1) / len(x)
    return x, y

x_app, y_app = ecdf(app["visit_time_min"])
x_no, y_no = ecdf(no_app["visit_time_min"])
plt.figure(figsize=(8,5))
plt.step(x_app, y_app, where='post', label=f"With App (n={len(app)})")
plt.step(x_no, y_no, where='post', label=f"Without App (n={len(no_app)})")
plt.xlabel("Visit time (min)")
plt.ylabel("ECDF")
plt.title("ECDF of visit times (compare percentiles)")
plt.legend()
plt.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(OUT_DIR / "ecdf_visit_time.png", dpi=150)
plt.show()

# -------------------------
# --- Print summary stats to console / text file
# -------------------------
summary_text = f"""
SUMMARY (N = {NUM_PATIENTS})
--------------------------------
App users (n={len(app)}):
 - Visit time mean = {app_time_stats['mean']:.2f} min, median = {app_time_stats['median']:.2f}, std = {app_time_stats['std']:.2f}
 - Visit time 95% bootstrap mean CI = [{app_ci[0]:.2f}, {app_ci[1]:.2f}]
 - Error rate = {app_err_mean*100:.2f}%
 - Emergencies (n) = {app_em_total}, emergency success rate = {app_emergency_success_rate if not math.isnan(app_emergency_success_rate) else 'N/A'}

Non-app users (n={len(no_app)}):
 - Visit time mean = {noapp_time_stats['mean']:.2f} min, median = {noapp_time_stats['median']:.2f}, std = {noapp_time_stats['std']:.2f}
 - Visit time 95% bootstrap mean CI = [{noapp_ci[0]:.2f}, {noapp_ci[1]:.2f}]
 - Error rate = {noapp_err_mean*100:.2f}%
 - Emergencies (n) = {noapp_em_total}, emergency success rate = {noapp_emergency_success_rate if not math.isnan(noapp_emergency_success_rate) else 'N/A'}

Statistical tests:
 - Difference in mean visit time p-value = {p_val:.4f} ({'scipy t-test' if SCIPY else 'permutation test fallback'})
"""
print(summary_text)
with open(OUT_DIR / "summary_stats.txt", "w", encoding="utf-8") as f:
    f.write(summary_text)

# -------------------------
# --- Notes & next steps ---
# -------------------------
print("Figures saved to:", OUT_DIR.resolve())
print("If you want to run the analysis on the real CSV dataset, replace the simulation block")
print("with: df = pd.read_csv('medical_assistant_synthetic_dataset.csv') and then compute the same groups\n")
