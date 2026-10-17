"""Entity/Bank Knowledge Graph features (E4b) on top of the Account transaction graph.

Typed relations: Entity-OWNS->Account, Account-HELD_AT->Bank, plus the observed
Account-TRANSFERRED_TO->Account projection. See PLAN.md Section 6.1.

Cutoff rule: OWNS/HELD_AT carry no timestamps, so they are used only for accounts
already observed in the snapshot's observation window. Counts such as
entity_active_account_count therefore never include accounts first seen after cutoff.
Accounts-file bank IDs are unpadded while ledger bank IDs are zero-padded, so keys
are compared with leading zeros stripped. No labels or Patterns enter here.
"""
from collections import defaultdict

import networkx as nx
import pandas as pd

FEATURE_COLUMNS = ["entity_active_account_count", "entity_bank_count",
                   "entity_external_counterparty_count", "same_entity_counterparty_share",
                   "cross_bank_counterparty_share", "counterparty_bank_count",
                   "counterparty_entity_count", "bank_active_account_count"]


def _key(bank, account):
    return str(bank).lstrip("0"), str(account)


def load_ownership(accounts: pd.DataFrame) -> dict:
    """(bank, account) -> entity id, from the raw accounts file (no label fields)."""
    keys = list(zip(accounts["Bank ID"].astype(str).str.lstrip("0"),
                    accounts["Account Number"].astype(str)))
    ownership = dict(zip(keys, accounts["Entity ID"].astype(str)))
    if len(ownership) != len(accounts):
        raise ValueError("Ambiguous (bank, account) ownership keys")
    return ownership


def kg_features(graph: nx.DiGraph, ownership: dict) -> pd.DataFrame:
    """One row per observed account node; columns bank_id, account_id + FEATURE_COLUMNS."""
    entity_of = {}
    for node in graph:
        entity = ownership.get(_key(*node))
        if entity is None:
            raise ValueError(f"Observed account without an owner: {node}")
        entity_of[node] = entity
    members, banks_by_entity, bank_accounts = defaultdict(set), defaultdict(set), defaultdict(int)
    for node, entity in entity_of.items():
        members[entity].add(node)
        banks_by_entity[entity].add(node[0].lstrip("0"))
        bank_accounts[node[0].lstrip("0")] += 1
    external = {}
    for entity, nodes in members.items():
        neighbors = set()
        for node in nodes:
            neighbors |= set(graph.predecessors(node)) | set(graph.successors(node))
        external[entity] = len(neighbors - nodes)
    rows = []
    for node in graph:
        bank, account = node
        entity = entity_of[node]
        neighbors = (set(graph.predecessors(node)) | set(graph.successors(node))) - {node}
        total = len(neighbors)
        same_entity = sum(entity_of[n] == entity for n in neighbors)
        cross_bank = sum(n[0].lstrip("0") != bank.lstrip("0") for n in neighbors)
        rows.append((bank, account, len(members[entity]), len(banks_by_entity[entity]),
                     external[entity], same_entity / total if total else 0.,
                     cross_bank / total if total else 0.,
                     len({n[0].lstrip("0") for n in neighbors}),
                     len({entity_of[n] for n in neighbors}), bank_accounts[bank.lstrip("0")]))
    return pd.DataFrame(rows, columns=["bank_id", "account_id"] + FEATURE_COLUMNS)
