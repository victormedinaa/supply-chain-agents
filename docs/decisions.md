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
