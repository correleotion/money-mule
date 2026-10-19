"""Verify the saved Large run and build the small review pack, without refitting."""
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd
import yaml
from PIL import Image

from src.evaluation.metrics import ranking_metrics
from src.models.hi_large_experiment import OUT, WORK, bucket


def markdown(table):
    values = [list(table.columns)] + table.astype(str).values.tolist()
    lines = ['| ' + ' | '.join(str(v).replace('|', ', ') for v in row) + ' |' for row in values]
    lines.insert(1, '| ' + ' | '.join('---' for _ in table.columns) + ' |')
    return '\n'.join(lines)


def run():
    config = yaml.safe_load(Path('configs/hi_large_experiment.yml').read_text())
    meta = json.loads((OUT / 'metadata.json').read_text())
    assert meta['config'] == config and not meta['test_evaluated']
    assert meta['raw']['raw_sha256'] == 'd13635e297c64673826217631fb88d635c4f506052e1bde833895eda2a65c3f2'
    metrics = pd.read_csv(OUT / 'validation_metrics.csv')
    mean = pd.read_csv(OUT / 'positive_seed_mean_ranks.csv', dtype={'account_id': str})
    population = pd.read_csv(OUT / 'population_summary.csv')
    with np.load(OUT / 'validation_scores.npz', allow_pickle=False) as source:
        scores = {key: source[key] for key in source.files}
    ids, y = scores['account_ids'], scores['y']
    assert len(np.unique(ids)) == len(ids) and y.sum() == len(mean)
    validation = pd.read_pickle(WORK / 'validation_features.pkl')
    assert validation.account_id.tolist() == ids.tolist()
    np.testing.assert_array_equal(validation.label, y)
    np.testing.assert_allclose(scores['rule_B'], validation.unique_all_counterparties)
    np.testing.assert_allclose(scores['seed_mean'], np.mean([scores[f'seed_{s}'] for s in config['seeds']], axis=0))
    for key, model, seed in [('rule_B', 'rule_B', -1),
                             *[(f'seed_{s}', 'E3_RF_SMOTE2250', s) for s in config['seeds']],
                             ('seed_mean', 'E3_RF_SMOTE2250_seed_mean', -1)]:
        assert np.isfinite(scores[key]).all() and scores[key].shape == y.shape
        actual = ranking_metrics(y, scores[key])
        saved = metrics.loc[metrics.model.eq(model) & metrics.seed.eq(seed)].iloc[0]
        for field in ['pr_auc_ap', 'hits_at_25', 'hits_at_50', 'hits_at_100']:
            np.testing.assert_allclose(actual[field], saved[field], atol=1e-12)
    with np.load(OUT / 'positive_shap.npz', allow_pickle=False) as shap:
        assert shap['account_ids'].tolist() == ids[y == 1].tolist()
        for index, seed in enumerate(shap['seeds']):
            np.testing.assert_allclose(shap['values'][index].sum(axis=1) + shap['expected_values'][index],
                                       scores[f'seed_{seed}'][y == 1], atol=1e-5)

    mean['external_transaction_count'] = mean.inbound_txn_count + mean.outbound_txn_count
    six = mean.loc[mean.outside_top100].sort_values(['external_transaction_count', 'account_id']).head(6).copy()
    six['selection_note'] = 'Six lowest-activity misses in this NEW run; original six IDs were not supplied'
    six.to_csv(OUT / 'six_lowest_activity_missed_positives.csv', index=False)
    rates = pd.read_csv(OUT / 'train_fx_rates.csv', index_col=0).iloc[:, 0]
    snapshot = config['snapshots']['validation']
    checks = []
    assigned = bucket(six.account_id, config['partitions'])
    for part in np.unique(assigned):
        ledger = pd.read_csv(WORK / f'part_{part:02d}.csv.gz', dtype={
            'From Bank': str, 'To Bank': str, 'From Account': str, 'To Account': str})
        ledger.Timestamp = pd.to_datetime(ledger.Timestamp)
        ledger = ledger.loc[ledger.Timestamp.between(snapshot['observation_start'], snapshot['observation_end'])]
        ledger = ledger.loc[ledger['From Account'].ne(ledger['To Account'])]
        for row in six.loc[assigned == part].itertuples():
            incoming, outgoing = ledger.loc[ledger['To Account'].eq(row.account_id)], ledger.loc[ledger['From Account'].eq(row.account_id)]
            values = [len(incoming), len(outgoing),
                      (incoming['Amount Received'] * incoming['Receiving Currency'].map(rates)).sum(),
                      (outgoing['Amount Paid'] * outgoing['Payment Currency'].map(rates)).sum()]
            np.testing.assert_allclose(values, [row.inbound_txn_count, row.outbound_txn_count,
                                                row.inbound_total, row.outbound_total], rtol=1e-9, atol=1e-6)
            checks.append(dict(account_id=row.account_id, inbound_count=values[0], outbound_count=values[1],
                               inbound_total_usd=values[2], outbound_total_usd=values[3], ledger_check_passed=True))
    pd.DataFrame(checks).to_csv(OUT / 'low_activity_ledger_checks.csv', index=False)

    events = pd.read_csv(WORK / 'qualification_events.csv', dtype={'account_id': str}, parse_dates=['qualified_at'])
    ambiguous = set(pd.read_csv(OUT / 'excluded_ambiguous_accounts.csv', dtype=str).account)
    coverage = []
    for name, window in config['snapshots'].items():
        table = pd.read_pickle(WORK / f'{name}_features.pkl')
        kept = set(table.loc[table.label.eq(1), 'account_id'])
        horizon = events.loc[events.qualified_at.between(pd.Timestamp(window['label_start']), pd.Timestamp(window['label_end']))]
        candidates = set(horizon.account_id)
        assert kept <= candidates
        for account in sorted(candidates):
            reason = 'kept' if account in kept else ('ambiguous bank/account number' if account in ambiguous else 'insufficient external inbound/outbound observation')
            coverage.append(dict(snapshot=name, account_id=account, in_model_positive=account in kept,
                                 ambiguous_bank_number=account in ambiguous, reason=reason,
                                 typologies='|'.join(sorted(set(horizon.loc[horizon.account_id.eq(account), 'typology'])))))
    coverage = pd.DataFrame(coverage)
    coverage.to_csv(OUT / 'horizon_qualification_coverage.csv', index=False)
    coverage_table = coverage.groupby(['snapshot', 'reason']).size().rename('accounts').reset_index()
    excluded = pd.read_csv(OUT / 'excluded_snapshot_eligible_accounts.csv', dtype={'account_id': str})
    high = excluded.loc[excluded.high_flow_vs_included_p99].copy()
    high.to_csv(OUT / 'excluded_high_flow_accounts.csv', index=False)
    stability = pd.read_csv(OUT / 'seed_stability.csv')
    ownership = json.loads((OUT / 'ownership_ambiguity_summary.json').read_text())
    audit = pd.read_csv(OUT / 'human_audit/human_audit_sample.csv').fillna('')
    assert len(audit) == 40 and audit.attempt_id.nunique() == 40 and audit.typology.value_counts().eq(5).all()
    assert all((OUT / 'human_audit' / p).exists() for p in audit.diagram)

    compact = metrics[['model', 'seed', 'pr_auc_ap', 'hits_at_100', 'recall_at_100']].copy()
    compact.pr_auc_ap = compact.pr_auc_ap.map(lambda x: f'{x:.9f}')
    small = six[['account_id', 'external_transaction_count', 'score', 'rank_min', 'rank_max', 'qualifying_typologies', 'sparse']].copy()
    small.score = small.score.map(lambda x: f'{x:.8f}')
    threshold = float(np.sort(scores['seed_mean'])[-100])
    seed_metrics = metrics.loc[metrics.model.eq('E3_RF_SMOTE2250')]
    assert len(seed_metrics) == 3 and seed_metrics.hits_at_100.eq(0).all()
    assert len(mean) == 33 and mean['sparse'].sum() == 1
    assert len(list((OUT / 'human_audit').glob('*.png'))) == 40
    for path in (OUT / 'human_audit').glob('*.png'):
        with Image.open(path) as picture:
            picture.verify()
    review_fields = ['reviewer_agrees_yes_no', 'reviewer_corrected_intermediaries', 'reviewer_name', 'review_date', 'notes']
    assert audit[review_fields].eq('').all().all(), 'Update the report wording: human review has started'
    test_summary = next(line.strip() for line in reversed((WORK / 'tests_final.log').read_text().splitlines())
                        if ' passed' in line)
    assert 'failed' not in test_summary and 'error' not in test_summary
    diagnostics_section = ''
    uncertainty_note = 'ไม่ได้คำนวณ bootstrap CI หรืออ้าง gain ที่ยืนยันแล้ว'
    pending = 'human sign-off, bootstrap CI, label-shuffle ของ Large, test evaluation, การฝึกบนปฏิทิน Large ที่ยาวกว่า'
    if (OUT / 'diagnostics_metadata.json').exists():
        diagnostic_meta = json.loads((OUT / 'diagnostics_metadata.json').read_text())
        assert diagnostic_meta['config'] == config and not diagnostic_meta['test_evaluated']
        differences = pd.read_csv(OUT / 'bootstrap_vs_ruleB.csv')
        ap = differences.loc[differences.metric.eq('pr_auc_ap')].iloc[0]
        shuffle = pd.read_csv(OUT / 'label_shuffle_metrics.csv')
        assert len(shuffle) == 6 and shuffle.labels.eq('shuffled').sum() == 5
        control_ap = shuffle.loc[shuffle.labels.eq('shuffled'), 'pr_auc_ap']
        actual_ap = shuffle.loc[shuffle.labels.eq('actual'), 'pr_auc_ap'].iloc[0]
        with np.load(OUT / 'label_shuffle_scores.npz', allow_pickle=False) as shuffled:
            np.testing.assert_array_equal(shuffled['account_ids'], ids)
            np.testing.assert_array_equal(shuffled['y'], y)
            for row in shuffle.loc[shuffle.labels.eq('shuffled')].itertuples():
                checked = ranking_metrics(y, shuffled[f'shuffle_{row.repeat}'])
                np.testing.assert_allclose(checked['pr_auc_ap'], row.pr_auc_ap, atol=1e-12)
                np.testing.assert_allclose(checked['hits_at_100'], row.hits_at_100, atol=1e-12)
        verdict = ('ยังไม่มีหลักฐานยืนยัน AP gain เพราะช่วงคร่อมศูนย์' if ap.lower_95 <= 0 <= ap.upper_95
                   else 'conditional AP difference สูงกว่าศูนย์' if ap.lower_95 > 0
                   else 'conditional AP difference ต่ำกว่าศูนย์')
        uncertainty_note = f'bootstrap 95% CI ของ AP difference เทียบ Rule B: [{ap.lower_95:.9f}, {ap.upper_95:.9f}]; {verdict}'
        diagnostics_section = f'''## 1.1 Bootstrap และ label-shuffle (ทำต่อ 2026-10-20)

500 paired, class-stratified validation-account draws, seed 42; candidate คือคะแนนเฉลี่ยสาม seeds เทียบ Rule B:

{markdown(differences.loc[differences.metric.isin(['pr_auc_ap', 'hits_at_100', 'recall_at_100'])].round(9))}

**Analysis:** {verdict} ช่วงนี้ conditional ต่อโมเดลที่ freeze และจำนวนแต่ละ class ไม่รวม training/selection uncertainty, prevalence uncertainty หรือ time/network dependence Point estimate ยังไม่มี positive ในคิว Top 100; ช่วง hits@100 ที่ [0,0] เป็นผลจาก fixed-score bootstrap ไม่ได้ยืนยันว่า recall ในอนาคตจะเท่ากับศูนย์แน่นอน

{markdown(shuffle[['labels', 'repeat', 'permutation_seed', 'model_seed', 'pr_auc_ap', 'hits_at_100']].round(9))}

สลับเฉพาะ train labels ห้าครั้งด้วย seeds 1001–1005 โดยคง RF/SMOTE seed 42 และจำนวน positives 34 เท่าเดิม; preprocessing fit บน train เท่านั้น, validation labels ไม่สลับ เทียบ actual seed 42 เพื่อให้ตรง protocol ของ Small ค่าจากห้า shuffles เป็น negative-control diagnostic ไม่ใช่ proof ว่าไม่มี leakage หรือ formal significance test

Actual seed-42 AP {actual_ap:.9f} สูงกว่า shuffle {int(control_ap.lt(actual_ap).sum())}/5 รอบ; shuffled AP อยู่ในช่วง {control_ap.min():.9f}–{control_ap.max():.9f} จึงผ่าน sanity check นี้ แต่ยังไม่ยืนยัน gain เหนือ Rule B และไม่แก้ผล 0/33 ที่ Top 100

'''
        pending = 'human sign-off, test evaluation, การฝึกบนปฏิทิน Large ที่ยาวกว่า'
    text = f'''# HI-Large: independent August validation review (2026-10-20)

Reconciliation after team sync: this uses August windows and sparse <=4. The team
September run in reports/hi_large_experiment.md uses 209 validation positives and
sparse <=3 (six cases). The six-case audit cannot be inferred from this different
cohort. Team September results remain intact; their exact sparse audit is pending.
Patterns source matches the team after CRLF/final-newline normalization.

## ข้อสรุป

**Fact:** E3 RF + SMOTE 2,250 พบ 0/33 positives ใน Top 100 ทุก seed (42/43/44) และเมื่อเฉลี่ยคะแนน จึงยังไม่ตอบโจทย์คิวตรวจ 100 บัญชีของหน้าต่างนี้ แม้ AP จะสูงกว่า baseline แบบ point estimate; {uncertainty_note}

**ขอบเขต:** อ่าน transactions ครบ {meta['raw']['rows']:,} แถว (2022-08-01 ถึง 2023-01-12), ไม่มี missing cells, วันที่ parse ได้ และจำนวนเงิน finite/nonnegative; byte count ตรง Kaggle listing ส่วนโมเดลใช้ train observation Aug 1–4 / label Aug 6 และ validation observation Aug 3–6 / label Aug 8 เท่านั้น ค่าถูกตั้งก่อน fit ไม่มี test scoring และไม่ปรับโมเดลหลังเห็นผล

Large รอบนี้มี train positives 34 และ validation 33; ไม่ใช่การใช้ปฏิทินทั้งหมดเพื่อเพิ่มตัวอย่างฝึก และยังไม่ใช่หลักฐานว่า Large ช่วยเมื่อเพิ่ม real positives

## 1. Baselines และ seed stability

{markdown(compact)}

Random คือค่าเฉลี่ย 200 uniform rankings, seed 0; hits@100 จึงเป็นเศษส่วน ค่าเฉลี่ยเชิงทฤษฎีของ random hits@100 = {100 * y.mean():.9f} บัญชี Rule B = unique counterparties แบบ (bank, account), มากขึ้นตรวจสอบก่อน ไม่มี missing rule scores ทุกตัวเทียบบน validation ชุดเดียวกัน

AP ของสาม seeds: mean {seed_metrics.pr_auc_ap.mean():.9f}, sample SD {seed_metrics.pr_auc_ap.std():.9f}; SD ไม่ใช่ confidence interval คะแนนเฉลี่ยข้าม seeds มี AP ต่างจากค่าเฉลี่ย AP ได้

{markdown(stability.round(6))}

**Analysis:** Top-100 overlap เพียง 57–65 บัญชีจาก 100 แม้ rank correlation ทั้งประชากรประมาณ 0.87–0.88 การพลาด positives ทุกตัวเกิดซ้ำทุก seed ไม่ได้หมายความว่ารายชื่อคิวคงที่ ขอบ Top 100 ไม่มี tied-boundary ambiguity ในสาม seeds นี้ Top-K metrics รองรับ ties ด้วย expected hits; rank_min/rank_max แสดงช่วงอันดับที่เสมอกัน

{diagnostics_section}## 2. บัญชีที่มีกิจกรรมน้อยและเหตุผลที่ไม่ติด Top 100

**Fact:** ตัวเลขเดิม “6 sparse positives” ยังไม่ถูก reproduce; ไม่มี original IDs/นิยามเดิม รอบนี้กำหนด sparse ล่วงหน้าเป็น external observation transactions ≤4 พบ {int(mean['sparse'].sum())} จาก {len(mean)} positives และพลาดทั้งหมด ตารางต่อไปคือ **6 บัญชีที่มีกิจกรรมน้อยที่สุดในรอบใหม่** ไม่ได้อ้างว่าเป็นหกรายเดิม มีเพียงแถวที่ sparse=True ที่ผ่านนิยาม ≤4

{markdown(small)}

ขอบคะแนน Top 100 ของ seed-mean = {threshold:.9f}; ทุกแถวมี rank_min >100 จึงมีอย่างน้อย 100 บัญชีที่คะแนนสูงกว่า สำหรับอันดับเป็นช่วง ห้ามอ่าน rank_min เป็นอันดับตายตัว

'''
    for row in six.itertuples():
        text += f'### {row.account_id}\n\n- Feature หลัก (ค่า raw; SHAP ต่อ model score): {row.main_features_shap.replace("|", "; ")}\n- Feature ที่กดคะแนน: {row.score_suppressing_features_shap.replace("|", "; ")}\n\n'
    text += f'''**Analysis:** SHAP แยกส่วนที่ดัน/กด model score และตรวจ additivity กับคะแนนที่บันทึกแล้ว ไม่ใช่เหตุเชิงสาเหตุหรือความน่าจะเป็น money mule ที่ calibrate แล้ว Sparse account ที่มีเพียง 2 ธุรกรรมมี score 0 และเสมอที่อันดับ 374,719–404,185; จึงไม่มีหลักฐานพอจะโยนสาเหตุทั้งหมดให้ feature เดียว ในบางบัญชี feature หลักดันคะแนนแล้ว แต่คะแนนยังต่ำกว่า Top-100 threshold

ตรวจ ledger ของทั้งหกรายอย่างอิสระ: inbound/outbound count และยอด USD ตรงกับตาราง feature ทุกตัว ดู low_activity_ledger_checks.csv ดูรายละเอียดครบทั้ง 33 positives และทุก seed ใน positive_error_analysis.csv และ positive_seed_stability.csv

**Hypothesis:** จำนวนตัวอย่างฝึกบวกน้อยและ feature/behavior ที่ต่างระหว่าง snapshots อาจจำกัดการจัดอันดับ แต่การทดลองนี้ไม่ได้แยกพิสูจน์สาเหตุ จึงไม่สรุปว่า sparse เป็นสาเหตุของทุกกรณี

## 3. การตัด 16,496 account numbers

พบซ้ำข้ามธนาคารทั้ง ownership และ transactions ตรงกัน {ownership['ambiguous_account_numbers']:,} ตัว จาก ownership {ownership['ownership_rows']:,} แถว มี {ownership['ambiguous_in_any_attempt']} ตัวอยู่ใน attempt ใด ๆ และ {ownership['ambiguous_ever_option_b_positive']} ตัวเคย qualify Option B ตลอด 165 วัน ตัวเลข 63 ไม่ใช่จำนวน positive ที่หายจาก train/validation

{markdown(population)}

**Fact:** ตัดแล้วเสีย eligible rows 10,876 ใน train และ 856 ใน validation; ไม่มี positive เสียจาก ambiguity ในสอง label days นี้ บัญชีที่ไม่เข้า eligibility ตั้งแต่แรกไม่ถูกนับเป็นแถวที่เสียเพราะ ambiguity

การตัดนี้ใช้กับแถวบัญชีเป้าหมายของโมเดล ส่วน transactions ที่เชื่อมบัญชีเหล่านี้กับบัญชีเป้าหมายที่คงไว้ยังเป็นหลักฐาน inbound/outbound และ counterparty ของบัญชีที่คงไว้

{markdown(coverage_table)}

**แยกอีกสาเหตุ:** Horizon-qualified accounts ที่ไม่เข้าโมเดลเพราะ observation ไม่มี external inbound และ outbound ครบ = 16 train / 11 validation; ไม่ใช่ผลจากตัด 16,496 ตัว

**มีบัญชีสำคัญหายไหม:** ยังตัดสินความสำคัญทางการตรวจสอบจริงไม่ได้ แต่มี high-flow flags 12 train / 8 validation (≥P99 ของกลุ่มที่คงไว้) ระบุรายชื่อใน excluded_high_flow_accounts.csv ยอดเหล่านี้รวมตาม account number ที่กำกวม จึงอาจรวมหลาย bank identities เป็นเพียง flag ให้ตรวจ ไม่ใช่ยอดของบัญชีธนาคารเดียวหรือหลักฐาน laundering รายชื่อ bank pairs/Entity อยู่ใน ownership_ambiguous_bank_accounts.csv และ excluded_ambiguous_accounts.csv หลักฐาน bank-specific qualifying outflows ของ 63 ตัวอยู่ใน ambiguous_positive_qualification_evidence.csv

## 4. Human audit และไฟล์ส่งต่อ

human_audit/human_audit_sample.csv: 40 attempts, 5 ต่อ typology, เลือกตาม transaction-count quantiles รวม smallest/largest เช่น Small; PNG 40 รูป, sample transaction CSV และ outflow evidence ข้าม attempt ครบ ช่อง reviewer ยังว่าง ไม่ได้ลงชื่อหรือสร้างผลตรวจแทนคน ภาพสองกรณีใหญ่ถูกเปิดตรวจ; โครงสร้างไฟล์/ลิงก์ตรวจครบทั้ง 40 ภาพ ชื่อ node ในภาพย่อเหลือ 8 ตัวท้าย ให้ตรวจ full account/bank IDs ใน CSV

validation_scores.npz อ่านด้วย allow_pickle=False: account_ids, y, rule_B, seed_42/43/44, seed_mean; CSV.gz มีข้อมูลเดียวกัน positive_shap.npz มี contributions 3×33×67 พร้อม expected values ไม่ส่ง raw ledger 17 GB, partitions, feature tables หรือ model pickles ใน ZIP

หลักฐานตรวจ: score NPZ ↔ validation feature IDs/labels ตรงกัน, คำนวณ AP/Top-K กลับจาก NPZ ตรง CSV, SHAP additivity ผ่าน, ledger checks 6 รายผ่าน; pytest: {test_summary} (skip เพราะ optional full-period label CSV, warnings เรื่อง font/platform)

ข้อจำกัดการอ้างอิง Small: MD5 ใน handoff วันที่ 2026-10-16 ไม่ตรงกับ Small feature CSV บน Mac นี้ซึ่งมี mtime วันที่ 2026-10-12; ลองเทียบรูปแบบ LF/CRLF แล้วยังไม่ตรง จึงยังไม่ยืนยันความเทียบเท่ากับ artifact ชุดอ้างอิงนั้น งานนี้ไม่ได้ regenerate Small และไม่ได้ใช้ Small เป็น input ฝึกโมเดล Large; tests บางส่วนใช้ local Small เป็น fixture เท่านั้น

## ทำซ้ำ

ใช้ project .venv และ Kaggle CLI ดาวน์โหลดไฟล์ HI-Large ทั้งสามจาก dataset ref ใน docs/data_catalog.yml จากนั้นรันตามลำดับ:

```bash
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage audit
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage prepare
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage features
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage evaluate
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.hi_large_diagnostics
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m pytest -q > data/interim/hi_large_experiment/tests_final.log
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.hi_large_review
```

prepare cache ผูกกับ snapshot config และขนาด raw file; ไม่ reuse ถ้า config เปลี่ยน ห้ามเขียนทับ audit ที่มี reviewer ลงชื่อแล้ว Raw และ interim ถูก gitignore; ผู้ใช้อนุญาตให้ติดตามเฉพาะ ZIP ผลย่อนี้ใน Git เพื่อส่งทีม

ยังไม่ทำ: {pending}; ไม่มีการอ้างผ่าน Dataset Gate หรือผลใช้งานจริงจากรอบนี้
'''
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    Path('reports/hi_large_august_validation.md').write_text(text, encoding='utf-8')
    (OUT / 'frozen_config.yml').write_text(Path('configs/hi_large_experiment.yml').read_text())
    manifest = []
    for path in sorted(OUT.rglob('*')):
        if path.is_file() and path.suffix != '.zip' and path.name != 'manifest.csv':
            manifest.append(dict(path=str(path.relative_to(OUT)), bytes=path.stat().st_size,
                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    pd.DataFrame(manifest).to_csv(OUT / 'manifest.csv', index=False)
    for destination, root in [(OUT / 'human_audit_pack.zip', OUT / 'human_audit'),
                              (OUT / 'hi_large_review_pack.zip', OUT)]:
        with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(root.rglob('*')):
                if path.is_file() and path.suffix != '.zip':
                    archive.write(path, arcname=str(path.relative_to(OUT)))
        with zipfile.ZipFile(destination) as archive:
            assert archive.testzip() is None
    print(f'Verified {len(y):,} scores, {len(mean)} positives, {len(checks)} ledger cases; review pack ready')


if __name__ == '__main__':
    run()
