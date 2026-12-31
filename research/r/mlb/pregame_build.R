#!/usr/bin/env Rscript
# Run from the checkout with the local MLB data. Only output to an isolated replay folder.
args <- commandArgs(TRUE)
stopifnot(length(args) == 1L)
out <- normalizePath(args[1], mustWork = TRUE)
src <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
stopifnot(file.exists(file.path(out, "market.csv")),
          all(file.exists(sprintf("data/mlb/raw/retrosheet/pa_%d.rds", 2015:2025))))
Sys.setenv(PREGAME_DIR = out, FEAT_OUT = file.path(out, "features.rds"),
           LINEUP_MODE = "projected", STARTER_MODE = "rotation", ASOF_LAG = 1L, FORWARD = 1L,
           HIT_X = 0, PIT_SC = 0, SWITCH = 0, BB_REGIME = 0, K_SET = "v2", K_GRID = "",
           TAMPER_FROM = "", TRUNCATE_FROM = "")
source(file.path(src, "matchup_build.R"))
