# Markov Factor Clustering

简体中文 | [English](README.en.md)

`skill-markov-factor-clustering` 将训练期因子相关性转化为正权重相似图，通过 Markov Clustering 的随机游走扩张、流量膨胀和剪枝识别因子社区，并从每个社区选择可追溯的真实代表因子。

## 适用边界

- 适合因子关系更像稀疏网络、希望用随机游走流量识别社区的去冗余任务。
- 图构造、阈值、expansion、inflation、收敛和代表选择只能使用 Train。
- 孤立因子必须保留为单因子社区，不能因图不连通而静默删除。
- 社区结构反映训练期相似性，不证明经济因果关系或样本外收益。

## 技术流程

```mermaid
flowchart LR
 A[Train IC / spread 曲线] --> B[校验与方向统一]
 B --> C[相关距离与正相似度]
 C --> D[阈值稀疏无向图]
 D --> E[添加单位自环]
 E --> F[列归一化 Markov 矩阵]
 F --> G[Expansion]
 G --> H[Inflation + 剪枝]
 H --> I{是否收敛}
 I -->|否| G
 I -->|是| J[吸引子支持与社区]
 J --> K[真实代表因子与审计产物]
```

## 输入契约

输入为 CSV 或 Parquet 长表：

| 列 | 必需 | 含义 |
|---|---:|---|
| `date` | 是 | 曲线日期 |
| `factor` | 是 | 稳定候选因子 ID |
| `ic` | 是 | 每日因子 IC |
| `layer_spread` | 是 | 每日多空层收益差 |
| `layer_N` | 否 | 分层收益，用于稳健质量评分 |

可选 JSON manifest 冻结候选全集。默认拒绝非法日期、重复 `(date,factor)`、非有限值和不完整曲线；`--impute-missing` 才允许 Train 中位数填补。负向因子根据 Train 平均 IC 统一方向。

## 相似度图

对因子 `i`、`j` 分别计算 IC 和 spread 的训练期 Pearson 相关：

```text
r(i,j) = mean(corr(IC_i,IC_j), corr(spread_i,spread_j))
d(i,j) = clip(1-r(i,j), 0, 2)

w(i,j) = r(i,j), if r(i,j) >= threshold and r(i,j) > 0
         0,      otherwise
```

图必须有限、非负、对称且对角为零。相似度阈值越高，图通常越稀疏；负相关和低于阈值的关系不会形成边。每个因子的非零邻居数量写入 `graph_degree`。

## Markov Clustering

先为所有节点增加权重为 1 的自环并按列归一化：

```text
M_0 = column_normalize(W + I)
```

每轮执行：

```text
M_expanded = M ^ expansion
M_inflated = M_expanded ^ inflation
M_next = column_normalize(prune(M_inflated))
```

- Expansion 为至少 2 的整数，表示多步随机游走传播范围；
- Inflation 必须大于 1，强化大流量、压低弱流量，通常越高社区越细；
- 小于 `1e-6` 的值被剪枝，但每列最大元素强制保留；
- 最大绝对变化不超过 `1e-7` 时收敛；
- 达到 `max_iter` 仍未收敛则失败，不输出伪分区。

每轮矩阵都必须有限、非负、每列非空；最终矩阵必须满足各列和为 1。

## 社区识别与孤立节点

收敛矩阵中正的对角元素表示吸引子。拥有相同正支持集合的吸引子合并为同一社区；每个因子按照收到的最大吸引子组流量归属社区。

如果原始图没有任何边，添加自环后矩阵为单位阵，每个因子形成独立社区。该行为显式保留孤立候选，不会将其标为失败或删除。

## 代表因子

每个社区使用：

```text
selection_score = 0.80 * robust_train_quality + 0.20 * mean_distance_centrality
```

选择原始真实因子。稳健质量综合年度 ICIR、年度 spread ratio 和可选分层单调性；中心性来自训练期相关距离。精确并列按稳定因子顺序确定性打破。

## 参数

| 参数 | 含义 |
|---|---|
| `--curves` | 训练期因子曲线 |
| `--similarity-threshold` | 建图阈值，范围 `[0,1]`，默认 0.5 |
| `--expansion` | 随机游走扩张阶数，默认 2 |
| `--inflation` | 流量膨胀指数，默认 2.0 |
| `--max-iter` | 最大迭代数，默认 100 |
| `--manifest` | 可选冻结候选清单 |
| `--impute-missing` | 显式启用 Train 中位数填补 |
| `--random-state` | 通用审计种子；当前 MCL 核心为确定性 |

剪枝阈值固定为 `1e-6`，收敛容差固定为 `1e-7`，自环权重固定为 1.0。不得在查看 Valid/OOS 后调整阈值、expansion 或 inflation。

## 输出产物

| 产物 | 用途 |
|---|---|
| `ranked_factor_set.json` | QuantSkills 标准代表因子集 |
| `cluster_assignments.csv` | 社区、graph degree、质量、中心性和代表标记 |
| `train_graph.npy` | 阈值化正权重无向图 |
| `markov_matrix.npy` | 收敛的列随机矩阵 |
| `train_distance.npy` | 训练期相关距离矩阵 |
| `method_metadata.json` | 参数、边数、孤立点、社区数、迭代和误差 |
| `audit_receipt.json` | Train 边界、数量、参数和 SHA256 |
| `factor_order.json` | NPY 数组的因子顺序 |

## 失败策略与复现

以下情况明确失败：

- 相似度阈值不在 `[0,1]`；
- expansion 小于 2；
- inflation 非有限或不大于 1；
- max-iter 非正或迭代未收敛；
- 图或 Markov 矩阵出现非有限值、负值或空列；
- 吸引子无法覆盖所有因子；
- 输入曲线审计失败或输出目录不安全。

固定输入、Train 区间和参数后，图、转移矩阵、社区与代表因子均应确定性复现。

## 复杂度与方法对比

- 稠密图和 Markov 矩阵占用 `O(N²)` 内存。
- 矩阵幂最坏可达到近似 `O(N³)` 每轮；阈值稀疏性会影响实际计算。
- 与 Leiden 的模块度优化不同，MCL 使用流量扩张和膨胀形成社区。
- 与层次聚类不同，MCL 不需要预先指定簇数，但社区数对 threshold 和 inflation 敏感。
- 与 Affinity Propagation 不同，MCL 的代表因子在社区形成后另行选择。

完整数学和实现映射见 [算法说明](references/algorithm.md)。

## 研究披露

- 数据来源：仅使用公开、用户提供或已获授权的数据，并记录数据血缘。
- 假设：披露时间语义、候选池、因子方向、图阈值、正边规则和孤立点策略。
- 参数：保存 threshold、expansion、inflation、迭代上限、剪枝、容差和 Train 边界。
- 限制：披露图稀疏敏感性、计算复杂度、样本依赖和未测试环境。
- 风险边界：所有结果仅用于量化研究与教育，不构成投资建议或收益保证。

## 可运行实现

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

## 入口与状态

- `SKILL.md`：权威 Skill 指令与 QuantSkills frontmatter。
- `references/algorithm.md`：建图、MCL 公式、收敛、复杂度和实现映射。
- `references/protocol.md`：时间边界、输入审计和输出验收。
- `scripts/README.md`：CLI 快速参考。
- Catalog：`02.factor-selection`
- Workflow：`factor-screening`
- Validation：`runnable`
- License：`GPL-3.0-only`

