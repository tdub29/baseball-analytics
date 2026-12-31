# Sample game reports

PDF reports from the [game report pipeline](../../src/ncaa/pbp/) for USD's 2026 season.

- [Season report](season_battle_report.pdf): every game in one table, with averages and success rates.
- One report per game, named `{date}_{opponent}_{gameId}_Battle_report.pdf`, such as
  [May 16 against LMU](05-16-2026_LMU_6496438_Battle_report.pdf).

## Make them again

Needs Node.js. From this folder:

```bash
npm install
node generate-pdf.mjs
```

By default the script reads the battle results in `data/pbp/validation/real5_battle_calc_output.txt`
and the plays in `data/pbp/real5_pbp_baseballr_style.csv`. All settings are positional:

```bash
node generate-pdf.mjs [results.txt] [season.pdf] [plays.csv] [logo.png] [gameId ...]
```

Add game IDs at the end to make only those per-game reports.
