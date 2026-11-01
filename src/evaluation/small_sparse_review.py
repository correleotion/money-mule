"""Post-hoc Small train/validation diagnosis; no candidate tuning or Test inputs."""
import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import yaml

from src.evaluation.sparse_ranking import sparse_ranking_metrics
from src.models.rf_sparse_balance import raw_window_counts, _hash
from src.models.rf_sparse_features import prepare_variant
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model
from src.visualization.system_catalog import connect

FALSE_POSITIVES = ['805D13150', '809EC36F0', '80FDBF100']
REFERENCE_MD5 = {'train':'1c3277f2052497a69a60527e1fcca5c4', 'validation':'93c3222a8f259e3444c76209b4b08098'}


def temporal_evidence(rows, bank, account, cutoff):
    cutoff = pd.Timestamp(cutoff)
    incoming, outgoing, sequence = [], [], []
    for row in rows:
        timestamp = pd.Timestamp(row['timestamp'])
        if timestamp > cutoff:
            raise ValueError('Transaction after observation cutoff')
        sender, receiver = (row['fb'],row['fa']), (row['tb'],row['ta'])
        if sender == receiver:
            continue
        if sender == (bank,account):
            outgoing.append(timestamp); direction='out'
        elif receiver == (bank,account):
            incoming.append(timestamp); direction='in'
        else:
            raise ValueError('Transaction unrelated to the focal bank/account')
        sequence.append((timestamp,direction))
    return dict(observed_sequence=' → '.join(d for _,d in sorted(sequence)),
                has_inbound_then_outbound=bool(incoming and outgoing and min(incoming)<max(outgoing)),
                ledger_external_count=len(sequence))


