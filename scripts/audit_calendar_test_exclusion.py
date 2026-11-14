"""Audit the November identity-exclusion stop without scoring or fitting models."""
import csv
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
import pandas as pd
from src.data.parse_patterns import TRANS_COLUMNS
from src.models.hi_large_calendar_data import bucket, digest, read_partition, write_json


def main():
    out = Path('data/processed/hi_large_calendar_test')
    work = Path('data/interim/hi_large_calendar_test')
    evidence = Path('reports/hi_large_calendar_test_evidence')
    evidence.mkdir(exist_ok=True)
    frozen = json.loads((out/'frozen_protocol.json').read_text())
    removed = pd.read_csv(out/'excluded_snapshot_eligible_accounts.csv', dtype={'account_id':str})
    positives = removed.loc[removed.label.eq(1)]
    assert len(positives) == 1
    account = positives.iloc[0].account_id
    part = int(bucket(pd.Series([account]), frozen['config']['partitions'])[0])
    observed = read_partition(work/f'prepared/part_{part:02d}.csv.gz')
    observed = observed.loc[observed['From Account'].eq(account) | observed['To Account'].eq(account)].copy()
    observed.to_csv(evidence/'excluded_positive_observation.csv', index=False)
    pairs = pd.read_csv(work/'prepared/bank_account_pairs.csv.gz', dtype=str)
    banks = pairs.loc[pairs.account.eq(account)].sort_values('bank')
    banks.to_csv(evidence/'excluded_positive_bank_identities.csv', index=False)
    external = observed.loc[observed['From Account'].ne(observed['To Account'])]
    activity = []
    for bank in banks.bank:
        inbound = external.loc[external['To Account'].eq(account) & external['To Bank'].astype(str).str.lstrip('0').eq(bank.lstrip('0'))]
        outbound = external.loc[external['From Account'].eq(account) & external['From Bank'].astype(str).str.lstrip('0').eq(bank.lstrip('0'))]
        activity.append(dict(bank=bank,inbound=len(inbound),outbound=len(outbound)))
    matching = []
    typology = None
    attempt = 0
    with Path('data/raw/HI-Large_Patterns.txt').open(encoding='utf-8') as source:
        for line in source:
            if line.startswith('BEGIN LAUNDERING ATTEMPT'):
                attempt += 1
                typology = line.strip()
            elif account in line and not line.startswith('END'):
                row = next(csv.reader(io.StringIO(line)))
                if len(row) == len(TRANS_COLUMNS) and account in [row[2],row[4]]:
                    matching.append(dict(attempt=attempt,typology=typology,**dict(zip(TRANS_COLUMNS,row))))
    pd.DataFrame(matching).to_csv(evidence/'excluded_positive_pattern_rows.csv', index=False)
    cache = joblib.load(work/'qualification_cache.joblib')
    events = cache['events'].loc[cache['events'].account_id.eq(account)].copy()
    events.to_csv(evidence/'excluded_positive_qualification_events.csv', index=False)
    before = int(pd.read_csv(out/'population_summary.csv').iloc[0].positives) + 1
    result = dict(status='STOPPED_BEFORE_TEST_SCORING', account_id=account,
        frozen_protocol_sha256=digest(out/'frozen_protocol.json'),
        retained_rows=397717,retained_positives=197,excluded_eligible_rows=len(removed),
        excluded_eligible_positives=1,positive_loss_fraction=1/before,
        bank_identities=banks.to_dict('records'),observation_by_bank=activity,
        observation_rows=len(observed),pattern_rows=len(matching),
        test_scored=(out/'test_scored.json').exists(),
        note='No model predictions, AP or ranking were opened for November. Original account-number ambiguity rule retained. The zero-positive-exclusion gate failed; any decision to score the retained cohort must explicitly disclose this loss.')
    assert not result['test_scored'] and not (out/'seed_scores').exists()
    write_json(evidence/'exclusion_audit.json',result)
    for name in ['frozen_protocol.json','validation_reproduction.json','population_summary.csv']:
        (evidence/name).write_bytes((out/name).read_bytes())
    (evidence/'prepared.json').write_bytes((work/'prepared/prepared.json').read_bytes())
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
