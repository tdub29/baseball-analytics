# Transfer portal

Finds college players entering the transfer portal, matches them to their stats and grades them for
the University of San Diego coaching staff. Part of [baseball-analytics](../../../README.md).

It replaced a hand-kept Excel board and a call-assignment sheet. The NCAA portal login needs a
two-factor code from a coach at each sign-in, so the pipeline runs without it and the login is
saved for contact details on the top targets.

## How it works

```mermaid
flowchart LR
    A["D1Baseball, Verbal Commits,<br/>X accounts, pasted lists"] --> B["One event format"]
    B --> C["Match to a known player<br/>and split shared names"]
    C --> D["Add stats, bio, hometown<br/>and TrackMan scores"]
    D --> E["Rating and Likelihood"]
    E --> F["Coaches' board, CSV, alerts"]
    F -->|"Hot, warm, cold, notes"| C
```

| Step | What happens | Files |
|---|---|---|
| Collect | Each source has an adapter that produces the same event record | [`sources/`](sources/) |
| Identify | Exact name first, then fuzzy matching gated by school. Two players with one name at different schools are split apart | [`resolve.py`](resolve.py), [`dedupe.py`](dedupe.py) |
| Enrich | 6-4-3 Charts and D1Baseball stats, height and weight, hometown, and TrackMan pitches scored by the hitter and pitcher app models | [`enrich.py`](enrich.py), [`arsenal.py`](arsenal.py), [`bio.py`](bio.py), [`geo.py`](geo.py), [`trackman.py`](trackman.py) |
| Grade | A Rating and a Likelihood for each player | [`evaluate.py`](evaluate.py), [`program_tier.py`](program_tier.py) |
| Share | Board export, coach reactions and new-entry alerts | [`board.py`](board.py), [`overlay.py`](overlay.py), [`alerts.py`](alerts.py) |

## The two grades

- **Rating** is on the 20-80 scouting scale, measured against every college player with stats, so 50
  is average and each 10 points is one standard deviation. It combines performance adjusted for
  sample size, the strength of the conference and class year. Hitters also get Hit, Power and Speed
  grades relative to their position.
- **Likelihood** estimates how attainable the player is for USD. California ties and a step up in
  conference raise it. Elite performance lowers it, because more programs will call.

The weights are set by hand. Rating weights can be overridden with `rating_weights` in the config
file.

## Run it

```bash
pip install -e ".[scoring,ncaa-stats]"
python -m ncaa.cli init --force                          # create the SQLite database
python -m ncaa.cli import-excel path/to/workbook.xlsx    # optional, USD's workbook layout
python -m ncaa.cli ingest --source csv --path events.csv # or paste in portal entries
python -m ncaa.cli enrich-643 --dir data/643_exports     # your own 6-4-3 exports
python -m ncaa.cli evaluate
python -m ncaa.cli board --limit 150                     # writes data/hot_board.csv
```

No credentials are needed for these steps, but the board is empty until portal entries are loaded.
Live sources and the shared board read their keys from `config.yaml`, copied from
[`config.example.yaml`](../../../config.example.yaml). A source without its key is skipped.

Tests are in [`tests/`](../../../tests/) and run with `pytest -q`.

## More detail

- [Pipeline design](../../../docs/transfer-portal-pipeline.md)
- [What each source provides, and what blocks it](../../../docs/capabilities-and-blockers.md)
- [How coaches mark up the board](../../../docs/board-interaction-setup.md)
- [California and San Diego ties](../../../docs/hometown-ca-tie.md)
- [The dbt version of the stats layer](../../../warehouse/)

The board names athletes and carries grades, so it is generated locally and never committed.
