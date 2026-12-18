# Scripts

Install dependencies with `python -m pip install -r requirements.txt`. Run `run_markov.py` from the repository root:

```bash
python scripts/run_markov.py \
  --curves /path/to/train_curves.csv \
  --similarity-threshold 0.5 \
  --expansion 2 \
  --inflation 2.0 \
  --output-dir /path/to/output \
  --train-start 2020-01-01 \
  --train-end 2023-12-31
```

The command writes a registered ranked factor set, assignments, metadata and receipts. `train_graph.npy`, `markov_matrix.npy`, and `train_distance.npy` preserve graph and flow evidence. Outputs belong outside the repository or under an ignored output directory.
