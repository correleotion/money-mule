"""Item-43 step 1: same E3 RF, class weights vs SMOTE, validation only."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import imblearn
import numpy as np
import pandas as pd
import sklearn
import yaml

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model


def raw_window_counts(input_dir, split, inputs):
    """Use raw counts, not their standardized NPZ values; join strictly by ID."""
    path = Path(input_dir) / f"HI-Small_{split}_all_features.csv"
    table = pd.read_csv(path, usecols=["account_id", "label", "inbound_txn_count", "outbound_txn_count"],
                        dtype={"account_id": str})
    if table.account_id.isna().any() or table.account_id.duplicated().any():
        raise ValueError("Invalid account IDs in raw count table")
    if len(table) != len(inputs["y"]) or set(table.account_id) != set(inputs["account_ids"]):
        raise ValueError("CSV and NPZ populations differ")
    table = table.set_index("account_id").loc[inputs["account_ids"]]
    if not np.array_equal(table.label.to_numpy(), inputs["y"]):
        raise ValueError("CSV labels do not match NPZ account order")
    counts = table[["inbound_txn_count", "outbound_txn_count"]].to_numpy(dtype=float)
    if not np.isfinite(counts).all() or (counts < 0).any() or not np.equal(counts, np.floor(counts)).all():
        raise ValueError("Transaction counts must be finite nonnegative integers")
    return counts.sum(axis=1).astype(int)


def assess_candidate(candidate, reference, ap_lower, per_seed_deltas, config):
    """Operational and AP evidence gates fixed before viewing candidate results."""
    local_gate = (candidate["sparse_false_positives_at_100"] < reference["sparse_false_positives_at_100"]
                  and candidate["hits_at_100"] >= config["minimum_hits_at_100"])
    recorded_gate = (candidate["sparse_false_positives_at_100"] < config["reference_sparse_false_positives_at_100"]
                     and candidate["hits_at_100"] >= config["minimum_hits_at_100"])
    ap_gate = bool(ap_lower > 0 and all(delta > 0 for delta in per_seed_deltas))
    return {"operational_vs_reproduced_reference": bool(local_gate),
            "recorded_operational_criteria_met": bool(recorded_gate),
            "ap_improves_every_seed": bool(all(delta > 0 for delta in per_seed_deltas)),
            "paired_ap_interval_above_zero": bool(ap_lower > 0),
            "all_success_criteria_met": bool(local_gate and recorded_gate and ap_gate)}


def _hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    if 100 not in config["capacity_k_values"]:
        raise ValueError("The predeclared success criteria require K=100")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    feature_set = config["feature_set"]
    train, validation = [load_inputs(input_dir, split, feature_set) for split in ["train", "validation"]]
    if train["feature_names"].tolist() != validation["feature_names"].tolist():
        raise ValueError("Train/validation feature orders differ")
    counts = {split: raw_window_counts(input_dir, split, data)
              for split, data in [("train", train), ("validation", validation)]}
    sparse = counts["validation"] <= config["sparse_max_transactions"]
    profile = []
    for split, data in [("train", train), ("validation", validation)]:
        mask = counts[split] <= config["sparse_max_transactions"]
        profile.append({"split": split, "rows": len(mask), "positives": int(data["y"].sum()),
                        "sparse_positives": int(np.sum(mask & (data["y"] == 1))),
                        "sparse_negatives": int(np.sum(mask & (data["y"] == 0)))})
    pd.DataFrame(profile).to_csv(out / "population.csv", index=False)
    arms = [f"class_weight_{weight}" for weight in config["class_weights"]] + ["smote_2250"]
    if config["smote_target_positive_count"] != 2250:
        raise ValueError("Reference arm must reproduce the fixed SMOTE-2250 model")
    rows, per_seed_scores, averages = [], {}, {}
    for arm in arms:
        per_seed_scores[arm] = []
        for seed in config["seeds"]:
            started = perf_counter()
            if arm == "smote_2250":
                X, y = resample_training(train["X"], train["y"], "smote", 2250, seed,
                                         config["smote_k_neighbors"])
                weight = 1
            else:
                X, y = train["X"], train["y"]
                weight = int(arm.rsplit("_", 1)[1])
            model = make_model("random_forest", config, seed, weight).fit(X, y)
            scores = model.predict_proba(validation["X"])[:, 1]
            per_seed_scores[arm].append(scores)
            row = {"arm": arm, "seed": seed, "train_rows": len(y), "train_positives": int(y.sum()),
                   "seconds": round(perf_counter() - started, 3),
                   **sparse_ranking_metrics(validation["y"], scores, sparse, config["capacity_k_values"])}
            rows.append(row)
            pd.DataFrame(rows).to_csv(out / "per_seed_metrics.csv", index=False)
            print(f"{arm} seed={seed}: AP={row['pr_auc_ap']:.6f}, hits100={row['hits_at_100']:g}, sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
            del model, X, y
        per_seed_scores[arm] = np.asarray(per_seed_scores[arm])
        averages[arm] = per_seed_scores[arm].mean(axis=0)
        np.savez_compressed(out / f"{arm}_scores.npz", account_ids=validation["account_ids"],
                            y=validation["y"], window_transaction_counts=counts["validation"],
                            seeds=np.asarray(config["seeds"]), per_seed_scores=per_seed_scores[arm],
                            mean_scores=averages[arm])
    averaged = {arm: sparse_ranking_metrics(validation["y"], scores, sparse, config["capacity_k_values"])
                for arm, scores in averages.items()}
    pd.DataFrame([{"arm": arm, **metrics} for arm, metrics in averaged.items()]).to_csv(
        out / "seed_averaged_metrics.csv", index=False)
    pd.DataFrame({"account_id": validation["account_ids"], "label": validation["y"],
                  "window_transactions": counts["validation"], **averages}).to_csv(out / "validation_scores.csv", index=False)
    print("Fitting complete; calculating 500 paired validation bootstrap draws...", flush=True)
    draws, intervals, differences = paired_sparse_bootstrap(validation["y"], averages, sparse,
        config["bootstrap_repeats"], config["bootstrap_seed"], config["capacity_k_values"])
    draws.to_csv(out / "bootstrap_draws.csv", index=False)
    intervals.to_csv(out / "bootstrap_intervals.csv", index=False)
    differences.to_csv(out / "paired_differences.csv", index=False)
    reference = averaged["smote_2250"]
    seed_metrics = pd.DataFrame(rows)
    reference_aps = seed_metrics[seed_metrics.arm == "smote_2250"].set_index("seed").pr_auc_ap
    gates = []
    for arm in arms:
        if arm == "smote_2250":
            continue
        lower = float(differences[(differences.arm == arm) & (differences.metric == "pr_auc_ap")].iloc[0].lower_95)
        deltas = seed_metrics[seed_metrics.arm == arm].set_index("seed").pr_auc_ap - reference_aps
        gates.append({"arm": arm, **assess_candidate(averaged[arm], reference, lower, deltas.tolist(), config)})
    pd.DataFrame(gates).to_csv(out / "success_criteria.csv", index=False)
    metadata = {"config": config, "test_evaluated": False,
                "reference_reproduces_recorded_counts": bool(reference["hits_at_100"] == config["minimum_hits_at_100"]
                    and reference["sparse_false_positives_at_100"] == config["reference_sparse_false_positives_at_100"]),
                "versions": {"sklearn": sklearn.__version__, "imblearn": imblearn.__version__, "numpy": np.__version__},
                "input_hashes_sha256": {split: _hash(Path(input_dir) / f"HI-Small_{split}_{feature_set}_model_inputs.npz")
                                        for split in ["train", "validation"]},
                "notes": ["Only balancing changes: same E3 columns, RF parameters, train population and seeds",
                          "Top-K composition is tie-neutral; not arbitrary CSV row order",
                          "Bootstrap is conditional on frozen seed-averaged scores; excludes training/selection and graph/time dependence",
                          "Four candidate comparisons; intervals are exploratory and not multiplicity adjusted",
                          "Steps 2/3 (feature fixes and train-2) are not implemented by this experiment"]}
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    lines = ["# E3 RF: class weight vs SMOTE (validation only)", "",
             "Same 67 features, RF configuration and three seeds; only imbalance handling changes.",
             "Point metrics use seed-averaged scores, not the average of per-seed metrics.", "",
             "| Arm | AP | Hits@25 | Sparse FP@25 | Hits@100 | Sparse FP@100 | Sparse TP@100 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for arm, m in averaged.items():
        lines.append(f"| {arm} | {m['pr_auc_ap']:.6f} | {m['hits_at_25']:g} | {m['sparse_false_positives_at_25']:g} | {m['hits_at_100']:g} | {m['sparse_false_positives_at_100']:g} | {m['sparse_true_positives_at_100']:g} |")
    lines += ["", f"Reference reproduces recorded 12 hits / 57 sparse FP: {metadata['reference_reproduces_recorded_counts']}.",
              "Success requires sparse FP@100 below 57 and below the reproduced reference, hits@100 >=12,",
              "AP gains in every seed and paired AP lower-95 bound >0. Full decisions: success_criteria.csv.",
              "500 paired class-stratified account bootstrap draws; intervals are conditional and exploratory.",
              "No test scoring, feature changes, train-2 or new dataset."]
    (out / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pd.DataFrame([{"arm": arm, **m} for arm, m in averaged.items()])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/rf_sparse_balance.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/rf_sparse_balance")
    args = parser.parse_args()
    run(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
