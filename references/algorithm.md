# Markov factor-clustering algorithm

## 1. Train-only similarity graph

After Train-mean IC orientation, IC and layer-spread curves are standardized through time. For factors `i` and `j`:

```text
r(i,j) = mean(Pearson(IC_i, IC_j), Pearson(spread_i, spread_j))
d(i,j) = clip(1 - r(i,j), 0, 2)
w(i,j) = r(i,j), if r(i,j) >= threshold and r(i,j) > 0; otherwise 0
```

The resulting graph is finite, nonnegative, weighted, undirected, and zero-diagonal. Degree-zero factors are retained.

## 2. Markov Clustering

The graph receives a unit self-loop and is normalized by column:

```text
M_0 = column_normalize(W + I)
M_next = column_normalize(prune((M^expansion)^inflation))
```

Expansion, an integer at least two, spreads flow through multi-step walks. Inflation greater than one strengthens high-flow paths and usually produces finer communities. Values below `1e-6` are pruned, while each column's strongest entry is preserved. Iteration stops when the maximum absolute matrix change is at most `1e-7`; reaching the iteration cap is a hard failure.

Every iteration must remain finite, nonnegative, nonempty by column, and column-stochastic after normalization.

## 3. Communities, isolates, and representatives

Positive diagonal entries identify attractors. Attractors with identical positive support describe one community. Each factor is assigned to the attractor group receiving the greatest flow mass. A graph without edges becomes an identity transition matrix, so every factor remains a singleton rather than being dropped.

Each community selects a real factor using 80% robust Train quality plus 20% mean-distance centrality. Graph degree is retained per factor.

## 4. Audit, complexity, and limitations

Outputs include the Train graph, converged Markov matrix, correlation distance, graph degree, edge/isolate/community counts, parameters, iteration count, stochastic residual, assignments, and hashes. Dense matrices require `O(N²)` memory; matrix expansion can cost up to cubic time per iteration. Results are sensitive to graph threshold and inflation.

## 5. Implementation map

| File | Responsibility |
|---|---|
| `scripts/run_markov.py` | CLI entrypoint |
| `scripts/graph_methods.py` | Graph construction, expansion/inflation, convergence, communities |
| `scripts/curve_runtime.py` | Train audit, quality, representatives, outputs |
| `scripts/ranked_factor_output.py` | QuantSkills envelope |
| `tests/test_smoke.py` | Graph/matrix invariants, singleton policy, invalid parameters |
