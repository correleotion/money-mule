"""Generate the reproducible Week-2 EDA and human-audit artifacts.

The script reads the verified IBM AMLworld HI-Small snapshot, joins the
account-level proxy labels, writes summary tables, renders exploratory plots,
and prepares a stratified 40-attempt review pack (five per typology). It never fills the human
review fields or signs off the manual audit.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

# Use the first installed Thai-capable font (Windows, macOS, Linux) so the
# slide-ready Thai labels render instead of empty boxes.
_INSTALLED_FONTS = {font.name for font in matplotlib.font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = next(
    (
        name
        for name in ("Tahoma", "Leelawadee UI", "Thonburi", "Noto Sans Thai")
        if name in _INSTALLED_FONTS
    ),
    "DejaVu Sans",
)
import networkx as nx
import numpy as np
import pandas as pd

from src.data.currency import add_usd_amounts, usd_rates
from src.data.parse_patterns import TRANS_COLUMNS, LaunderingAttempt, parse_patterns
from src.labels.build_proxy import _qualifying_accounts, qualifying_events

CORE_TYPOLOGIES = {"STACK", "CYCLE", "GATHER-SCATTER", "SCATTER-GATHER"}
MODELING_CUTOFF = pd.Timestamp("2022-09-10 23:59:59")
HUMAN_AUDIT_SAMPLES_PER_TYPOLOGY = 5


def load_transactions(path: Path) -> pd.DataFrame:
    transactions = pd.read_csv(path)
    if len(transactions.columns) != len(TRANS_COLUMNS):
        raise ValueError(
            f"Expected {len(TRANS_COLUMNS)} transaction columns, "
            f"found {len(transactions.columns)}"
        )
    transactions.columns = TRANS_COLUMNS
    transactions["Timestamp"] = pd.to_datetime(
        transactions["Timestamp"], format="%Y/%m/%d %H:%M"
    )
    return transactions


def save_data_quality(transactions: pd.DataFrame, output_dir: Path) -> None:
    rows = []
    for column in transactions.columns:
        rows.append(
            {
                "column": column,
                "dtype": str(transactions[column].dtype),
                "missing_count": int(transactions[column].isna().sum()),
                "missing_share": float(transactions[column].isna().mean()),
                "unique_count": int(transactions[column].nunique(dropna=True)),
            }
        )
    pd.DataFrame(rows).to_csv(output_dir / "data_quality.csv", index=False)


def account_features(transactions: pd.DataFrame) -> pd.DataFrame:
    outbound = transactions.groupby("From Account").agg(
        outbound_txn_count=("To Account", "size"),
        outbound_total=("Amount Paid USD", "sum"),
        unique_outbound_counterparties=("To Account", "nunique"),
    )
    inbound = transactions.groupby("To Account").agg(
        inbound_txn_count=("From Account", "size"),
        inbound_total=("Amount Received USD", "sum"),
        unique_inbound_counterparties=("From Account", "nunique"),
    )
    features = inbound.join(outbound, how="outer").fillna(0)
    count_columns = [
        "inbound_txn_count",
        "outbound_txn_count",
        "unique_inbound_counterparties",
        "unique_outbound_counterparties",
    ]
    features[count_columns] = features[count_columns].astype("int64")
    features["total_txn_count"] = (
        features["inbound_txn_count"] + features["outbound_txn_count"]
    )
    features["unique_counterparty_degree"] = (
        features["unique_inbound_counterparties"]
        + features["unique_outbound_counterparties"]
    )
    features.index.name = "account_id"
    return features.reset_index()


def plot_daily_activity(transactions: pd.DataFrame, output_dir: Path) -> None:
    daily = (
        transactions.assign(date=transactions["Timestamp"].dt.floor("D"))
        .groupby("date")
        .agg(transactions=("Timestamp", "size"), laundering_transactions=("Is Laundering", "sum"))
        .reset_index()
    )
    daily.to_csv(output_dir / "daily_activity.csv", index=False)

    fig, left = plt.subplots(figsize=(10, 5))
    left.plot(daily["date"], daily["transactions"], marker="o", label="All transactions")
    left.set_ylabel("Transactions")
    left.set_xlabel("Date")
    left.tick_params(axis="x", rotation=45)
    right = left.twinx()
    right.plot(
        daily["date"],
        daily["laundering_transactions"],
        color="#c43c39",
        marker="o",
        label="Laundering transactions",
    )
    right.set_ylabel("Laundering transactions")
    left.set_title("HI-Small daily transaction activity")
    fig.tight_layout()
    fig.savefig(output_dir / "daily_activity.png", dpi=180)
    plt.close(fig)


def plot_daily_laundering_share(transactions: pd.DataFrame, output_dir: Path) -> None:
    """Single-line alternative to plot_daily_activity: laundering share (%)
    of all transactions per day, with the modeling cutoff marked. Avoids the
    dual-axis readability problem of the two-line version.
    """
    daily = (
        transactions.assign(date=transactions["Timestamp"].dt.floor("D"))
        .groupby("date")
        .agg(transactions=("Timestamp", "size"), laundering_transactions=("Is Laundering", "sum"))
        .reset_index()
    )
    daily["laundering_share_pct"] = (
        daily["laundering_transactions"] / daily["transactions"] * 100
    )
    daily.to_csv(output_dir / "daily_activity (share).csv", index=False)

    # Plot by day-of-month so the cutoff can sit *between* the last kept day
    # and the first excluded day, instead of on a date tick.
    day = daily["date"].dt.day
    cutoff_day = MODELING_CUTOFF.day + 0.5
    kept = day <= MODELING_CUTOFF.day
    fig, axis = plt.subplots(figsize=(11, 5.5))
    axis.axvspan(cutoff_day, day.max() + 0.5, color="#cccccc", alpha=0.45, lw=0)
    axis.axvline(cutoff_day, color="#555555", linestyle="--", linewidth=1.5)
    axis.plot(day, daily["laundering_share_pct"], marker="o", color="#e45756", linewidth=2)
    top = daily["laundering_share_pct"].max() * 1.12
    axis.set_ylim(-2, top)
    axis.text(cutoff_day + 0.2, top * 0.97, "ช่วงที่ตัดออก (หลัง 10 ก.ย.)",
              fontsize=14, fontweight="bold", color="#444444", va="top")
    axis.text(cutoff_day - 0.2, top * 0.97, "ช่วงที่ใช้ (1–10 ก.ย.)",
              fontsize=14, fontweight="bold", color="#444444", va="top", ha="right")
    axis.text(5.5, daily.loc[kept, "laundering_share_pct"].max() + 6, "ต่ำกว่า 1%",
              fontsize=15, fontweight="bold", color="#e45756", ha="center")
    after = daily.loc[~kept, "laundering_share_pct"]
    axis.text(day[~kept].mean(), after.min() - 9,
              f"{np.floor(after.min()):.0f}–{np.ceil(after.max()):.0f}%",
              fontsize=15, fontweight="bold", color="#e45756", ha="center")
    axis.set_xticks(day)
    axis.set_xlim(day.min() - 0.5, day.max() + 0.5)
    axis.set_xlabel("วันที่ (กันยายน 2022)", fontsize=13)
    axis.set_ylabel("% ธุรกรรมฟอกเงินในวันนั้น", fontsize=13)
    axis.tick_params(labelsize=12)
    axis.set_title("สัดส่วนธุรกรรมฟอกเงินรายวัน", fontsize=16)
    fig.tight_layout()
    fig.savefig(output_dir / "daily_activity (share).png", dpi=180)
    plt.close(fig)


def plot_amount_distribution(transactions: pd.DataFrame, output_dir: Path) -> None:
    # Amounts are converted to USD first: raw amounts mix 15 currencies.
    sample = transactions["Amount Paid USD"].dropna()
    if len(sample) > 200_000:
        sample = sample.sample(200_000, random_state=42)
    positive = sample[sample > 0]

    fig, axis = plt.subplots(figsize=(8, 5))
    axis.hist(np.log10(positive), bins=60, color="#4c78a8", alpha=0.85)
    axis.set_xlabel("log10(amount paid, USD)")
    axis.set_ylabel("Sampled transactions")
    axis.set_title("Transaction amount distribution (deterministic sample)")
    fig.tight_layout()
    fig.savefig(output_dir / "amount_distribution.png", dpi=180)
    plt.close(fig)


def plot_account_distributions(
    labeled_features: pd.DataFrame, output_dir: Path
) -> None:
    eligible = labeled_features.loc[
        labeled_features["label_status"].isin(["positive", "negative_unknown"])
    ].copy()
    groups = [
        (0.0, "ไม่พบความเกี่ยวข้อง", "#4c78a8"),
        (1.0, "บัญชีต้องสงสัย", "#e45756"),
    ]
    panels = [
        ("total_txn_count", "จำนวนธุรกรรมต่อบัญชี", "จำนวนธุรกรรม (เข้า + ออก, log scale)"),
        ("unique_counterparty_degree", "จำนวนคู่ค้าต่อบัญชี", "จำนวนคู่ค้าที่ไม่ซ้ำกัน (เข้า + ออก, log scale)"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
    for axis, (column, title, xlabel) in zip(axes, panels):
        upper = eligible[column].quantile(0.999)
        bins = np.logspace(0, np.log10(max(upper, 10)), 40)
        for row, (value, name, color) in enumerate(groups):
            subset = eligible.loc[eligible["proxy_intermediary_label"].eq(value), column]
            median = subset.median()
            # Percent-of-group weights, not density: with log-spaced bins,
            # density divides by raw bin width and visually shrinks the
            # high-activity bins where proxy positives concentrate.
            axis.hist(
                subset.clip(upper=upper),
                bins=bins,
                weights=np.full(len(subset), 100 / len(subset)),
                alpha=0.5,
                color=color,
                label=f"{name} ({len(subset):,} บัญชี)",
            )
            axis.axvline(median, color=color, linestyle="--", linewidth=2)
            # Lower-median label sits left of its line, higher-median label right,
            # so the two never collide when the medians are close.
            axis.text(
                median / 1.08 if row == 0 else median * 1.08,
                0.95 - 0.09 * row,
                f"มัธยฐาน {median:,.0f}",
                transform=axis.get_xaxis_transform(),
                color=color,
                fontsize=12,
                fontweight="bold",
                va="top",
                ha="right" if row == 0 else "left",
            )
        axis.set_xscale("log")
        axis.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        axis.set_title(title, fontsize=13)
        axis.set_xlabel(xlabel)
        axis.set_ylabel("% ของบัญชีในกลุ่ม")
        axis.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(output_dir / "account_activity_by_label.png", dpi=180)
    plt.close(fig)


def save_label_comparisons(
    transactions: pd.DataFrame,
    labels: pd.DataFrame,
    labeled_features: pd.DataFrame,
    output_dir: Path,
) -> None:
    eligible = labeled_features.loc[
        labeled_features["label_status"].isin(["positive", "negative_unknown"])
    ].copy()
    feature_columns = [
        "inbound_txn_count",
        "outbound_txn_count",
        "inbound_total",
        "outbound_total",
        "unique_inbound_counterparties",
        "unique_outbound_counterparties",
        "total_txn_count",
        "unique_counterparty_degree",
    ]
    comparison = eligible.groupby("label_status")[feature_columns].agg(
        ["median", "mean", "max"]
    )
    comparison.to_csv(output_dir / "account_feature_comparison.csv")

    positive_typologies = (
        labels.loc[labels["label_status"].eq("positive"), "qualifying_typologies"]
        .str.split("|")
        .explode()
        .value_counts()
        .rename_axis("typology")
        .reset_index(name="positive_accounts")
    )
    positive_typologies.to_csv(output_dir / "positive_accounts_by_typology.csv", index=False)

    fig, axis = plt.subplots(figsize=(9, 5))
    ordered = positive_typologies.sort_values("positive_accounts")
    bars = axis.barh(ordered["typology"], ordered["positive_accounts"], color="#e45756")
    axis.bar_label(bars, padding=4)
    axis.set_xlabel("จำนวนบัญชีต้องสงสัย (หนึ่งบัญชีอาจอยู่ได้หลาย typology)")
    axis.set_title("บัญชีต้องสงสัย แยกตาม typology")
    fig.tight_layout()
    fig.savefig(output_dir / "positive_accounts_by_typology.png", dpi=180)
    plt.close(fig)

    account_days = pd.concat(
        [
            transactions[["Timestamp", "From Account"]].rename(columns={"From Account": "account_id"}),
            transactions[["Timestamp", "To Account"]].rename(columns={"To Account": "account_id"}),
        ],
        ignore_index=True,
    )
    account_days["date"] = account_days["Timestamp"].dt.floor("D")
    account_days = account_days[["date", "account_id"]].drop_duplicates()
    account_days = account_days.merge(
        labels[["account_id", "proxy_intermediary_label", "label_status"]],
        on="account_id",
        how="left",
    )
    active = account_days.loc[
        account_days["label_status"].isin(["positive", "negative_unknown"])
    ]
    daily_prevalence = (
        active.groupby("date")
        .agg(
            labeled_active_accounts=("account_id", "nunique"),
            active_proxy_positives=("proxy_intermediary_label", "sum"),
        )
        .reset_index()
    )
    daily_prevalence["active_proxy_positive_prevalence"] = (
        daily_prevalence["active_proxy_positives"]
        / daily_prevalence["labeled_active_accounts"]
    )
    daily_prevalence.to_csv(output_dir / "daily_active_account_prevalence.csv", index=False)

    fig, axis = plt.subplots(figsize=(10, 5))
    axis.plot(
        daily_prevalence["date"],
        daily_prevalence["active_proxy_positive_prevalence"] * 100,
        marker="o",
        color="#e45756",
    )
    axis.set_ylabel("Active proxy-positive prevalence (%)")
    axis.set_xlabel("Date")
    axis.tick_params(axis="x", rotation=45)
    axis.set_title("Proxy-positive prevalence among active labeled accounts")
    fig.tight_layout()
    fig.savefig(output_dir / "daily_active_account_prevalence.png", dpi=180)
    plt.close(fig)


def _review_sample(attempts: list[LaunderingAttempt]) -> list[tuple[int, LaunderingAttempt]]:
    grouped: dict[str, list[tuple[int, LaunderingAttempt]]] = defaultdict(list)
    for attempt_id, attempt in enumerate(attempts):
        grouped[attempt.typology.upper()].append((attempt_id, attempt))

    selected: list[tuple[int, LaunderingAttempt]] = []
    for typology in sorted(grouped):
        target = HUMAN_AUDIT_SAMPLES_PER_TYPOLOGY
        candidates = sorted(
            grouped[typology], key=lambda item: (item[1].n_transactions, item[0])
        )
        if len(candidates) < target:
            raise ValueError(
                f"Need at least {target} {typology} attempts for the human audit; "
                f"found {len(candidates)}"
            )
        # Select across the attempt-size distribution instead of auditing only
        # the easiest/smallest patterns. Include both distribution endpoints.
        positions = np.linspace(0, len(candidates) - 1, target)
        selected.extend(candidates[int(round(position))] for position in positions)
    return sorted(selected, key=lambda item: (item[1].typology, item[0]))


def _render_attempt(
    attempt_id: int,
    attempt: LaunderingAttempt,
    suggested_positive: set[str],
    output_path: Path,
) -> None:
    graph = nx.DiGraph()
    for source, destination in attempt.transactions[
        ["From Account", "To Account"]
    ].itertuples(index=False, name=None):
        graph.add_edge(source, destination)

    figure, axis = plt.subplots(figsize=(10, 7))
    positions = nx.spring_layout(graph, seed=42)
    colors = ["#e45756" if node in suggested_positive else "#f2b134" for node in graph]
    labels = {node: str(node)[-8:] for node in graph}
    nx.draw_networkx(
        graph,
        positions,
        labels=labels,
        node_color=colors,
        node_size=650,
        font_size=6,
        arrows=True,
        arrowsize=13,
        width=1.0,
        alpha=0.9,
        ax=axis,
    )
    axis.set_title(
        f"Audit attempt {attempt_id}: {attempt.typology} "
        f"({attempt.n_transactions} transactions)\n"
        "Red = Option-B intermediary for this attempt"
    )
    axis.axis("off")
    figure.tight_layout()
    figure.savefig(output_path, dpi=180)
    plt.close(figure)


def prepare_human_audit(
    attempts: list[LaunderingAttempt], output_dir: Path
) -> None:
    # Never overwrite a review pack a human has already signed: regenerating it
    # would blank the reviewer fields and replace the diagrams they reviewed.
    audit_csv = output_dir.parent / "human_audit_sample.csv"
    if audit_csv.exists():
        existing = pd.read_csv(audit_csv, dtype=str)
        if existing.get("reviewer_name", pd.Series(dtype=str)).fillna("").str.strip().ne("").any():
            print(f"Skipping human-audit pack: {audit_csv} already contains signed reviews.")
            return

    qualifying_by_account, _ = _qualifying_accounts(attempts, cutoff=None)
    qualifying_by_attempt: dict[int, set[str]] = defaultdict(set)
    for account, attempt_ids in qualifying_by_account.items():
        for attempt_id in attempt_ids:
            qualifying_by_attempt[attempt_id].add(account)

    audit_dir = output_dir / "human_audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    # Keep the generated review pack exact when its sampling design changes.
    for previous_diagram in audit_dir.glob("audit_*.png"):
        previous_diagram.unlink()
    records = []
    for sequence, (attempt_id, attempt) in enumerate(_review_sample(attempts), start=1):
        suggested = qualifying_by_attempt.get(attempt_id, set())
        filename = f"audit_{sequence:02d}_{attempt.typology.lower()}_{attempt_id}.png"
        _render_attempt(attempt_id, attempt, suggested, audit_dir / filename)
        records.append(
            {
                "sample_number": sequence,
                "attempt_id": attempt_id,
                "typology": attempt.typology,
                "transaction_count": attempt.n_transactions,
                "account_count": len(attempt.accounts),
                "option_b_intermediary_accounts": "|".join(sorted(suggested)),
                "diagram": f"reports/figures/human_audit/{filename}",
                "reviewer_agrees_yes_no": "",
                "reviewer_corrected_intermediaries": "",
                "reviewer_name": "",
                "review_date": "",
                "notes": "",
            }
        )
    pd.DataFrame(records).to_csv(audit_csv, index=False)


def write_run_summary(
    transactions: pd.DataFrame,
    labels: pd.DataFrame,
    attempts: list[LaunderingAttempt],
    output_dir: Path,
) -> None:
    status_counts = labels["label_status"].value_counts()
    summary = pd.DataFrame(
        [
            {"metric": "transaction_rows", "value": len(transactions)},
            {"metric": "accounts", "value": len(labels)},
            {"metric": "start_timestamp", "value": transactions["Timestamp"].min()},
            {"metric": "end_timestamp", "value": transactions["Timestamp"].max()},
            {"metric": "laundering_transactions", "value": int(transactions["Is Laundering"].sum())},
            {"metric": "laundering_attempts", "value": len(attempts)},
            *[
                {"metric": f"label_status_{status}", "value": int(count)}
                for status, count in status_counts.items()
            ],
        ]
    )
    summary.to_csv(output_dir / "eda_summary.csv", index=False)


def save_qualification_timeline(
    attempts: list[LaunderingAttempt], output_dir: Path
) -> None:
    events = qualifying_events(attempts)
    events["date"] = events["qualified_at"].dt.floor("D")
    daily = (
        events.groupby("date")
        .agg(
            qualification_events=("account_id", "size"),
            unique_proxy_positive_accounts=("account_id", "nunique"),
        )
        .reset_index()
    )
    daily.to_csv(output_dir / "daily_label_qualifications.csv", index=False)

    figure, axis = plt.subplots(figsize=(10, 5))
    axis.bar(daily["date"], daily["unique_proxy_positive_accounts"], color="#e45756")
    axis.set_xlabel("Qualification date")
    axis.set_ylabel("Unique proxy-positive accounts")
    axis.tick_params(axis="x", rotation=45)
    axis.set_title("Option-B intermediary qualifications by date")
    figure.tight_layout()
    figure.savefig(output_dir / "daily_label_qualifications.png", dpi=180)
    plt.close(figure)


def run_eda(
    transactions_path: Path,
    patterns_path: Path,
    labels_path: Path,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    transactions = load_transactions(transactions_path)
    transactions = add_usd_amounts(
        transactions, usd_rates(transactions, until=MODELING_CUTOFF)
    )
    labels = pd.read_csv(labels_path, dtype={"account_id": str})
    attempts = parse_patterns(str(patterns_path))

    save_data_quality(transactions, output_dir)
    features = account_features(transactions)
    labeled_features = features.merge(
        labels[["account_id", "proxy_intermediary_label", "label_status"]],
        on="account_id",
        how="left",
    )
    write_run_summary(transactions, labels, attempts, output_dir)
    save_qualification_timeline(attempts, output_dir)
    plot_daily_activity(transactions, output_dir)
    plot_daily_laundering_share(transactions, output_dir)
    plot_amount_distribution(transactions, output_dir)
    plot_account_distributions(labeled_features, output_dir)
    save_label_comparisons(transactions, labels, labeled_features, output_dir)
    prepare_human_audit(attempts, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Week-2 EDA artifacts")
    parser.add_argument("--transactions", type=Path, required=True)
    parser.add_argument("--patterns", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("reports/figures"))
    args = parser.parse_args()
    run_eda(args.transactions, args.patterns, args.labels, args.output_dir)


if __name__ == "__main__":
    main()
