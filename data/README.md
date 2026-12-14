# Data

`istac_turistas_fuerteventura.csv`: monthly tourists received in Fuerteventura (island code ES704), January 2023 to December 2025, 36 rows.

Fuente: Instituto Canario de Estadística (ISTAC). Indicator `TURISTAS` ("Turistas recibidos"), downloaded on 2026-12-14 from the ISTAC indicators API; the indicator's `lastUpdate` field read 2026-12-02. API page: <https://datos.canarias.es/api/estadisticas/indicators/v1.0/indicators/TURISTAS>. Reuse conditions: <https://www.gobiernodecanarias.org/istac/aviso_legal.html>. ISTAC does not endorse this project.

Regenerate it with:

```bash
uv run bullwhip-bench fetch-tourism --island Fuerteventura --first-year 2023 --last-year 2025
```

The test fixture `tests/fixtures/istac_turistas_es704.json` is the raw API response from the same request and date, under the same conditions.
