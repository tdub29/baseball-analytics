#!/usr/bin/env Rscript
# Run from the checkout with the local MLB data. Only output to an isolated replay folder.
# Uses MLB's listed starters and the opening batting orders. Second argument "rotation": guess both from past games.
args <- commandArgs(TRUE)
stopifnot(length(args) %in% 1:2, length(args) == 1L || args[2] == "rotation")
listed <- length(args) == 1L
out <- normalizePath(args[1], mustWork = TRUE)
src <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
stopifnot(file.exists(file.path(out, "market.csv")),
          all(file.exists(sprintf("data/mlb/raw/retrosheet/pa_%d.rds", 2015:2025))))
Sys.setenv(PREGAME_DIR = out, FEAT_OUT = file.path(out, "features.rds"),
           LINEUP_MODE = if (listed) "opening" else "projected",
           STARTER_MODE = if (listed) "listed" else "rotation", ASOF_LAG = 1L, FORWARD = 1L,
           HIT_X = 0, PIT_SC = 0, SWITCH = 0, BB_REGIME = 0, K_SET = "v2", K_GRID = "",
           TAMPER_FROM = "", TRUNCATE_FROM = "")
source(file.path(src, "matchup_build.R"))
