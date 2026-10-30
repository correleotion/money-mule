"""Read-only Large experiment results; never loads raw transactions or fits models."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ui import page_style, notice
DISCLAIMER = ('Research prototype using synthetic data and proxy labels. A high score indicates '
              'similarity to simulated suspicious intermediary behavior; it does not establish '
              'that an account or person is a money mule or has committed wrongdoing. Human review is required.')
OLD = ROOT / 'data/processed/hi_large_experiment'
CALENDAR = ROOT / 'data/processed/hi_large_calendar'


def read_csv(directory, name):
    path = directory / name
    return pd.read_csv(path, dtype={'account_id': str}) if path.exists() else pd.DataFrame()


def score_queue(path, score_name, k):
    with np.load(path, allow_pickle=False) as values:
        scores = values[score_name]
        ids = values['account_ids']
        labels = values['y']
    order = np.argsort(-scores, kind='stable')[:k]
    table = pd.DataFrame({'account_id': ids[order], 'score': scores[order],
                          'proxy_positive': labels[order]})
    table.index = np.arange(1, len(table) + 1)
    return table


def main():
    st.set_page_config(page_title='HI-Large experiment review', layout='wide')
    page_style()
    st.title('ผลการทดลอง HI-Large')
    st.caption('เปรียบเทียบผล · ตรวจสอบบัญชี · ทบทวนหลักฐาน')
    notice(DISCLAIMER)
    st.sidebar.title('ชุดการทดลอง')
    selected = st.sidebar.radio('เลือกผลที่ต้องการดู', ['Calendar · four training snapshots', 'August validation · completed'])
    directory = OLD if selected.startswith('August') else CALENDAR
    st.caption('E3 Random Forest · SMOTE 2,250 · seeds 42 / 43 / 44 · validation only; reserved test untouched')
    if directory == CALENDAR and not (directory / 'metadata.json').exists():
        directory = ROOT / 'reports/hi_large_calendar_evidence'
    if not (directory / 'metadata.json').exists():
        st.info('ยังไม่มีไฟล์ผลของชุดนี้ในเครื่อง กรุณาเลือกชุดอื่นหรือนำเข้าชุดผลลัพธ์ตาม README')
        protocol = ROOT / 'reports/hi_large_calendar_protocol.md'
        if protocol.exists():
            st.markdown(protocol.read_text())
        return
    metadata = json.loads((directory / 'metadata.json').read_text())
    with st.expander('ช่วงเวลาข้อมูลและรายละเอียดการทดลอง'):
        st.json(metadata.get('config', {}).get('snapshots', {}), expanded=False)
    metrics = read_csv(directory, 'validation_metrics.csv')
    best = metrics.loc[metrics.model.str.contains('mean')].iloc[-1]
    cards = st.columns(4)
    cards[0].metric('บัญชีในชุด Validation', f"{int(best['rows']):,}")
    cards[1].metric('Proxy positive ทั้งหมด', str(int(best.positives)))
    cards[2].metric('Proxy positive ใน Top 100', f"{best.hits_at_100:g}")
    cards[3].metric('Average precision (AP)', f"{best.pr_auc_ap:.4f}")
    st.caption('AP ใช้เปรียบเทียบคุณภาพการจัดอันดับ ส่วน Top 100 แสดงผลตามกำลังตรวจ 100 บัญชี')
    tabs = st.tabs(['ภาพรวมผล', 'คิวบัญชี', 'ข้อผิดพลาดและข้อมูลที่ตัดออก', 'ผลตรวจโดยคน · 40 เคส', 'ดาวน์โหลด'])
    with tabs[0]:
        means = metrics.loc[metrics.model.str.contains('mean')].copy()
        if len(means) > 1:
            st.subheader('เปรียบเทียบโมเดล · คะแนนเฉลี่ย 3 seeds')
            st.bar_chart(means.set_index('model')[['pr_auc_ap']], horizontal=True)
        st.caption('ดูผลแยก seed และช่วงความไม่แน่นอนในตารางด้านล่าง')
        st.subheader('Validation comparison')
        columns = [c for c in ['model', 'seed', 'rows', 'positives', 'pr_auc_ap', 'hits_at_25', 'hits_at_50', 'hits_at_100', 'recall_at_100'] if c in metrics]
        st.dataframe(metrics[columns], hide_index=True, width='stretch')
        chart = metrics.assign(series=metrics.model + ' / ' + metrics.seed.astype(str))
        st.bar_chart(chart.set_index('series')[['pr_auc_ap']], horizontal=True)
        st.caption('AP = average precision. Top-K metrics account for tied scores. Random rows are means across 200 rankings.')
        for name, title in [('bootstrap_vs_ruleB.csv', 'Paired bootstrap: model − Rule B'), ('bootstrap_comparison.csv', 'Paired bootstrap: four snapshots − one'), ('seed_stability.csv', 'Seed stability'), ('label_shuffle_metrics.csv', 'Label-shuffle sanity check')]:
            frame = read_csv(directory, name)
            if not frame.empty:
                st.subheader(title)
                st.dataframe(frame, hide_index=True, width='stretch')
        st.info('August: every model finds 0 of 33 proxy positives in Top 100; the AP improvement CI crosses zero. This does not meet an improvement claim. See the signed audit checklist in the audit tab.' if directory == OLD else 'Interpret the calendar comparison using its paired confidence interval and all three seeds. A label-shuffle check does not prove absence of leakage.')
    with tabs[1]:
        path = directory / 'validation_scores.npz'
        if not path.exists():
            st.info('มีผลสรุปการทดลองแล้ว แต่ยังไม่มีไฟล์คะแนนรายบัญชีบนเครื่องนี้ จึงยังแสดงคิวไม่ได้')
        if path.exists():
            with np.load(path, allow_pickle=False) as values:
                names = [name for name in values.files if name not in ['account_ids', 'y', 'counts']]
            model = st.selectbox('Score', names, index=names.index('seed_mean') if 'seed_mean' in names else 0)
            k = st.slider('Review queue K', 25, 1000, 100, 25)
            st.dataframe(score_queue(path, model, k), width='stretch')
            st.caption('Queue ties use file order for display only; a tied boundary is not a unique ranking. Scores are not calibrated real-world probabilities.')
    with tabs[2]:
        for name, title in [('six_lowest_activity_missed_positives.csv', 'Six lowest-activity misses (descriptive; not the previously claimed six sparse cases)'), ('sparse_missed_seed_mean.csv', 'Sparse misses: at most four external transactions'), ('population_summary.csv', 'Population coverage'), ('excluded_high_flow_accounts.csv', 'Excluded high-flow candidates'), ('positive_seed_mean_ranks.csv', 'All proxy positives and rank ranges')]:
            frame = read_csv(directory, name)
            if not frame.empty:
                st.subheader(title)
                st.dataframe(frame, hide_index=True, width='stretch')
        if directory == OLD:
            st.write('16,496 globally ambiguous account numbers occur at multiple banks. 63 ever qualify under Option B; zero positives are lost on the August train/validation label days. Combined flows flag candidates for review, not confirmed bank-specific accounts.')
    with tabs[3]:
        audit = OLD / 'human_audit'
        signed = ROOT / 'reports/hi_large_human_audit_sample.csv'
        checklist = signed if signed.exists() else audit / 'human_audit_sample.csv'
        samples = read_csv(checklist.parent, checklist.name)
        if samples.empty:
            st.info('Audit checklist unavailable; unpack the review ZIP or restore the signed checklist.')
        else:
            st.write('40 attempts · 5 per typology · signed reviewer checklist.' if signed.exists()
                     else '40 attempts · 5 per typology · original review-pack checklist; inspect reviewer fields for sign-off.')
            typology = st.selectbox('Typology', sorted(samples.typology.unique()))
            subset = samples.loc[samples.typology.eq(typology)]
            attempt = st.selectbox('Attempt ID', subset.attempt_id.tolist())
            row = subset.loc[subset.attempt_id.eq(attempt)].iloc[0]
            if (audit / row.diagram).exists():
                st.image(str(audit / row.diagram), caption=f'{typology} · attempt {attempt}')
            else:
                st.info('Unpack the review ZIP to view the corresponding audit diagram.')
            st.dataframe(subset, hide_index=True, width='stretch')
            st.download_button('Download audit CSV', checklist.read_bytes(), checklist.name, 'text/csv')
    with tabs[4]:
        st.write('Small artifacts only: scores, metrics, evidence and audit diagrams. No full raw dataset.')
        names = ['hi_large_review_pack.zip', 'human_audit_pack.zip', 'validation_metrics.csv', 'validation_scores.npz', 'bootstrap_vs_ruleB.csv', 'bootstrap_comparison.csv', 'label_shuffle_metrics.csv', 'positive_error_analysis.csv']
        for name in names:
            path = directory / name
            if path.exists():
                st.download_button(name, path.read_bytes(), name, key=f'download_{name}')
        report = directory / 'README.md'
        if report.exists():
            with st.expander('Full report'):
                st.markdown(report.read_text())


if __name__ == '__main__':
    main()
