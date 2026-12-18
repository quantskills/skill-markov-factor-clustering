# Markov Factor Clustering

[Simplified Chinese](README.md) | English

`skill-markov-factor-clustering` converts Train-period factor correlation into a positive weighted graph, discovers communities through Markov expansion, inflation, and pruning, and selects traceable real representatives.

## Scope

- Use when factor relationships are naturally treated as a graph and flow-based communities are desired.
- Graph construction, threshold, expansion, inflation, convergence, and representatives are Train-only.
- Isolated factors remain singleton communities and are never silently removed.
- Train graph structure does not establish economic causality or OOS efficacy.

## Pipeline

```mermaid
flowchart LR
 A[Train IC / spread] --> B[Audit and orient]
 B --> C[Correlation distance and positive similarity]
 C --> D[Thresholded undirected graph]
 D --> E[Unit self-loops]
 E --> F[Column-stochastic matrix]
 F --> G[Expansion]
 G --> H[Inflation and pruning]
 H --> I{Converged?}
 I -->|No| G
 I -->|Yes| J[Attractors and communities]
 J --> K[Real representatives and receipts]
```

## Input contract

Long-form CSV/Parquet input requires `date`, `factor`, `ic`, and `layer_spread`. Optional `layer_N` returns contribute to quality. A JSON manifest may freeze candidates. Invalid dates, duplicate `(date,factor)`, non-finite values, and incomplete curves fail by default; `--impute-missing` explicitly enables Train-median imputation. Negative Train-mean IC reorients curves.

## Similarity graph

```text
r(i,j) = mean(corr(IC_i,IC_j), corr(spread_i,spread_j))
d(i,j) = clip(1-r(i,j), 0, 2)
w(i,j) = r(i,j) if r(i,j) >= threshold and r(i,j) > 0; otherwise 0
```

The graph is finite, nonnegative, symmetric, and zero-diagonal. A higher threshold generally yields a sparser graph. Negative and below-threshold relationships are not edges. Per-factor nonzero degree is audited.

## Markov Clustering

Add unit self-loops and normalize by column:

```text
M_0 = column_normalize(W + I)
M_next = column_normalize(prune((M^expansion)^inflation))
```

Expansion is an integer of at least two and propagates multi-step flow. Inflation is greater than one and strengthens dominant paths, usually creating finer communities at larger values. Entries below `1e-6` are pruned while each column maximum is preserved. Convergence requires maximum absolute change at most `1e-7`; reaching `max_iter` is a hard failure.

Every iteration must remain finite, nonnegative, and nonempty by column. The final matrix must be column-stochastic.

## Communities, isolates, and representatives

Positive diagonal entries define attractors. Attractors with identical positive support form one community, and each factor joins the group receiving greatest flow mass. A graph without edges becomes the identity after self-loops, producing one singleton community per factor.

Each community retains an original factor maximizing 80% robust Train quality plus 20% mean-distance centrality.

## Parameters and outputs

| Parameter | Meaning |
|---|---|
| `--similarity-threshold` | Graph threshold in `[0,1]`, default 0.5 |
| `--expansion` | Walk expansion power, default 2 |
| `--inflation` | Flow inflation exponent, default 2.0 |
| `--max-iter` | Iteration cap, default 100 |
| `--manifest` | Optional frozen universe |
| `--impute-missing` | Explicit Train-median imputation |
| `--random-state` | Common audit seed; MCL core is deterministic |

Artifacts include `ranked_factor_set.json`, `cluster_assignments.csv`, `train_graph.npy`, `markov_matrix.npy`, `train_distance.npy`, `method_metadata.json`, `audit_receipt.json`, and `factor_order.json`. Metadata records edges, isolates, communities, iterations, and stochastic residual.

## Failure policy, complexity, and comparison

Invalid graph/flow parameters, non-convergence, non-finite or negative matrices, empty columns, uncovered factors, failed curve audits, and unsafe outputs are hard failures. Dense graph storage is `O(N²)`; matrix powers can approach cubic time per iteration. Unlike Leiden, MCL uses flow rather than modularity; unlike fixed-K hierarchy, community count emerges from threshold and inflation.

See [algorithm details](references/algorithm.md).

## Research disclosure

Use public, user-provided, or authorized data and record provenance. Persist Train bounds, universe, orientation, graph rule, threshold, expansion, inflation, iteration cap, pruning, tolerance, assumptions, limitations, and hashes. Outputs are for research and education only.

## Runnable implementation

```bash
python -m pip install -r requirements.txt
python scripts/run_markov.py \
  --curves /path/to/train_curves.csv \
  --similarity-threshold 0.5 \
  --expansion 2 \
  --inflation 2.0 \
  --max-iter 100 \
  --output-dir /path/to/output \
  --train-start 2020-01-01 \
  --train-end 2023-12-31
python -m pytest -q
```

## Entrypoints and status

- `SKILL.md`: canonical instructions and QuantSkills frontmatter.
- `references/algorithm.md`: graph, MCL equations, convergence, complexity.
- `references/protocol.md`: temporal, input-audit, and output contract.
- Catalog `02.factor-selection`; workflow `factor-screening`; validation `runnable`; license `GPL-3.0-only`.

