"""Capacity curve (validation, HI-Small): positives found when reviewing the top K accounts.

Draws the same validation capacity numbers as chapter 4 section 4.2 for the three
rankings: random ordering, the non-model rule (unique_all_counterparties) and the
selected model (E3 RF + SMOTE 2,250, 3-seed averaged scores). The x-axis is
logarithmic so the 25-100 region the project reports is not squeezed.
Validation only; the test split is never loaded.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.family"] = ["Leelawadee UI", "Tahoma", "DejaVu Sans"]
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.evaluation.metrics import ranking_metrics

PROCESSED = Path("data/processed")
KS = sorted({25, 50, 100, 250, 500, 1000} | set(range(10, 100, 5)) | set(range(100, 1001, 20)))
TICKS = (25, 50, 100, 250, 500, 1000)


def curves():
    table = pd.read_csv(PROCESSED / "HI-Small_validation_all_features.csv", dtype={"account_id": str})
    scores = pd.read_csv(PROCESSED / "tree_uncertainty" / "seed_averaged_scores.csv",
                         dtype={"Unnamed: 0": str}).set_index("Unnamed: 0")
    table = table.merge(scores[["E3_RF"]], left_on="account_id", right_index=True, validate="one_to_one")
    y = table["label"].to_numpy()
    out = pd.DataFrame({"review_k": KS, "random": [k * y.mean() for k in KS]})
    for name, s in [("rule", table["unique_all_counterparties"]), ("model", table["E3_RF"])]:
        m = ranking_metrics(y, s.to_numpy(dtype=float), KS)
        out[name] = [m[f"hits_at_{k}"] for k in KS]
    return out, int(y.sum()), len(y)


def main(output="reports/figures/capacity_curve.png"):
    data, positives, rows = curves()
    data.to_csv("reports/figures/capacity_curve.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(data.review_k, data.model, color="#1f77b4", lw=3, label="โมเดลที่เลือก (RF + SMOTE)")
    ax.plot(data.review_k, data.rule, color="#d62728", lw=2.5, ls="--",
            label="วิธีที่ไม่ใช้โมเดล (จัดตามจำนวนคู่ค้า)")
    ax.plot(data.review_k, data.random, color="gray", lw=2.5, ls=":", label="สุ่มจัดอันดับ")
    marks = data[data.review_k.isin(TICKS)]
    for column, color in [("model", "#1f77b4"), ("rule", "#d62728"), ("random", "gray")]:
        ax.plot(marks.review_k, marks[column], "o", color=color, ms=6)
        # The model is labelled at every reported K; the two near-zero baselines only at
        # the last one, where they finally leave zero, so the figure stays readable.
        points = marks if column == "model" else marks[marks.review_k == TICKS[-1]]
        for k, value in zip(points.review_k, points[column]):
            text = f"{value:.0f}" if column == "model" else f"{value:.1f}"
            ax.annotate(text, (k, value), textcoords="offset points", xytext=(0, 11),
                        ha="center", fontsize=12, fontweight="bold", color=color)
    ax.set_xscale("log")
    ax.set_xticks(TICKS)
    ax.set_xticklabels([f"{k:,}" for k in TICKS], fontsize=11)
    ax.minorticks_off()
    ax.set_xlim(18, 1200)
    ax.set_ylim(-0.6, 16.5)
    ax.set_yticks(np.arange(0, 17, 4))
    ax.set_xlabel("จำนวนบัญชีที่ตรวจ (K บัญชีแรกตามอันดับ)")
    ax.set_ylabel(f"จำนวนบัญชี positive ที่พบ (จากทั้งหมด {positives})")
    ax.set_title(f"ตรวจ K บัญชีแรก พบบัญชี positive กี่บัญชี\n"
                 f"(ชุดตรวจสอบ: {rows:,} บัญชี, {positives} positive)")
    ax.grid(alpha=0.3)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", bbox_to_anchor=(0.02, 0.10), fontsize=10)
    fig.tight_layout()
    fig.savefig(output, dpi=200)
    print(data[data.review_k.isin(TICKS)].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
