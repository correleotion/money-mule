"""Post-hoc typology metadata for validation positives; forbidden as model input."""
import pandas as pd

from src.data.parse_patterns import parse_patterns
from src.labels.build_proxy import attempts_without_self_transfers, qualifying_events


def attach_horizon_typologies(details, events, label_start, label_end):
    events = events.loc[pd.to_datetime(events.qualified_at).between(
        pd.Timestamp(label_start), pd.Timestamp(label_end))]
    grouped = events.groupby('account_id').agg(
        qualifying_typologies=('typology', lambda values: '|'.join(sorted(set(values)))),
        horizon_attempt_count=('attempt_id', 'nunique'))
    details = details.drop(columns=['qualifying_typologies', 'horizon_attempt_count'], errors='ignore')
    enriched = details.merge(grouped, left_on='account_id', right_index=True,
                             how='left', validate='one_to_one')
    if enriched.qualifying_typologies.isna().any():
        raise ValueError('A positive account has no qualification in the label horizon')
    return enriched


def enrich_error_analysis(output_dir, patterns_path, data_config_path):
    import json
    from pathlib import Path
    import yaml
    out = Path(output_dir)
    details = pd.read_csv(out / 'positive_error_analysis.csv', dtype={'account_id': str})
    snapshot = yaml.safe_load(Path(data_config_path).read_text(encoding='utf-8'))['temporal_design']['snapshots']['validation']
    events = qualifying_events(attempts_without_self_transfers(parse_patterns(str(patterns_path))))
    enriched = attach_horizon_typologies(details, events, snapshot['label_start'], snapshot['label_end'])
    enriched.to_csv(out / 'positive_error_analysis.csv', index=False)
    exploded = enriched.assign(typology=enriched.qualifying_typologies.str.split('|')).explode('typology')
    grouped = exploded.groupby(['typology', 'outside_review_budget']).account_id.nunique().unstack(fill_value=0)
    grouped = grouped.reindex(columns=[False, True], fill_value=0)
    grouped.columns = ['captured', 'missed']
    grouped['total'] = grouped.captured + grouped.missed
    grouped['recall_at_review_budget'] = grouped.captured / grouped.total
    grouped.to_csv(out / 'positive_typology_summary.csv')
    (out / 'error_analysis_metadata.json').write_text(json.dumps({
        'label_start': snapshot['label_start'], 'label_end': snapshot['label_end'],
        'self_transfers_excluded': True,
        'use': 'Post-hoc error analysis only; never included in training features',
        'counting': 'A multi-typology account appears in each qualifying typology'}, indent=2), encoding='utf-8')
    return grouped


def analyze_variant_errors(output_dir, input_dir, patterns_path, data_config_path, review_k=100):
    """Compare missed typologies for each frozen seed-42 SMOTE variant."""
    from pathlib import Path
    import yaml
    out = Path(output_dir)
    table = pd.read_csv(Path(input_dir) / 'HI-Small_validation_all_features.csv', dtype={'account_id': str})
    snapshot = yaml.safe_load(Path(data_config_path).read_text(encoding='utf-8'))['temporal_design']['snapshots']['validation']
    events = qualifying_events(attempts_without_self_transfers(parse_patterns(str(patterns_path))))
    details, summaries = [], []
    for path in sorted(out.glob('*/smote_positive_ranks.csv')):
        positive = pd.read_csv(path, dtype={'account_id': str})
        positive = positive.merge(table.drop(columns='label'), on='account_id', validate='one_to_one')
        positive = attach_horizon_typologies(positive, events, snapshot['label_start'], snapshot['label_end'])
        positive['variant'] = path.parent.name
        positive['outside_review_budget'] = positive.rank_min > review_k
        details.append(positive)
        exploded = positive.assign(typology=positive.qualifying_typologies.str.split('|')).explode('typology')
        summary = exploded.groupby(['typology', 'outside_review_budget']).account_id.nunique().unstack(fill_value=0)
        summary = summary.reindex(columns=[False, True], fill_value=0)
        summary.columns = ['captured', 'missed']
        summary['variant'] = path.parent.name
        summary['total'] = summary.captured + summary.missed
        summaries.append(summary.reset_index())
    if not details:
        raise ValueError('No SMOTE variant rank files found')
    pd.concat(details, ignore_index=True).to_csv(out / 'variant_positive_details.csv', index=False)
    combined = pd.concat(summaries, ignore_index=True)
    combined.to_csv(out / 'variant_typology_summary.csv', index=False)
    return combined
