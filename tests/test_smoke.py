from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_markov.py"
sys.path.insert(0, str(ROOT / "scripts"))
from graph_methods import mcl


def prepare(tmp_path: Path) -> Path:
    curves = tmp_path / "curves.csv"
    subprocess.run(
        [sys.executable, str(ROOT / "examples/generate_smoke_curves.py"), "--output-file", str(curves)],
        check=True,
        text=True,
        capture_output=True,
    )
    return curves


def run_cli(tmp_path: Path, output_name: str, *extra_args: str) -> Path:
    curves = prepare(tmp_path)
    output = tmp_path / output_name
    command = [
        sys.executable,
        str(SCRIPT),
        "--curves",
        str(curves),
        "--output-dir",
        str(output),
        "--train-start",
        "2022-12-20",
        "--train-end",
        "2023-01-12",
        "--random-state",
        "7",
        *extra_args,
    ]
    result = subprocess.run(command, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    return output


def test_smoke_is_deterministic_and_emits_ranked_envelope(tmp_path: Path) -> None:
    first = run_cli(tmp_path / "first", "out")
    second = run_cli(tmp_path / "second", "out")
    first_output = first / "."
    second_output = second / "."
    envelope_a = json.loads((first_output / "ranked_factor_set.json").read_text(encoding="utf-8"))
    envelope_b = json.loads((second_output / "ranked_factor_set.json").read_text(encoding="utf-8"))
    assert envelope_a["$contract"]["profile"] == "ranked-factor-set"
    stable_a = [
        {key: value for key, value in record.items() if key != "lineage"}
        for record in envelope_a["payload"]["records"]
    ]
    stable_b = [
        {key: value for key, value in record.items() if key != "lineage"}
        for record in envelope_b["payload"]["records"]
    ]
    assert stable_a == stable_b
    assignments_a = pd.read_csv(first_output / "cluster_assignments.csv")
    assignments_b = pd.read_csv(second_output / "cluster_assignments.csv")
    pd.testing.assert_frame_equal(assignments_a, assignments_b)
    assert assignments_a["representative"].sum() >= 1
    graph = np.load(first_output / "train_graph.npy", allow_pickle=False)
    walk = np.load(first_output / "markov_matrix.npy", allow_pickle=False)
    assert np.isfinite(graph).all() and np.isfinite(walk).all()
    assert (graph >= 0).all() and (walk >= 0).all()
    assert np.allclose(graph, graph.T)
    assert np.allclose(np.diag(graph), 0)
    assert np.allclose(walk.sum(axis=0), 1.0)
    metadata = json.loads((first_output / "method_metadata.json").read_text(encoding="utf-8"))
    parameters = metadata["parameters"]
    assert parameters["expansion"] == 2
    assert parameters["inflation"] == 2.0
    assert parameters["community_count"] == assignments_a["cluster"].nunique()
    assert parameters["column_stochastic_max_error"] <= 1e-10


def test_empty_graph_keeps_every_factor_as_a_singleton() -> None:
    labels, walk, iterations = mcl(np.zeros((4, 4)), expansion=2, inflation=2.0, max_iter=10)
    assert iterations >= 1
    assert len(np.unique(labels)) == 4
    assert np.allclose(walk, np.eye(4))


def test_invalid_markov_parameters_fail_explicitly(tmp_path: Path) -> None:
    curves = prepare(tmp_path)
    cases = [
        ("threshold", ["--similarity-threshold", "1.1"], "similarity-threshold must be"),
        ("expansion", ["--expansion", "1"], "expansion must be at least two"),
        ("inflation", ["--inflation", "1"], "inflation must be finite"),
        ("iterations", ["--max-iter", "0"], "max-iter must be positive"),
    ]
    for name, options, message in cases:
        result = subprocess.run([
            sys.executable,
            str(SCRIPT),
            "--curves",
            str(curves),
            "--output-dir",
            str(tmp_path / name),
            "--train-start",
            "2022-12-20",
            "--train-end",
            "2023-01-12",
            *options,
        ], text=True, capture_output=True)
        assert result.returncode == 2
        assert message in result.stderr
