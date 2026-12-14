# supply-chain-agents

[![CI](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

`bullwhip-bench` simulates how goods reach Fuerteventura through a port hub on Gran Canaria, on discrete and unreliable sailings, and measures what the second sea leg does to stockouts, cost and order amplification under classical and LLM ordering policies.

## Question

A retailer on a non-capital Canary island is supplied twice over water: mainland to a capital-island hub, then hub to the island. I ask how much this double insularity raises retailer stockout days, cost and the bullwhip effect compared with the same chain without the inter-island leg, which policies contain it, and whether a small local LLM agent per stage orders better or worse than tuned base-stock.

Going from one sea leg to two changes two things at once: the island needs its own stock point (a distributor), and that stock point is fed by an unreliable sailing. Three chains run on identical seeds separate the two:

| Chain | Stages | Hub to retailer |
|---|---|---|
| Single-insular control (`control`) | hub, retailer | daily truck |
| Stage-matched land control (`land_control`) | hub, distributor, retailer | daily truck to a distributor on the hub island, then daily truck |
| Double-insular (`double_insular`) | hub, distributor, retailer | daily sailing to Fuerteventura, then daily truck |

*Extra stage* is land control minus single-insular control; *sea leg* is double-insular minus land control. Their mean differences add up to the total, double-insular minus single-insular.

Pre-registered primary metric: retailer stockout days per year, double-insular chain minus single-insular control, paired by seed, under seasonal demand and base sailing reliability, tested per policy with a Wilcoxon signed-rank test and reported with the matched-pairs rank-biserial correlation r and a 95 % bootstrap CI of the median difference. The decomposition and annual cost use the same tests.

## Result

Most of what double insularity costs comes from the extra stock point, not from the sailing. Under tuned base-stock, the double-insular chain costs a median 8,994 a year more than the single-insular control. The extra stage accounts for 7,270 of it and the sea leg for 1,670, both with p = 1.9e-09 and r = 1.00 over 30 paired seeds. In means, the sea leg is 1,591 of 9,060, or 18 %. Neither part moves retailer stockout days by a detectable amount under base-stock.

Seasonal demand, base reliability, 30 seeds; paired differences, median with 95 % bootstrap CI, Wilcoxon p, rank-biserial r:

| Policy | Contrast | Stockout days per year | p | r | Annual cost | p | r |
|---|---|---|---|---|---|---|---|
| Tuned base-stock | total | 1.5 [-1.0, 4.0] | 0.091 | 0.36 | 8,994 [8,673, 9,250] | 1.9e-09 | 1.00 |
| | extra stage | 0.5 [-1.5, 2.5] | 0.53 | 0.14 | 7,270 [7,120, 7,841] | 1.9e-09 | 1.00 |
| | sea leg | 1.0 [-2.0, 4.0] | 0.21 | 0.27 | 1,670 [1,283, 1,939] | 1.9e-09 | 1.00 |
| Tuned (s, S), fixed order cost 10 | total | -2.0 [-5.5, 2.5] | 0.26 | -0.24 | 8,435 [8,277, 9,088] | 1.9e-09 | 1.00 |
| | extra stage | -6.0 [-7.5, -2.0] | 0.00029 | -0.77 | 6,747 [6,233, 7,066] | 1.9e-09 | 1.00 |
| | sea leg | 3.0 [1.0, 4.5] | 0.00018 | 0.82 | 1,944 [1,649, 2,302] | 1.7e-06 | 1.00 |
| Moving-average order-up-to, local | total | -11.0 [-12.0, -8.5] | 1.7e-06 | -1.00 | 10,285 [10,060, 10,978] | 1.9e-09 | 1.00 |
| | extra stage | -14.5 [-16.0, -12.5] | 1.7e-06 | -1.00 | 10,046 [9,664, 10,488] | 1.9e-09 | 1.00 |
| | sea leg | 4.0 [3.0, 5.0] | 2.4e-06 | 1.00 | 338 [276, 494] | 3.1e-07 | 0.93 |
| Moving-average order-up-to, shared POS | total | -6.0 [-6.5, -4.0] | 5.3e-06 | -1.00 | 9,651 [9,317, 9,956] | 1.9e-09 | 1.00 |
| | extra stage | 1.0 [1.0, 3.0] | 0.027 | 0.47 | 9,767 [9,262, 10,083] | 1.9e-09 | 1.00 |
| | sea leg | -7.0 [-9.0, -6.5] | 1.7e-06 | -1.00 | -121 [-397, 397] | 0.78 | 0.06 |
| Sterman anchoring and adjustment | total | 0.0 [0.0, 0.0] | 0.046 | -1.00 | 25,215 [25,016, 25,311] | 1.9e-09 | 1.00 |
| | extra stage | 0.0 [0.0, 0.0] | 0.046 | -1.00 | 25,374 [25,260, 25,466] | 1.9e-09 | 1.00 |
| | sea leg | 0.0 [0.0, 0.0] | 1 | 0.00 | -200 [-247, -152] | 3.7e-09 | -1.00 |
| Local LLM agent, local and shared POS | all | pending | pending | pending | pending | pending | pending |

Source: [`results/headline/headline.md`](results/headline/headline.md), which also has the random floor, the chain means and mean differences; every scenario and metric is in [`chain_comparison.csv`](results/headline/chain_comparison.csv).

What the decomposition shows:

- **The sea leg costs service when policies forecast.** Under (s, S) and the local moving-average rule, the unreliable sailing adds a median 3 and 4 stockout days a year (r = 0.82 and 1.00). Under base-stock the 1-day median is not significant. The extra stage moves stockouts the other way for those two policies (-6 and -14.5 days), because the distributor holds stock one truck day from the retailer. That is why the total shows fewer stockouts in the double-insular chain under these policies: the stage hides the sailing.
- **The bullwhip effect comes from the stage, not the sea.** Hub bullwhip under the local moving-average rule is 6.3 in both three-stage chains against 3.5 in the single-insular control; the sea-leg contrast is 0.00 [0.00, 0.00]. The same holds for (s, S), 20.5 and 20.5 against 15.8. Sharing point-of-sale data keeps every chain near 2.
- **At perfect reliability the sea leg vanishes.** With the reliability scale at 0, the sea and land legs are identical and every sea-leg contrast is exactly 0, a built-in check. At scale 3 the sea leg adds a median 17 stockout days under the local moving-average rule and 2 under base-stock ([`chain_comparison.csv`](results/headline/chain_comparison.csv)).
- **One result I do not trust.** Under shared-POS order-up-to the sea leg removes 7 stockout days. That policy tunes its cover in whole days, which I suspect is too coarse, so I treat this as a possible tuning artefact until a finer search settles it.

Against tuned base-stock on cost, only (s, S) is cheaper: by a median 1,533 a year in the double-insular chain (CI [-1,675, -1,272]), 1,877 in the land control and 1,005 in the single-insular control ([`policy_comparison.csv`](results/headline/policy_comparison.csv)). Sterman's rule holds so much stock that it almost never runs out, at about twice the cost.

![Chain decomposition](docs/figures/chain_decomposition.png)

### Sensitivity to the assumed order fee

I reran the headline scenario with the fixed order cost at 10, 25 and 50, retuning every policy at each fee ([`results/order_cost_sensitivity/order_cost_sensitivity.md`](results/order_cost_sensitivity/order_cost_sensitivity.md)). The cost ranking of the six classical policies is the same at every fee in all three chains: (s, S), base-stock, shared-POS order-up-to, local order-up-to, Sterman, random. Every base-stock contrast keeps its direction and significance. Under base-stock the sea leg's cost stays at 1,670, because both three-stage chains order daily and pay the same fees; the extra stage's cost grows with the fee, from 82 % of the mean total at 10 to 93 % at 50. Two stockout findings do depend on the fee: the (s, S) sea-leg effect (+3.0 days, p = 0.00018 at 10) turns into -3.5 days with p = 0.51 at 50, and the shared-POS extra-stage effect flips from +1.0 to -10.0 days. At 50, order fees are 70 % of tuned base-stock's cost in the double-insular chain, which is why I use 10 ([`docs/decisions.md`](docs/decisions.md)).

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

The smoke run takes a few seconds on a laptop CPU, with no network and no model. It covers every policy, all three chains and both demand processes on 3 seeds and 35 days, and uses a deterministic stub in place of the LLM. It writes `episodes.csv`, `tuning.csv`, `trajectories.csv.gz`, the resolved `config.yaml` and `run.json` (git SHA, seed, package versions) to `runs/smoke/`. `analyse` adds the summary and comparison tables, `headline.md` and five figures. `uv run bullwhip-bench --help` and each subcommand's `--help` document every option, and `uv run bullwhip-bench list-policies` lists the registry.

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
    H -. "land control: truck, daily; 1 day" .-> L[Distributor, Gran Canaria]
    L -. "truck: daily; 1 day" .-> R2[Retailer, Gran Canaria]
    H -. "single-insular control: truck, daily; 1 day" .-> R2
```

Each day, shipments due today arrive and every stage sees its demand: customer demand at the retailer, otherwise the order its downstream stage placed one day earlier. Each stage ships what stock allows and backlogs the rest. Shipped goods wait on the dock of their leg until the next scheduled sailing. A cancelled sailing leaves its load for the next one, and a late sailing arrives 1 or 2 days late. Holding and backorder costs are charged on end-of-day stock and backlog, and each order placed costs a fixed fee. The single-insular control removes the distributor and the inter-island leg, so the hub serves a retailer on its own island by truck. The land control keeps the distributor but on the hub island, so a truck replaces the sailing; it uses the same distributor costs. All three retailers face the same Fuerteventura demand. Demand, mainland sailings and the local truck draw from random streams that all three chains share under one seed, so every comparison is paired.

Each episode is 56 warm-up days plus 364 measured days, starting on 1 January. Daily demand is Poisson with a mean of 20 units, scaled by a monthly index from ISTAC tourist arrivals in Fuerteventura, 2023 to 2025. The flat control process keeps the mean at 20.

### Assumptions and their sources

| Parameter | Value | Source |
|---|---|---|
| Monthly demand index | from 36 months of tourists received, Fuerteventura | ISTAC indicator `TURISTAS`, island ES704, [`data/README.md`](data/README.md) |
| Mainland sailings | Tuesday and Saturday, 2 days in transit | assumed, informed by operator and aggregator pages (Cádiz or Huelva to Las Palmas in 33 to 40 h) |
| Inter-island sailings | daily, 1 day in transit | assumed, informed by aggregator timetables for Las Palmas to Puerto del Rosario |
| Cancellations and delays | mainland 2 % cancelled, 10 % late by 1 or 2 days; inter-island 4 % cancelled, 10 % late by 1 day | assumed, no open source found; swept with scales 0, 1 and 3 |
| Land leg (land control only) | daily, 1 day in transit, never cancelled, 2 % of trips 1 day late | assumed |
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

Every run below took under two minutes with `OMP_NUM_THREADS=2` on an 8-core laptop CPU that was busy with other work, and every `run.json` records the commit and a clean tracked tree.

```bash
uv run bullwhip-bench run --config configs/headline.yaml
uv run bullwhip-bench analyse --run-dir results/headline --figures-dir docs/figures
```

The classical grid covers 3 chains, 2 demand processes, 3 reliability scales, 6 policies and 30 seeds. It took 108 s, and a second run produced byte-identical `episodes.csv`, `tuning.csv` and `trajectories.csv.gz`. `bullwhip-bench fetch-tourism` re-downloads the ISTAC series.

The order-fee sensitivity runs the seasonal, base-reliability scenario at three fees, about 20 s each:

```bash
for fee in 10 25 50; do
  uv run bullwhip-bench run --config configs/order_cost_$fee.yaml
  uv run bullwhip-bench analyse --run-dir results/order_cost_sensitivity/order_cost_$fee
done
uv run bullwhip-bench compare-order-costs \
  --run-dirs results/order_cost_sensitivity/order_cost_{10,25,50} \
  --output-dir results/order_cost_sensitivity
```

### The LLM agent

The agent runs [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), Q4_K_M quantisation, through Ollama. Its model card and LICENSE file are Apache-2.0 (checked 2026-12-14). The LLM rows come from:

```bash
ollama pull hf.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M
uv run bullwhip-bench run --config configs/llm_headline.yaml
```

That grid is deliberately small: seasonal demand, base reliability, the double-insular chain and the single-insular control, local versus shared point-of-sale information, 10 seeds each, with tuned base-stock on the same seeds as the paired baseline. It leaves out the land control, so it can fill the total contrast but not its decomposition. It makes 42,000 model calls: 420 days times 5 stages (3 + 2) times 10 seeds times 2 regimes. The four recorded demo calls averaged 43.4 s each on my shared CPU, almost all of it generating 8 output tokens, so the grid would take about 21 days here. Replies go into `data/llm_cache/llm_headline.jsonl`, so the run can be stopped and resumed, and once recorded it replays offline with `--cache-mode replay`.

A four-call demo shows the whole LLM path with the real model and needs neither Ollama nor the network:

```bash
uv run bullwhip-bench run --config configs/llm_replay.yaml
```

It replays [`data/llm_cache/llm_replay.jsonl`](data/llm_cache/llm_replay.jsonl), recorded on 2026-12-14 with the 1.5B model and Ollama 0.40.22: the single-insular control, two measured days, two stages. All four replies were valid JSON within bounds, so there were no fallbacks. The prompts averaged 239 tokens and the replies 8, and mean latency was 43.4 s per decision ([`results/llm_replay/episodes.csv`](results/llm_replay/episodes.csv)). Two days say nothing about ordering quality; the demo shows the plumbing and the cost per decision. To re-record it, add `--cache-mode record` with the model pulled.

## Limitations

- The land control is a counterfactual: a distributor one truck day from the hub on the same island. The decomposition is only as good as the assumption that this truck leg is the right reference for "the same stage without the sea".
- Cancellation and delay rates are assumptions. No operator publishes them, and the sweep shows that some conclusions change sign between reliability scales 1 and 3.
- Sailing calendars are assumptions informed by booking and aggregator pages; no operator publishes a machine-readable timetable. Puertos del Estado traffic statistics exist, but their terms forbid redistribution, so the model does not use them.
- The supplier has unlimited capacity, demand is Poisson, and no leg carries a freight cost, so the sea leg's cost here is only the inventory it induces.
- The moving-average policies tune their cover in whole days. I suspect this coarseness drives the swings in the reliability sweep and the shared-POS sea-leg result; I have not tested that.
- Stockout-day contrasts of (s, S) and shared-POS order-up-to depend on the assumed fixed order cost; base-stock's do not.
- Sterman's parameters are fixed values typical of the subjects' fits in Sterman (1989), with a desired stock that I chose for daily periods.
- The LLM results are pending.

## What did not work

- A fixed order cost of 50 made order fees 70 % of tuned base-stock's cost in the double-insular chain (67 % in the single-insular control), and (s, S) then beat base-stock by a median 26,337 a year. Every comparison against base-stock would have been against a straw man, so I use 10, where fees are 32 % ([`order_cost_sensitivity.md`](results/order_cost_sensitivity/order_cost_sensitivity.md)).
- (s, S) tuning that started from an order quantity of one week stalled at a policy that cost more than base-stock, which (s, S) nearly contains as a special case. Starting from one day of demand fixed it.
- The 3B Qwen model generated at 5 to 6 s per token on this CPU, and the 1.5B model at about 4 s per token under similar load: both too slow for the LLM grid within this round of work.

## References

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. *Management Science* 35(3).
- Lee, H. L., Padmanabhan, V., Whang, S. (1997). Information distortion in a supply chain: The bullwhip effect. *Management Science* 43(4).
- Scarf, H. (1960). The optimality of (S, s) policies in the dynamic inventory problem. In *Mathematical Methods in the Social Sciences*, Stanford University Press.
- Chen, F., Drezner, Z., Ryan, J. K., Simchi-Levi, D. (2000). Quantifying the bullwhip effect in a simple supply chain: The impact of forecasting, lead times, and information. *Management Science* 46(3).
- Qwen Team (2024). Qwen2.5 Technical Report. arXiv:2412.15115.

Tourism data: Fuente: Instituto Canario de Estadística (ISTAC), indicator `TURISTAS`, retrieved 2026-12-14. ISTAC does not endorse this project.

## Citation and licence

Cite with [`CITATION.cff`](CITATION.cff). Code under the MIT licence, see [`LICENSE`](LICENSE).
