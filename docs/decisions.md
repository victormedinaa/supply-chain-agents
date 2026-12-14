# Design decisions

## Start the package from scratch

Context: the repository held an automotive six-department demo built on LangGraph, with stub agents, no inventory model and imports that failed as documented.
Options: adapt its modules, or delete them and start a new package.
Choice: delete. None of the demo code models orders, inventory, lead times or costs, so adapting it would keep names and structure that mislead.
Consequence: the history keeps the demo; the tree holds only `bullwhip_bench`.

## Standard-library argparse for the CLI

Context: the CLI needs subcommands and `--help` text for every option.
Options: argparse, click, typer.
Choice: argparse. It covers the need without a dependency.
Consequence: help text is written by hand in `build_parser`.

## Islands as closed enums in the config

Context: the hub must be a capital island and the destination a non-capital one.
Options: free strings checked later, or enums validated at load time.
Choice: two `StrEnum`s, `CapitalIsland` and `NonCapitalIsland`.
Consequence: a misspelt or swapped island fails when the config loads.

## Git state read from the package directory

Context: `run.json` records the git SHA of the code that ran.
Options: the caller's working directory, or the directory of the installed package.
Choice: the package directory, so running the CLI from elsewhere still records this repository's commit. Outside a git checkout, for example from a wheel, `git` is `null`.
Consequence: the dirty flag ignores untracked files; it reports modified tracked files only.

## Data sources, verified on 2026-12-14

**ISTAC tourism series.** Endpoint `https://datos.canarias.es/api/estadisticas/indicators/v1.0/indicators/TURISTAS/data?representation=GEOGRAPHICAL[ES704],MEASURE[ABSOLUTE]&granularity=TIME[MONTHLY]`. Plain HTTPS GET, JSON, no key. Observations are one flat list in row-major order of the response's `format` field (GEOGRAPHICAL, TIME, MEASURE); missing months come as `null` or `"."`. Island codes from the indicator metadata: Fuerteventura ES704, Gran Canaria ES705, La Palma ES707, Lanzarote ES708, Tenerife ES709. La Gomera and El Hierro have no series in this indicator. Indicator `lastUpdate`: 2026-12-02. Rate limits: no number published; the legal notice reserves the right to limit repeated requests from one origin, so the CLI makes one request per download. Licence: the ISTAC legal notice (<https://www.gobiernodecanarias.org/istac/aviso_legal.html>) allows commercial and non-commercial reuse, including modification, under Ley 37/2007; it requires the attribution "Fuente: Instituto Canario de Estadística (ISTAC)", the last-update date where shown, and no implied endorsement. I did not find an explicit CC BY 4.0 statement. I commit the 36-month Fuerteventura series and the raw response as a test fixture, with attribution in `data/README.md`.

**Sailing schedules.** The operators publish booking forms, not machine-readable timetables. Fred. Olsen's route page (<https://www.fredolsen.es/en/routes>) gives Huelva to Gran Canaria in 33 or 40 h and Gran Canaria to Fuerteventura in 2 h, without frequencies. Naviera Armas pages now redirect to Baleària Canarias booking pages; the Baleària timetable page answered 403. Ferry aggregators report about two mainland sailings a week from Cádiz to Las Palmas (35 to 39 h) plus about three from Huelva, and a roughly daily overnight sailing Las Palmas to Puerto del Rosario (about 6 h); these figures conflict between aggregators and I treat them as unverified. Boluda advertises a "daily" Cádiz to Canarias freight service without transit times. So every route value in `RoutesConfig` is an assumption informed by these pages: mainland sailings on Tuesday and Saturday with 2 days in transit, inter-island sailings every day with 1 day, a daily local truck with 1 day.

