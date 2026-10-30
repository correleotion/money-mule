"""AML Investigation Prioritization System dashboard (Streamlit).

Panels: alert queue, account profile, network explorer, transaction
timeline, portfolio monitoring, limitations disclaimer.
See PLAN.md Section 13 and CONCEPT.md Section 19.

Run from repo root: streamlit run app/streamlit_app.py
Shows the validation snapshot only (the test split is never loaded). Scores come from the
frozen final model (E3 Random Forest + SMOTE 2,250); proxy labels are shown for evaluation only.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from app.ui import page_style, notice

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


@st.cache_data(show_spinner="กำลังสร้าง Knowledge Graph จากข้อมูลช่วงสังเกต...")
def knowledge_graph_data(account, limit):
    """Return typed ownership, bank and observed transfer relationships for display."""
    from src.visualization import dashboard_data as data
    from src.visualization.knowledge_graph import build_knowledge_graph, graph_html
    transactions, rates = transactions_data()
    graph, focal = data.ego_graph(transactions, account, data.load_snapshot("validation"), rates)
    owners = pd.read_csv(Path(__file__).resolve().parents[1] / "data/raw/HI-Small_accounts.csv", dtype=str)
    kg = build_knowledge_graph(graph, focal, owners, limit)
    relations = []
    for a, b, attrs in kg.edges(data=True):
        relations.append({"source": " / ".join(a), "target": " / ".join(b), **attrs})
    return graph_html(kg), kg.graph, pd.DataFrame(relations)


def main():
    from src.visualization import dashboard_data as data
    st.set_page_config(page_title="AML Investigation Prioritization System", layout="wide")
    page_style()
    st.title("คิวตรวจสอบบัญชี")
    st.caption("AML Investigation Prioritization System · HI-Small")
    notice(DISCLAIMER)
    queue = queue_data()
    snapshot = data.load_snapshot("validation")
    st.caption(f"Validation snapshot: observation {snapshot['observation_start'][:10]} to "
               f"{snapshot['observation_end'][:10]}; model: E3 Random Forest + SMOTE 2,250.")
    st.sidebar.title("พื้นที่ทำงาน")
    section = st.sidebar.radio("ไปยัง", ["คิวตรวจสอบ", "รายละเอียดบัญชี", "เครือข่ายบัญชี",
                                            "รายการธุรกรรม", "ภาพรวม", "ข้อจำกัด"])
    st.sidebar.caption("เริ่มจากคิวตรวจสอบ แล้วเลือกบัญชีเพื่อดูหลักฐาน")
    if section != "เครือข่ายบัญชี":
        cards = st.columns(3)
        cards[0].metric("บัญชีในชุดประเมิน", f"{len(queue):,}")
        cards[1].metric("บัญชีรอตรวจในคิวแรก", "100")
        cards[2].metric("Proxy positive ใน 100 อันดับแรก", str(int(queue.head(100).label.sum())))

    if section == "คิวตรวจสอบ":
        st.subheader("เลือกจำนวนบัญชีที่ต้องการตรวจ")
        k = st.slider("จำนวนบัญชีในคิว", 10, 1000, 100, step=10)
        top = queue.head(k)[["rank", "account_id", "score", "label"] + PROFILE_COLUMNS[:5]]
        st.dataframe(top.rename(columns={"rank": "อันดับ", "account_id": "รหัสบัญชี",
                                             "score": "คะแนนจัดลำดับ", "label": "Proxy label (ประเมินเท่านั้น)",
                                             "inbound_txn_count": "รายการเข้า", "outbound_txn_count": "รายการออก",
                                             "inbound_total": "ยอดเข้า (USD)", "outbound_total": "ยอดออก (USD)",
                                             "unique_all_counterparties": "จำนวนคู่ธุรกรรม"}),
                     hide_index=True, width="stretch")
        st.download_button("ดาวน์โหลดคิว CSV", top.to_csv(index=False).encode(), "review_queue.csv", "text/csv")
        found = int(queue.head(k).label.sum())
        st.metric(f"Proxy positives in top {k}", f"{found} of {int(queue.label.sum())}")

    search = st.sidebar.text_input("ค้นหารหัสบัญชี", placeholder="พิมพ์รหัสทั้งหมดหรือบางส่วน")
    candidates = queue.loc[queue.account_id.str.contains(search.strip(), regex=False), "account_id"].head(100)
    account = st.sidebar.selectbox("เลือกบัญชี (100 อันดับแรกที่ตรงคำค้น)", candidates.tolist())
    match = queue.loc[queue.account_id == account]

    if section == "รายละเอียดบัญชี":
        st.subheader(f"บัญชี {account}")
        if match.empty:
            st.info("Account is not in the validation snapshot.")
        else:
            row = match.iloc[0]
            st.metric("Risk rank", f"{int(row['rank']):,} of {len(queue):,}")
            st.write(f"Score {row.score:.4f}; top {100 * (1 - row.percentile):.2f}% of accounts. "
                     f"Proxy label (evaluation only): {int(row.label)}")
            st.dataframe(row[PROFILE_COLUMNS].to_frame("value"))
            if st.button("ดูเหตุผลประกอบคะแนน (SHAP)"):
                model, columns, idx = model_data()
                st.dataframe(data.explain_account(model, columns, idx, account))
                st.caption("Positive contribution = pushes the score up. Describes the model, not causes.")

    if section == "เครือข่ายบัญชี":
        st.subheader("Knowledge Graph · เจ้าของ — บัญชี — ธนาคาร")
        st.write("ม่วง: Entity เจ้าของบัญชี · น้ำเงิน: Account · เขียว: Bank · ส้ม: การโอนเงิน")
        st.caption("OWNS = เป็นเจ้าของ · HELD_AT = เปิดบัญชีที่ธนาคาร · TRANSFERRED_TO = โอนไปยังบัญชี")
        if match.empty:
            st.info("ไม่พบบัญชีที่ตรงคำค้น กรุณาเลือกบัญชีจากเมนูด้านซ้าย")
        else:
            limit = st.slider("จำนวนบัญชีสูงสุดในกราฟ (รวมบัญชีที่เลือก)", 3, 30, 8)
            html, coverage, relations = knowledge_graph_data(account, limit)
            st.caption(f"ช่วงสังเกต {coverage['observation_start']} ถึง {coverage['observation_end']} · "
                       f"แสดง {coverage['displayed_accounts']} จาก {coverage['available_accounts']} บัญชีในเครือข่ายตรง")
            if coverage['omitted_accounts']:
                st.info(f"ซ่อน {coverage['omitted_accounts']} บัญชี โดยเลือกคู่ธุรกรรมที่มียอดโอนรวมเข้า–ออก USD สูงสุดก่อน ไม่ใช่ลำดับความเสี่ยง")
            st.iframe(html, height=730)
            st.caption("สีแสดงชนิดโหนด ไม่ใช่ระดับความเสี่ยง · ยอดบนเส้นเป็น sender-paid USD ด้วยอัตราแลกเปลี่ยนที่ตรึงจาก Train · "
                       "แสดงหนึ่งทอดและเส้นโอนระหว่างบัญชีที่แสดงเท่านั้น ไม่รวมธุรกรรมโอนให้ตัวเอง · "
                       "Ownership มาจากข้อมูลสังเคราะห์ที่ไม่มีเวลา และแสดงเฉพาะบัญชีที่พบในช่วงสังเกต")
            with st.expander("ตารางความสัมพันธ์และดาวน์โหลด"):
                st.dataframe(relations, hide_index=True, width="stretch")
                st.download_button("ดาวน์โหลดความสัมพันธ์ CSV", relations.to_csv(index=False).encode(), "knowledge_graph.csv", "text/csv")
                st.download_button("ดาวน์โหลด KG แบบ HTML", html.encode(), "knowledge_graph.html", "text/html")

    if section == "รายการธุรกรรม":
        if st.button("แสดงรายการธุรกรรมในช่วงสังเกต") and not match.empty:
            transactions, _ = transactions_data()
            window = data.account_window(transactions, account, snapshot)
            st.dataframe(window.drop(columns=["Payment Format"]).assign(
                direction=lambda d: d["From Account"].eq(account).map({True: "out", False: "in"})))
            if len(window):
                st.bar_chart(window.assign(day=window.Timestamp.dt.date).groupby("day")["Amount Paid"].sum())

    if section == "ภาพรวม":
        st.dataframe(data.capacity_curve(queue))
        st.bar_chart(queue.score.clip(upper=queue.score.quantile(.999)).pipe(
            lambda s: pd.cut(s, 30).value_counts().sort_index().rename(lambda i: str(i.right))))
        st.caption("Validation only. Production monitoring would track score drift and the review hit rate over time.")

    if section == "ข้อจำกัด":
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
