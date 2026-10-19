"""AML Investigation Prioritization System dashboard (Streamlit).

Panels: alert queue, account profile, network explorer, transaction
timeline, portfolio monitoring, limitations disclaimer.
See PLAN.md Section 13 and CONCEPT.md Section 19.

Run from repo root: streamlit run app/streamlit_app.py
Shows the validation snapshot only (the test split is never loaded). Scores come from the
frozen final model (E3 Random Forest + SMOTE 2,250); proxy labels are shown for evaluation only.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

DISCLAIMER = (
    "Research prototype using synthetic data and proxy labels. A high "
    "score indicates similarity to simulated suspicious intermediary "
    "behavior; it does not establish that an account or person is a "
    "money mule or has committed wrongdoing. Human review is required."
)

PROFILE_COLUMNS = ["inbound_txn_count", "outbound_txn_count", "inbound_total", "outbound_total",
                   "unique_all_counterparties", "forwarded_within_24h", "txn_per_day",
                   "recent_vs_earlier_window_change", "same_entity_counterparty_share",
                   "cross_bank_counterparty_share", "entity_active_account_count"]


@st.cache_data(show_spinner="Loading validation scores...")
def queue_data():
    from src.visualization.dashboard_data import alert_queue
    return alert_queue()


@st.cache_resource(show_spinner="Loading transactions (first use only)...")
def transactions_data():
    from src.visualization.dashboard_data import frozen_rates, load_transactions
    transactions = load_transactions()
    return transactions, frozen_rates(transactions)


@st.cache_resource(show_spinner="Fitting the final model for explanations (first use only)...")
def model_data():
    from src.visualization.dashboard_data import fit_final_model
    return fit_final_model()


def main():
    from src.visualization import dashboard_data as data
    st.set_page_config(page_title="AML Investigation Prioritization System", layout="wide")
    st.title("AML Investigation Prioritization System")
    st.warning(DISCLAIMER)
    queue = queue_data()
    snapshot = data.load_snapshot("validation")
    st.caption(f"Validation snapshot: observation {snapshot['observation_start'][:10]} to "
               f"{snapshot['observation_end'][:10]}; model: E3 Random Forest + SMOTE 2,250.")
    tabs = st.tabs(["Alert queue", "Account profile", "Network explorer", "Transaction timeline",
                    "Portfolio monitoring", "Limitations"])

    with tabs[0]:
        k = st.slider("Review capacity (top K accounts)", 10, 1000, 100, step=10)
        top = queue.head(k)[["rank", "account_id", "score", "label"] + PROFILE_COLUMNS[:5]]
        st.dataframe(top.rename(columns={"label": "proxy_label (evaluation only)"}), width="stretch")
        found = int(queue.head(k).label.sum())
        st.metric(f"Proxy positives in top {k}", f"{found} of {int(queue.label.sum())}")

    account = st.sidebar.text_input("Account ID", value=str(queue.account_id.iloc[0]))
    match = queue.loc[queue.account_id == account]

    with tabs[1]:
        if match.empty:
            st.info("Account is not in the validation snapshot.")
        else:
            row = match.iloc[0]
            st.metric("Risk rank", f"{int(row['rank']):,} of {len(queue):,}")
            st.write(f"Score {row.score:.4f}; top {100 * (1 - row.percentile):.2f}% of accounts. "
                     f"Proxy label (evaluation only): {int(row.label)}")
            st.dataframe(row[PROFILE_COLUMNS].to_frame("value"))
            if st.button("Explain this score (SHAP)"):
                model, columns, idx = model_data()
                st.dataframe(data.explain_account(model, columns, idx, account))
                st.caption("Positive contribution = pushes the score up. Describes the model, not causes.")

    with tabs[2]:
        if st.button("Draw one-hop network") and not match.empty:
            from src.visualization.network_view import render_ego_graph
            transactions, rates = transactions_data()
            graph, node = data.ego_graph(transactions, account, snapshot, rates)
            if graph.number_of_nodes() > 40:
                st.warning("Large neighborhood; drawing is not filtered and may be hard to read.")
            image = render_ego_graph(graph, node, Path(tempfile.mkdtemp()) / "ego.png")
            st.image(str(image), caption="Dark node = focal account (not risk). Edge labels: transfers, sender-paid USD.")

    with tabs[3]:
        if st.button("Show observation-window transactions") and not match.empty:
            transactions, _ = transactions_data()
            window = data.account_window(transactions, account, snapshot)
            st.dataframe(window.drop(columns=["Payment Format"]).assign(
                direction=lambda d: d["From Account"].eq(account).map({True: "out", False: "in"})))
            if len(window):
                st.bar_chart(window.assign(day=window.Timestamp.dt.date).groupby("day")["Amount Paid"].sum())

    with tabs[4]:
        st.dataframe(data.capacity_curve(queue))
        st.bar_chart(queue.score.clip(upper=queue.score.quantile(.999)).pipe(
            lambda s: pd.cut(s, 30).value_counts().sort_index().rename(lambda i: str(i.right))))
        st.caption("Validation only. Production monitoring would track score drift and the review hit rate over time.")

    with tabs[5]:
        st.markdown(
            "- Synthetic data (IBM AMLworld HI-Small) and **proxy** labels from simulated laundering patterns.\n"
            "- Only 45 train and 52 validation positives; results are noisy (see `reports/tree_baselines.md`).\n"
            "- The final model was scored once on a held-out test split: AP 0.052, 8 of 41 positives in the top 100.\n"
            "- A ranking is a prioritization aid and must not be used for automated decisions about people.\n"
            "- Several features overlap the label definition; E5 checks are in `reports/tree_ablation.md`.")


if __name__ == "__main__":
    main()
else:
    main()
