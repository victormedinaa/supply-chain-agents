# supply-chain-agents

[![CI](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/victormedinaa/supply-chain-agents/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

A simulation benchmark, `bullwhip-bench`, that measures how much the double insularity of a non-capital Canary island amplifies order variability and stockouts.

Status: foundation only. The package, config validation, run provenance and CI exist. The simulator, the policies and every result below do not exist yet.

## The question

Goods reach a non-capital Canary island in two sea legs: mainland to a port hub on Gran Canaria or Tenerife, then hub to the destination island. Each leg sails on a weekly calendar, sailings are delayed or cancelled, and retail demand follows tourism. I want to know how much larger order amplification, cost and retailer stockout days are in that chain than in the same chain without the inter-island leg, which inventory policies contain the difference, and whether a small local LLM agent ordering at each echelon does better or worse than a tuned base-stock policy.

## Headline result

| Policy | Retailer stockout days, double vs single insular | Bullwhip ratio at the hub | Bullwhip ratio at the distributor |
|---|---|---|---|
| Tuned base-stock | pending | pending | pending |
| (s, S) with fixed order cost | pending | pending | pending |
| Sterman anchoring and adjustment | pending | pending | pending |
| Shared point-of-sale base-stock | pending | pending | pending |
| Local LLM agent | pending | pending | pending |

No number appears here until a committed script produces it into `results/`.

## Run it

```bash
uv sync
uv run bullwhip-bench smoke --config configs/smoke.yaml
```

The smoke command validates the YAML config and writes two files to `runs/smoke/`: `config.yaml`, the resolved config, and `run.json`, with the seed, git SHA, a dirty-tree flag and package versions. `uv run bullwhip-bench smoke --help` lists the options.

Checks, as CI runs them:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```

## Planned model

```mermaid
flowchart LR
    S[Mainland supplier] -- sailing --> H[Port hub, capital island]
    H -- sailing --> D[Distributor, non-capital island]
    D --> R[Retailer]
    H -. control chain .-> R
```

The control chain serves the retailer straight from the hub. Both chains will see the same demand and mainland sailing draws under a seed, so the comparison isolates the inter-island leg. Sailing delay and cancellation rates have no open source that I know of; they will be config values labelled assumed, with a sensitivity sweep.

## Related work

The comparison with published LLM beer-game studies and with work on island supply chains is written after I have read and checked those sources. Until then this section makes no claim.

## Limitations

Nothing is measured yet. The repository started as an automotive multi-agent demo; I deleted it because it had no inventory dynamics or measurable decisions, and the git history keeps it.

## References

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. *Management Science* 35(3).
- Lee, H. L., Padmanabhan, V., Whang, S. (1997). Information distortion in a supply chain: The bullwhip effect. *Management Science* 43(4).
- Chen, F., Drezner, Z., Ryan, J. K., Simchi-Levi, D. (2000). Quantifying the bullwhip effect in a simple supply chain: The impact of forecasting, lead times, and information. *Management Science* 46(3).

## Citation and licence

Cite with [`CITATION.cff`](CITATION.cff). MIT licence, see [`LICENSE`](LICENSE).
