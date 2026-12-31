# Sample game reports

PDF reports from the [game report pipeline](../../src/ncaa/pbp/) for USD's 2026 season.

- [Season report](season_battle_report.pdf): every game in one table, with averages and success rates.
- One report per game, named `{date}_{opponent}_{gameId}_Battle_report.pdf`, such as
  [May 16 against LMU](05-16-2026_LMU_6496438_Battle_report.pdf).

## Make them again

Needs Node.js. From this folder:

```bash
npm install
node generate-pdf.mjs ../../data/pbp/validation/season_pdf_battle_input.txt season_battle_report.pdf ../../data/pbp/season_pdf_pbp_input.csv
```

That covers all 51 games. With no settings, the script reads `real5_battle_calc_output.txt` and
`real5_pbp_baseballr_style.csv` instead, a smaller set of games, and overwrites the season report.
All settings are positional:

```bash
node generate-pdf.mjs [results.txt] [season.pdf] [plays.csv] [logo.png] [gameId ...]
```

Add game IDs at the end to make only those per-game reports.