def run(input_dir, output_dir):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
    config=yaml.safe_load(Path('configs/tree_baselines.yml').read_text())
    inputs={};tables={};counts={};provenance={};population=[]
    for split in ['train','validation']:
        inputs[split]=load_inputs(input_dir,split,'transaction_temporal_behavior')
        path=Path(input_dir)/f'HI-Small_{split}_all_features.csv'
        table=pd.read_csv(path,dtype={'account_id':str}).set_index('account_id').loc[inputs[split]['account_ids']].reset_index()
        if not np.array_equal(table.label,inputs[split]['y']):
            raise ValueError('Feature labels do not match frozen inputs')
        tables[split]=table;counts[split]=raw_window_counts(input_dir,split,inputs[split])
        digest=hashlib.md5()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
        digest=digest.hexdigest()
        provenance[split]=dict(md5=digest,matches_reference=digest==REFERENCE_MD5[split],
                               npz_sha256=_hash(Path(input_dir)/f'HI-Small_{split}_transaction_temporal_behavior_model_inputs.npz'))
        sparse=counts[split]<=3;labels=inputs[split]['y']
        population.append(dict(split=split,accounts=len(labels),positives=int(labels.sum()),
                               sparse_positives=int(sum(sparse&(labels==1))),sparse_negatives=int(sum(sparse&(labels==0)))))
    _, matrices, names=prepare_variant(tables,counts,'original')
    for split in inputs:
        np.testing.assert_allclose(matrices[split],inputs[split]['X'],rtol=1e-10,atol=1e-10)
    validation=inputs['validation'];y=validation['y'];sparse=counts['validation']<=3
    path=Path(input_dir)/'tree_uncertainty/seed_averaged_scores.csv'
    stored=pd.read_csv(path,index_col=0);stored.index=stored.index.astype(str)
    stored=stored.loc[validation['account_ids'],'E3_RF'].to_numpy()
    sparse_positive_ids=validation['account_ids'][sparse&(y==1)].tolist()
    selected=FALSE_POSITIVES+sparse_positive_ids+['812A09D40']
    indexed=tables['validation'].set_index('account_id')
    if not indexed.loc[FALSE_POSITIVES,'label'].eq(0).all():
        raise ValueError('Reviewed false-positive identities changed')
    rows=np.array([np.flatnonzero(validation['account_ids']==account).item() for account in selected])
    cases=indexed.loc[selected].reset_index()
    cases.insert(1,'stored_ensemble_score',stored[rows])
    cases.insert(2,'stored_rank_min',pd.Series(stored).rank(ascending=False,method='min').to_numpy()[rows])
    cases.insert(3,'window_transactions',counts['validation'][rows])
    snapshot=yaml.safe_load(Path('configs/data.yml').read_text())['temporal_design']['snapshots']['validation']
    evidence=[]
    with connect() as db:
        for account in selected:
            owners=db.execute('SELECT bank FROM accounts WHERE dataset=? AND account=?',('HI-Small',account)).fetchall()
            if len(owners)!=1:raise ValueError('Account is missing or ambiguous across banks')
            bank=owners[0]['bank']
            ledger=[dict(r) for r in db.execute('SELECT timestamp,fb,fa,tb,ta FROM transfers WHERE dataset=? AND ((fb=? AND fa=?) OR (tb=? AND ta=?)) ORDER BY timestamp',('HI-Small',bank,account,bank,account))]
            if any(pd.Timestamp(r['timestamp'])<pd.Timestamp(snapshot['observation_start']) for r in ledger):
                raise ValueError('Transaction before observation start')
            evidence.append(temporal_evidence(ledger,bank,account,snapshot['observation_end']))
    cases=pd.concat([cases,pd.DataFrame(evidence)],axis=1)
    np.testing.assert_array_equal(cases.window_transactions,cases.ledger_external_count)
    cases.to_csv(out/'case_features.csv',index=False)
    pd.DataFrame(population).to_csv(out/'population.csv',index=False)
    pd.DataFrame([sparse_ranking_metrics(y,stored,sparse)]).to_csv(out/'stored_queue_metrics.csv',index=False)
    lookalike=sparse & indexed.loc[validation['account_ids'],'format_share_ach'].eq(1).to_numpy() & indexed.loc[validation['account_ids'],'new_counterparty_rate'].eq(1).to_numpy() & indexed.loc[validation['account_ids'],'pass_through_ratio'].eq(0).to_numpy() & indexed.loc[validation['account_ids'],'recency_inbound'].le(12*3600).to_numpy()
    refits=[];contributions=[];bases=[];seed_cases=[]
    for seed in config['seeds']:
        X,labels=resample_training(inputs['train']['X'],inputs['train']['y'],'smote',2250,seed,config['smote_k_neighbors'])
        model=make_model('random_forest',config,seed,1).fit(X,labels)
        predictions=model.predict_proba(validation['X'])[:,1];refits.append(predictions)
        explainer=shap.TreeExplainer(model)
        values=explainer.shap_values(validation['X'][rows])
        values=values[1] if isinstance(values,list) else values[...,1]
        base=float(np.asarray(explainer.expected_value)[1])
        np.testing.assert_allclose(base+values.sum(axis=1),predictions[rows],atol=1e-7)
        contributions.append(values);bases.append(base)
        for account,score in zip(selected,predictions[rows]):seed_cases.append(dict(account_id=account,seed=seed,score=score))
        print(f'Explained seed {seed}: {len(selected)} cases',flush=True)
    ensemble=np.mean(refits,axis=0);difference=float(np.max(np.abs(ensemble-stored)))
    mean_shap=np.mean(contributions,axis=0)
    shap_rows=[dict(account_id=account,feature=feature,mean_shap=float(mean_shap[i,j]),raw_value=indexed.loc[account,feature],standardized_value=float(validation['X'][rows[i],j])) for i,account in enumerate(selected) for j,feature in enumerate(names)]
    pd.DataFrame(shap_rows).to_csv(out/'case_shap.csv',index=False)
    pd.DataFrame(seed_cases).to_csv(out/'case_seed_scores.csv',index=False)
    metadata=dict(stored_scores_sha256=_hash(path),scope='Post-hoc diagnosis only; train and validation; no Test inputs or candidate tuning',
                  provenance=provenance,raw_csv_reproduces_npz=True,seeds=config['seeds'],
                  stored_ensemble_max_abs_difference=difference,explains_stored_queue=difference<1e-10,
                  mean_shap_base=float(np.mean(bases)),lookalike_group=dict(accounts=int(sum(lookalike)),positives=int(sum(lookalike&(y==1)))),
                  test_evaluated=False,versions=dict(numpy=np.__version__,pandas=pd.__version__,shap=shap.__version__,sklearn=version('scikit-learn'),imblearn=version('imbalanced-learn')))
    (out/'metadata.json').write_text(json.dumps(metadata,indent=2))
    print(json.dumps(metadata,indent=2),flush=True)
    return metadata


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir',type=Path,default=Path('data/processed'))
    parser.add_argument('--output-dir',type=Path,default=Path('data/processed/small_sparse_review_2026-10-30'))
    args=parser.parse_args();run(args.input_dir,args.output_dir)
