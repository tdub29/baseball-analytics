# Sample game reports

PDF reports from the [game report pipeline](../../src/ncaa/pbp/) for USD's 2026 season.

- [Season report](season_battle_report.pdf): every game in one table, with averages and success rates.
- One report per game, named `{date}_{opponent}_{gameId}.pdf`, such as
  [May 16 against LMU](2026-05-16_LMU_6496438.pdf).

## Make them again

Needs Node.js. From this folder:

```bash
npm install
node generate-pdf.mjs ../../data/pbp/validation/usd_2026_battles_season.txt season_battle_report.pdf ../../data/pbp/usd_2026_pbp_season.csv
```

That covers all 51 games. With no settings, the script reads `usd_2026_battles_working.txt` and
`usd_2026_pbp_working.csv` instead, a smaller set of games, and overwrites the season report.
All settings are positional:

```bash
node generate-pdf.mjs [results.txt] [season.pdf] [plays.csv] [logo.png] [gameId ...]
```

Add game IDs at the end to make only those per-game reports.
