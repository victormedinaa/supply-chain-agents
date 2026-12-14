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
Choice: two chains on identical seeds. The double-insular chain is supplier, hub, distributor, retailer. The control removes the distributor and the inter-island leg: the hub serves the retailer by daily truck. Demand, mainland sailings and the truck share their random streams across both chains.
Consequence: the difference isolates the extra leg and the extra stage together; it does not separate the two. The author should confirm this reading.

## Separate random streams per source

Context: paired comparisons need identical exogenous randomness across chains, reliability scales and policies.
Options: one generator per episode, or one generator per (episode, source).
Choice: `SeedSequence((root_seed, purpose, episode, stream))` per demand and per route; cancellation and delay uniforms are drawn for every day whatever the probabilities.
Consequence: raising the reliability scale only adds cancellations and delays, and tuning seeds (purpose 1) never coincide with evaluation seeds (purpose 2).