**Port statistics.** Puertos del Estado publishes monthly traffic statistics as PDF and XLS (<https://www.puertos.es/datos/estadisticas/mensuales>, catalogued at <https://datos.gob.es/en/catalogo/ea0001277-estadisticas-mensuales-de-trafico-portuario>). Its legal notice limits use to download and private use and requires express authorisation for redistribution, so the repository neither commits nor depends on that data.

**Cancellation and delay rates.** No open source found. The base values (mainland: 2 % cancelled, 10 % late by 1 to 2 days; inter-island: 4 % cancelled, 10 % late by 1 day) are assumptions, and the experiment sweeps them with a reliability scale of 0 (perfect), 1 (base) and 3.

**Stockpyl.** Version 1.0.2 (2025-05-02) is MIT per PyPI and its LICENSE file; 1.0.0 and 1.0.1 were GPLv3. I do not depend on it: the single-stage base-stock check uses the closed-form Poisson critical-ratio quantile from SciPy.

## Daily periods with discrete sailings

Context: the beer game's weekly period hides the sailing calendar, which is the mechanism under study.
Options: weekly periods with lead times in weeks, or daily periods with a weekday calendar per leg.
Choice: daily periods. A shipment waits on the dock until the next scheduled sailing of its leg; a cancelled sailing leaves the load for the next one; a late sailing adds a uniform 1 to `max_delay_days` days.
Consequence: an episode is 56 warm-up days plus 364 measured days, and policies decide every day even when no sailing leaves.

## Control chain and the primary comparison (to be confirmed by the author)

Context: the brief reads "stockout days at the non-capital island compared with the capital island" as a chain comparison.
Options: compare the destination-island retailer with a retailer on the hub island in one network, or compare two chains on identical demand.
Choice: two chains on identical seeds. The double-insular chain is supplier, hub, distributor, retailer. The single-insular control removes the distributor and the inter-island leg: the hub serves the retailer by daily truck. Demand, mainland sailings and the truck share their random streams across the chains.
Consequence: on its own, this difference mixes the extra leg with the extra stage. The stage-matched land control below separates them. The author should confirm this reading.

## Stage-matched land control

Context: the double-insular chain has one more stage than the single-insular control, so their difference cannot say whether the sea leg or the extra stock point drives it.
Options: drop the distributor from the double-insular chain (unrealistic, the island needs a local stock point); add a third chain with the same three stages and a land leg in place of the inter-island sailing; or model both islands in one network.
Choice: a third chain, `land_control`: supplier, hub, distributor and retailer, with the distributor on the hub island one truck day away. The land leg (`routes.land_trunk`) runs daily with 1 day in transit, is never cancelled and is 1 day late on 2 % of trips; all three values are assumed. The land distributor uses the same `costs.distributor` holding, backorder and fixed order costs as the island distributor, and no leg carries a freight cost, so the two three-stage chains differ only in the leg. The land leg draws from its own random stream; demand, mainland and local truck draws are shared by all three chains.
Consequence: the total contrast (double-insular minus control) splits into extra stage (land control minus control) and sea leg (double-insular minus land control). Mean differences add up exactly; medians need not. The reliability scale also multiplies the land leg's 2 % delay probability.

## Separate random streams per source

Context: paired comparisons need identical exogenous randomness across chains, reliability scales and policies.
Options: one generator per episode, or one generator per (episode, source).
Choice: `SeedSequence((root_seed, purpose, episode, stream))` per demand and per route; cancellation and delay uniforms are drawn for every day whatever the probabilities.
Consequence: raising the reliability scale only adds cancellations and delays, and tuning seeds (purpose 1) never coincide with evaluation seeds (purpose 2).

## Local model and serving runtime, checked on 2026-12-14

**Model.** `hf.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M` (1.1 GB in `ollama list`), served by Ollama 0.40.22. On 2026-12-14 the Hugging Face API listed `license:apache-2.0` for both `Qwen/Qwen2.5-1.5B-Instruct` and `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, and the GGUF repository's LICENSE file is the Apache License 2.0. I first used the 3B model; its card lists `qwen-research`, the Qwen Research License, non-commercial only, so I switched to 1.5B and re-recorded the replay demo. The repository does not redistribute weights; the replay cache stores model replies.
**Endpoint.** Ollama's `/v1/chat/completions` accepts `response_format` of type `json_schema` (passed to its grammar-constrained `format`), `seed` and `temperature`, and returns `usage.prompt_tokens` and `usage.completion_tokens` (Ollama source, `openai/openai.go`). The client falls back to a characters-divided-by-four token estimate when `usage` is absent.
**Speed.** On this machine (8 CPU cores, load average 5 to 10 from other jobs) the four recorded demo calls took 39 to 50 s each, 43.4 s on average ([`results/llm_replay/episodes.csv`](../results/llm_replay/episodes.csv)). A direct timing call through Ollama's native API spent 7.4 s on 254 prompt tokens and 34.2 s on 8 generated tokens, so generation dominates. The LLM grid therefore stays a pending run.

## One cached LLM call per stage and day

Context: the brief asks for one agent per echelon and a replayable run.
Options: one call per day for all stages, or one call per stage.
Choice: one call per stage and day, each with its own prompt, validated against `{"order": int}` with pydantic. A malformed or out-of-bounds reply takes tuned periodic base-stock's order for that stage and is counted. The replay key is the SHA-256 of template version, both prompts, model id, temperature, seed, token limit, schema and runtime version; a test fails if the template text changes without a version bump.
Consequence: a 420-day episode costs 1,260 calls in a three-stage chain and 840 in the single-insular control.

## Minimal LLM grid

Context: at about 43 s per call on this CPU, the brief's full LLM grid is out of reach.
Options: all three chains; the two chains of the primary comparison; the double-insular chain only.
Choice: `configs/llm_headline.yaml`: seasonal demand, base reliability, the double-insular chain and the single-insular control, `llm_local` and `llm_shared_pos`, 10 seeds each, with tuned periodic base-stock on the same 10 seeds as the paired baseline and fallback. The land control is left out; it would add 25,200 calls.
Consequence: 420 days x (3 + 2) stages x 10 seeds x 2 regimes = 42,000 calls, about 21 days at the measured 43.4 s per call. The LLM rows can fill the total contrast but not its decomposition.

## Base-stock reviewed on sailing-aligned days

Context: the brief asks for base-stock aware of the review period set by the sailing calendar. The first version ordered every day. At the hub that meant 364 orders a year against 104 mainland sailings; the 260 orders between sailings only waited on the dock and paid 2,600 a year in fees at 10 per order.
Options: keep daily review; tune a review period as a parameter; review each stage on the days whose order reaches the upstream stage on a sailing day of its inbound leg.
Choice: the third, as `periodic_base_stock`. `PolicyContext` carries the weekday of day 0, and `sailing_aligned_order_days` gives, per weekday and stage, whether an order placed that day arrives upstream after `order_delay_days` on a sailing weekday. The policy is the baseline of every policy contrast and the LLM fallback. Daily `base_stock` stays in the grids as a variant.
Consequence: in the headline run the periodic variant has the same stockouts and the same holding and backorder cost as daily base-stock, and costs exactly 2,600 less a year in every chain, because the goods leave on the same sailings either way. Its hub bullwhip ratio is 47.9 instead of 1.0, an effect of batching orders onto two days a week. (s, S) loses its cost advantage at a fee of 10.

## Cost contrasts without order fees

Context: under base-stock the distributor orders every day on both its sea and land legs, so the extra-stage cost contrast included 364 times the fee, 3,640 of a mean 7,469 at 10.
Options: report total cost only; report fees separately; add a fee-free contrast.
Choice: the analysis derives `inventory_cost = total_cost - order_fees` per episode and tests it like every other chain metric; the decomposition table shows stockout days, cost without fees and total cost.
Consequence: the README leads with the fee-free split: 3,829 extra stage and 1,591 sea leg in means, 71 % and 29 %.

## Fixed order cost of 10 per order

Context: the fixed cost is what separates (s, S) from base-stock. Periodic base-stock orders on every review day (twice a week at the hub, daily elsewhere), so its order fees grow in step with the fee.
Options: 0 (then (s, S) is redundant), 25, 50, or a value that matters without dominating.
Choice: 10 per order at every stage, with holding 1.0, 0.8 and 0.6 and backorder 9, 3 and 3 per unit-day at retailer, distributor and hub. All assumed. Order fees are 26 %, 47 % and 64 % of tuned periodic base-stock's cost in the double-insular chain at 10, 25 and 50 (20 %, 39 % and 56 % in the control). At 50, (s, S) beats periodic base-stock by a median 13,337 a year; at 10 it costs 1,067 more ([`results/order_cost_sensitivity/order_cost_sensitivity.md`](../results/order_cost_sensitivity/order_cost_sensitivity.md), `policy_ranking.csv`, `policy_contrasts.csv`).
Consequence: base-stock's stockout and fee-free contrasts are identical at every fee by construction, because it pays one fee per review day whatever its level, so the fee cannot change the tuned levels. The cost ranking is not fee-free: periodic base-stock is cheapest at 10, (s, S) at 50. Every (s, S) and shared-POS stockout contrast that changes sign or significance across fees is listed in the README. The decomposition table also reports cost without order fees, so the headline split does not rest on the assumed fee.

## Tuning budget and starting points

Context: base-stock must be tuned well enough that beating it means something.
Choice: coordinate search, 4 rounds, 9 candidates per coordinate, 20 tuning episodes, steps halving from half the starting value. Base-stock levels start at mean demand times (lead time + longest gap between sailings + 1 day). (s, S) starts at the same reorder points with an order quantity of one day of demand; starting at one week left it stuck above base-stock's cost.
Consequence: 2,160 simulated episodes per three-stage base-stock tuning. A single-stage test checks the tuned level against the Poisson critical-ratio quantile.

## Sterman parameters, checked on 2026-12-14

Context: the Sterman policy needs a smoothing weight, a stock adjustment, a supply-line weight and a desired stock. The first version used values I remembered as typical of the subjects' fits.
Options: tune them like the other policies; take published estimates and leave them untuned.
Choice: published estimates. Table 4 of Sterman (1989), *Management Science* 35(3), p. 333, lists the nonlinear least-squares estimates for 44 subjects; its Mean row is theta 0.36, alpha_S 0.26, beta 0.34 and S' 17. I read it in a copy of the JSTOR scan of the article. The three weights are used unchanged; S' is in cases with weekly periods, so the desired stock is 4 days of mean demand instead.
Consequence: the policy stands for the average subject, not an optimised heuristic. Its weights were estimated on weekly periods and are applied per day here, which makes it react faster in calendar time than the subjects did.
