# supply-chain-agents

[![CI](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

`bullwhip-bench` simulates how goods reach Fuerteventura through a port hub on Gran Canaria, on discrete and unreliable sailings, and measures what the second sea leg does to stockouts, cost and order amplification under classical and LLM ordering policies.

## Question

A retailer on a non-capital Canary island is supplied twice over water: mainland to a capital-island hub, then hub to the island. I ask how much this double insularity raises retailer stockout days, cost and the bullwhip effect compared with the same chain without the inter-island leg, which policies contain it, and whether a small local LLM agent per stage orders better or worse than tuned base-stock.

Pre-registered primary metric: retailer stockout days per year, double-insular chain minus control chain, paired by seed, under seasonal demand and base sailing reliability, tested per policy with a Wilcoxon signed-rank test and reported with the matched-pairs rank-biserial correlation and a 95 % bootstrap CI of the median difference.

## Result

With tuned policies the second leg costs money, not service. Under tuned base-stock, retailer stockout days barely move: the double-insular retailer is out of stock on 34.7 days a year against 33.2 in the control. The median paired difference is 1.5 days, 95 % CI [-1.0, 4.0], Wilcoxon p = 0.091, r = 0.36, over 30 seeds. Annual cost rises from 25,466 to 34,526, about 36 %. That rise includes the holding and order costs of the extra distributor stage, so it is the cost of the whole extra echelon, not of the sailing alone.

The bullwhip effect appears only when policies forecast. Base-stock passes demand through unchanged, with a hub bullwhip ratio of 1.0 in both chains. A 14-day moving-average order-up-to rule amplifies variance 6.3-fold at the hub of the double-insular chain against 3.5-fold in the control. Sharing point-of-sale data cuts that to 2.0 and 1.9.

Seasonal demand, reliability scale 1, 30 evaluation seeds per cell; mean ± standard deviation across seeds:

| Policy | Retailer stockout days, double | Control | Median difference [95 % CI] | Wilcoxon p | Rank-biserial r | Hub bullwhip, double | Control |
|---|---|---|---|---|---|---|---|
| Tuned base-stock | 34.7 ± 6.9 | 33.2 ± 6.6 | 1.5 [-1.0, 4.0] | 0.091 | 0.36 | 1.0 ± 0.0 | 1.0 ± 0.0 |
| Tuned (s, S), fixed order cost 10 | 34.8 ± 5.4 | 36.1 ± 7.5 | -2.0 [-5.5, 2.5] | 0.26 | -0.24 | 20.5 ± 1.4 | 15.8 ± 1.3 |
| Sterman anchoring and adjustment | 0.0 ± 0.0 | 0.1 ± 0.3 | 0.0 [0.0, 0.0] | 0.046 | -1.00 | 3.3 ± 0.6 | 2.3 ± 0.3 |
| Moving-average order-up-to, local | 10.7 ± 4.2 | 22.0 ± 6.4 | -11.0 [-12.0, -8.5] | 1.7e-06 | -1.00 | 6.3 ± 0.3 | 3.5 ± 0.1 |
| Moving-average order-up-to, shared POS | 15.1 ± 5.4 | 20.6 ± 5.8 | -6.0 [-6.5, -4.0] | 5.3e-06 | -1.00 | 2.0 ± 0.1 | 1.9 ± 0.1 |
| Random within bounds (floor) | 168.9 ± 139.1 | 180.1 ± 120.1 | -5.0 [-112.0, 48.5] | 0.61 | -0.11 | 6.3 ± 0.5 | 6.3 ± 0.6 |
| Local LLM agent, local information | pending | pending | pending | pending | pending | pending | pending |
| Local LLM agent, shared POS | pending | pending | pending | pending | pending | pending | pending |

Source: [`results/headline/headline.md`](results/headline/headline.md), with every cell, metric and reliability scale in [`summary.csv`](results/headline/summary.csv), [`chain_comparison.csv`](results/headline/chain_comparison.csv) and [`policy_comparison.csv`](results/headline/policy_comparison.csv).

Against tuned base-stock on cost, in the same cell and chain, only (s, S) is cheaper: by a median 1,533 per year in the double-insular chain (CI [-1,675, -1,272]) and 1,005 in the control. Sterman's rule holds so much stock that it never runs out, at roughly twice the cost.

Where the forecasting policies show fewer stockouts in the double-insular chain, the reason is the extra stage: the distributor holds stock one truck day from the retailer. The difference changes sign as sailings get less reliable (figure below), so I do not read it as a benefit of insularity.

![Retailer stockout days](docs/figures/stockout_days.png)
![Bullwhip ratio by stage](docs/figures/bullwhip_by_echelon.png)
![Sensitivity to sailing reliability](docs/figures/reliability_sensitivity.png)
![Order trajectories](docs/figures/order_trajectories.png)

## Try it

```bash
uv sync
uv run bullwhip-bench run --config configs/smoke.yaml
uv run bullwhip-bench analyse --run-dir runs/smoke
```

The smoke run takes a few seconds on a laptop CPU, with no network and no model. It covers every policy, both chains and both demand processes on 3 seeds and 35 days, and uses a deterministic stub in place of the LLM. It writes `episodes.csv`, `tuning.csv`, `trajectories.csv.gz`, the resolved `config.yaml` and `run.json` (git SHA, seed, package versions) to `runs/smoke/`. `analyse` adds the summary and comparison tables, `headline.md` and four figures. `uv run bullwhip-bench --help` and each subcommand's `--help` document every option, and `uv run bullwhip-bench list-policies` lists the registry.

A policy of your own plugs in by file path or import path, without touching the package:

```bash
uv run bullwhip-bench run --config configs/smoke.yaml --policies base_stock,examples/order_what_arrives.py:OrderWhatArrives
```

The class takes a `PolicyContext` and implements `reset(n_episodes)` and `decide(observation) -> orders`; [`examples/order_what_arrives.py`](examples/order_what_arrives.py) is the whole contract in twenty lines.

## How this differs from LLM inventory benchmarks

LLM ordering agents have been studied in the MIT Beer Game ([Long et al., arXiv:2605.17036](https://arxiv.org/abs/2605.17036)), in behavioural-bias benchmarks ([AIM-Bench, arXiv:2508.11416](https://arxiv.org/abs/2508.11416)), against OR methods and humans ([Baek et al., arXiv:2602.12631](https://arxiv.org/abs/2602.12631)), as zero-shot multi-agent systems ([InvAgent, arXiv:2407.11384](https://arxiv.org/abs/2407.11384), code at [zefang-liu/InvAgent](https://github.com/zefang-liu/InvAgent)), and in a Gymnasium benchmark of inventory controllers ([gym-invmgmt, arXiv:2605.11355](https://arxiv.org/abs/2605.11355)). Those settings use period-based lead times. This repository models the mechanism that matters for an island: goods wait on a dock for a weekday sailing that may be cancelled or late, on two legs in series, with demand following measured tourism. Every policy, the LLM agent included, is compared with tuned base-stock on identical seeds, and the LLM run replays offline from a committed cache. In a short literature search I did not find a bullwhip study set in an archipelago.

## Model

```mermaid
flowchart LR
    S[Mainland supplier, unlimited] -- "mainland sailing: Tue, Sat; 2 days" --> H[Port hub, Gran Canaria]
    H -- "inter-island sailing: daily; 1 day" --> D[Distributor, Fuerteventura]
    D -- "truck: daily; 1 day" --> R[Retailer, Fuerteventura]
    H -. "control chain: truck, daily; 1 day" .-> R
```

Each day, shipments due today arrive and every stage sees its demand: customer demand at the retailer, otherwise the order its downstream stage placed one day earlier. Each stage ships what stock allows and backlogs the rest. Shipped goods wait on the dock of their leg until the next scheduled sailing. A cancelled sailing leaves its load for the next one, and a late sailing arrives 1 or 2 days late. Holding and backorder costs are charged on end-of-day stock and backlog, and each order placed costs a fixed fee. The control chain is the same chain with the distributor and the inter-island leg removed. Demand, mainland sailings and the truck draw from random streams that both chains share under one seed, so every comparison is paired.

Each episode is 56 warm-up days plus 364 measured days, starting on 1 January. Daily demand is Poisson with a mean of 20 units, scaled by a monthly index from ISTAC tourist arrivals in Fuerteventura, 2023 to 2025. The flat control process keeps the mean at 20.

### Assumptions and their sources

| Parameter | Value | Source |
|---|---|---|
| Monthly demand index | from 36 months of tourists received, Fuerteventura | ISTAC indicator `TURISTAS`, island ES704, [`data/README.md`](data/README.md) |
| Mainland sailings | Tuesday and Saturday, 2 days in transit | assumed, informed by operator and aggregator pages (Cádiz or Huelva to Las Palmas in 33 to 40 h) |
| Inter-island sailings | daily, 1 day in transit | assumed, informed by aggregator timetables for Las Palmas to Puerto del Rosario |
| Cancellations and delays | mainland 2 % cancelled, 10 % late by 1 or 2 days; inter-island 4 % cancelled, 10 % late by 1 day | assumed, no open source found; swept with scales 0, 1 and 3 |
| Order information delay | 1 day on every leg | assumed |
| Costs per unit-day | holding 1.0, 0.8, 0.6; backorder 9, 3, 3 (retailer, distributor, hub) | assumed |
| Fixed order cost | 10 per order at every stage | assumed; see [`docs/decisions.md`](docs/decisions.md) |

Every source check, with its date, and every design choice are in [`docs/decisions.md`](docs/decisions.md).

### Policies

Tuned policies are tuned per cell by batched coordinate search on 20 tuning seeds that never overlap the 30 evaluation seeds: 4 rounds, 9 candidates per coordinate, all candidates on the same episodes. [`tuning.csv`](results/headline/tuning.csv) lists the parameters found and the episodes simulated. A unit test checks that tuned single-stage base-stock lands within one unit of the Poisson critical-ratio quantile.

- **Base-stock**: order up to a level of inventory position per stage.
- **(s, S)**: below a reorder point, order up to a level ([Scarf 1960](#references)); differs from base-stock through the fixed order cost.
- **Sterman**: anchoring and adjustment with smoothing 0.36, stock adjustment 0.26, supply-line weight 0.34 and a desired stock of 4 days of demand; not tuned.
- **Moving-average order-up-to**: order up to a tuned number of days of a 14-day moving average, either of incoming orders (local) or of retail demand (shared point of sale, after Chen et al. 2000).
- **Random**: uniform between 0 and twice mean demand.
- **LLM agent**: one chat-model call per stage and day. The model answers `{"order": N}` under a JSON schema. A malformed or out-of-bounds reply takes tuned base-stock's order and is counted as a fallback.

## Reproducing

```bash
uv run bullwhip-bench run --config configs/headline.yaml
uv run bullwhip-bench analyse --run-dir results/headline --figures-dir docs/figures
```

The classical grid covers 2 chains, 2 demand processes, 3 reliability scales, 6 policies and 30 seeds. It took about 85 s on an 8-core laptop CPU that was busy with other work; two consecutive runs produced byte-identical files. `bullwhip-bench fetch-tourism` re-downloads the ISTAC series.

The LLM rows come from:

```bash
ollama pull hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M
uv run bullwhip-bench run --config configs/llm_headline.yaml
```

That run makes about 21,000 model calls: 420 days times 3 stages in the double-insular chain and 2 in the control, 5 seeds, 2 information regimes. On my CPU one call took 50 to 86 s, mostly generating 8 output tokens at 5 to 6 s per token while other jobs shared the machine. At that rate the run takes about 12 days. If generation reached 2 tokens per second on an idle CPU, about 9 s per call, it would take about 52 hours. Replies go into `data/llm_cache/llm_headline.jsonl`, so the run can be stopped and resumed, and once recorded it replays offline with `--cache-mode replay`.

A four-call demo shows the whole LLM path with the real model and needs neither Ollama nor the network:

```bash
uv run bullwhip-bench run --config configs/llm_replay.yaml
```

It replays [`data/llm_cache/llm_replay.jsonl`](data/llm_cache/llm_replay.jsonl), recorded on 2026-12-14 with Ollama 0.40.22: the control chain, two measured days, two stages. All four replies were valid JSON within bounds, so there were no fallbacks. The prompts averaged 239 tokens and the replies 8. Mean latency was 62.1 s per decision ([`results/llm_replay/episodes.csv`](results/llm_replay/episodes.csv)). Two days say nothing about ordering quality; the demo shows the plumbing and the cost per decision. To re-record it, add `--cache-mode record` with the model pulled.

## Limitations

- The double-insular chain adds a stage as well as a leg. The comparison measures both together, and the cost difference includes the distributor's own holding and order costs.
- Cancellation and delay rates are assumptions. No operator publishes them, and the sweep shows that some conclusions change sign between scales 1 and 3.
- Sailing calendars are assumptions informed by booking and aggregator pages; no operator publishes a machine-readable timetable. Puertos del Estado traffic statistics exist, but their terms forbid redistribution, so the model does not use them.
- The supplier has unlimited capacity, demand is Poisson, and there is no per-sailing freight cost.
- The moving-average policies tune their cover in whole days. A one-day change moves retailer stockouts by about ten days a year, and I suspect this coarseness drives the swings in the reliability sweep; I have not tested that.
- Sterman's parameters are fixed values typical of the subjects' fits in Sterman (1989), with a desired stock that I chose for daily periods.
- The LLM results are pending. The model is under the Qwen Research License (non-commercial use only).

## What did not work

- A fixed order cost of 50 made daily ordering fees about 70 % of tuned base-stock's cost. Every comparison against base-stock would then have been against a straw man, so I lowered it to 10.
- (s, S) tuning that started from an order quantity of one week stalled at a policy that cost more than base-stock, which (s, S) nearly contains as a special case. Starting from one day of demand fixed it.
- Generating with the local model on CPU ran at 5 to 6 s per token with or without the JSON-schema constraint, too slow for the full LLM grid within this round of work.

## References

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. *Management Science* 35(3).
- Lee, H. L., Padmanabhan, V., Whang, S. (1997). Information distortion in a supply chain: The bullwhip effect. *Management Science* 43(4).
- Scarf, H. (1960). The optimality of (S, s) policies in the dynamic inventory problem. In *Mathematical Methods in the Social Sciences*, Stanford University Press.
- Chen, F., Drezner, Z., Ryan, J. K., Simchi-Levi, D. (2000). Quantifying the bullwhip effect in a simple supply chain: The impact of forecasting, lead times, and information. *Management Science* 46(3).
- Qwen Team (2024). Qwen2.5 Technical Report. arXiv:2412.15115.

Tourism data: Fuente: Instituto Canario de Estadística (ISTAC), indicator `TURISTAS`, retrieved 2026-12-14. ISTAC does not endorse this project.

## Citation and licence

Cite with [`CITATION.cff`](CITATION.cff). Code under the MIT licence, see [`LICENSE`](LICENSE).
