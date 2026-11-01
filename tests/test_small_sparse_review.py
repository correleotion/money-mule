import pytest

from src.evaluation.small_sparse_review import temporal_evidence


def event(timestamp,sender,receiver):
    return dict(timestamp=timestamp,fb='1',fa=sender,tb='1',ta=receiver)


def test_late_inbound_is_not_observed_forwarding():
    rows=[event('2022-09-03','A','B'),event('2022-09-06','C','A')]
    result=temporal_evidence(rows,'1','A','2022-09-06 23:59:59')
    assert result['observed_sequence']=='out → in'
    assert not result['has_inbound_then_outbound']
    assert result['ledger_external_count']==2


def test_forwarding_requires_strict_time_order_and_excludes_self_transfer():
    rows=[event('2022-09-06 12:00','B','A'),event('2022-09-06 12:00','A','C'),event('2022-09-06 13:00','A','A')]
    result=temporal_evidence(rows,'1','A','2022-09-06 23:59:59')
    assert not result['has_inbound_then_outbound']
    assert result['ledger_external_count']==2
    rows.append(event('2022-09-06 12:01','A','C'))
    assert temporal_evidence(rows,'1','A','2022-09-06 23:59:59')['has_inbound_then_outbound']


def test_rejects_post_cutoff_and_unrelated_identity():
    with pytest.raises(ValueError,match='cutoff'):
        temporal_evidence([event('2022-09-08','A','B')],'1','A','2022-09-06')
    with pytest.raises(ValueError,match='unrelated'):
        temporal_evidence([event('2022-09-03','B','C')],'1','A','2022-09-06')
