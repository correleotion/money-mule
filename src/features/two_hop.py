"""Time-respecting 2-hop features for focal accounts (experiment, observation window only).

See docs/two_hop_design.md. Nodes are (bank, account); self-transfers are removed.
"""
import numpy as np
import pandas as pd

FEATURE_COLUMNS = ["two_hop_out_reach", "two_hop_in_reach", "timed_reciprocal_partners"]


def _edges(window):
    keys = ["From Bank", "From Account", "To Bank", "To Account"]
    w = window[keys + ["Timestamp"]].astype({k: str for k in keys})
    w["u"] = w["From Bank"] + "|" + w["From Account"]
    w["w"] = w["To Bank"] + "|" + w["To Account"]
    w = w.loc[w["u"] != w["w"]]
    return w.groupby(["u", "w"], sort=False)["Timestamp"].agg(first="min", last="max").reset_index()


def two_hop_features(window: pd.DataFrame, focal_accounts) -> pd.DataFrame:
    """One row per (bank, account) among focal account numbers; zeros where no path."""
    e = _edges(window)
    focal = set(map(str, focal_accounts))
    acct = lambda s: s.str.split("|", n=1).str[1]
    nodes = pd.unique(pd.concat([e["u"], e["w"]]))
    nodes = pd.Series(nodes)[acct(pd.Series(nodes)).isin(focal)]
    result = pd.DataFrame({"node": nodes.to_numpy()}).set_index("node")
    result[FEATURE_COLUMNS] = 0.0

    a = e.loc[acct(e["u"]).isin(focal), ["u", "w", "first"]]        # v -> r
    b = e[["u", "w", "last"]].rename(columns={"u": "r", "w": "x"})   # r -> x
    m = a.merge(b, left_on="w", right_on="r")
    out = m.loc[(m["last"] >= m["first"]) & (m["x"] != m["u"]), ["u", "x"]].drop_duplicates()
    result.loc[out.groupby("u").size().index, "two_hop_out_reach"] = out.groupby("u").size().to_numpy()

    a = e.loc[acct(e["w"]).isin(focal), ["u", "w", "last"]]          # s -> v
    b = e[["u", "w", "first"]].rename(columns={"u": "src", "w": "s"})  # src -> s
    m = a.merge(b, left_on="u", right_on="s")
    inn = m.loc[(m["last"] >= m["first"]) & (m["src"] != m["w"]), ["w", "src"]].drop_duplicates()
    result.loc[inn.groupby("w").size().index, "two_hop_in_reach"] = inn.groupby("w").size().to_numpy()

    a = e.loc[acct(e["u"]).isin(focal), ["u", "w", "first"]]         # v -> r
    b = e[["u", "w", "last"]].rename(columns={"u": "r", "w": "v2", "last": "back"})
    m = a.merge(b, left_on=["w", "u"], right_on=["r", "v2"])
    rec = m.loc[m["back"] >= m["first"], ["u", "w"]].drop_duplicates()
    result.loc[rec.groupby("u").size().index, "timed_reciprocal_partners"] = rec.groupby("u").size().to_numpy()

    result[FEATURE_COLUMNS] = np.log1p(result[FEATURE_COLUMNS])
    result = result.reset_index()
    parts = result["node"].str.split("|", n=1, expand=True)
    result.insert(0, "bank_id", parts[0])
    result.insert(1, "account_id", parts[1])
    return result.drop(columns="node")
