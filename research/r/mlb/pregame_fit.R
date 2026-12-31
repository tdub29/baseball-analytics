#!/usr/bin/env Rscript
# Weekly M5, v2 parameters. Only completed games can supply labels.
# The information used here was obtained free of charge from and is copyrighted by Retrosheet.
suppressPackageStartupMessages(library(data.table))
setDTthreads(3L)
args <- commandArgs(TRUE)
stopifnot(length(args) == 1L)
out <- normalizePath(args[1], mustWork = TRUE)
src <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
for (f in c("windows.R", "retro.R", "matchup.R", "pregame_inputs.R")) source(file.path(src, f))
F <- readRDS(file.path(out, "features.rds"))
G <- fread(file.path(out, "completed.csv"))
G[, `:=`(Date = as.Date(Date), played = as.Date(played))]
stopifnot(identical(attr(F, "asof_lag"), 1L), attr(F, "starter_mode") %in% c("rotation", "listed"),
          !anyDuplicated(F$gid), !anyDuplicated(G$gid), setequal(F$gid, G[season >= 2016, gid]),
          !any(c("hruns", "vruns", "y", "close") %in% names(F)),
          all(F$slots_home == 9 & F$slots_away == 9))
setorder(F, Date, gid)
F <- pregame_design(F, G, out)
features <- c("d12", "d3", "dpen", "drd", "dder")
stopifnot(all(is.finite(as.matrix(F[, ..features]))))
idx <- match(F$gid, G$gid)
stopifnot(all(F$Date == G$played[idx]), all(F$hometeam == G$hometeam[idx]),
          all(F$visteam == G$visteam[idx]), all(G$Date >= G$played))
D <- F[season >= 2017, c("gid", "game_pk", "season", "Date", features), with = FALSE]
D[, fold := as.Date(cut(Date, "week", start.on.monday = TRUE))]
D[, resolved := G$Date[match(gid, G$gid)]]
label <- with(G, ifelse(hruns == vruns, NA_integer_, as.integer(hruns > vruns)))
D[, y := label[match(gid, G$gid)]]
# The primary estimator and prespecified diagnostics have no market inputs.
forms <- list(model = y ~ d12 + d3 + dpen + drd + dder,
              home_base = y ~ 1, team_base = y ~ drd, no_pitch = y ~ drd + dder,
              no_team = y ~ d12 + d3 + dpen + dder, no_defense = y ~ d12 + d3 + dpen + drd)
fwrite(D, file.path(out, "design.csv"))
scoring <- D[season == 2026]
stopifnot(nrow(scoring) == 2429L, uniqueN(scoring$fold) == 27L,
          !anyDuplicated(scoring$game_pk), !anyNA(scoring$y))
audit <- list()
forecasts <- lapply(sort(unique(scoring$fold)), function(b) {
  train <- D[resolved < b - 1L & !is.na(y)]
  test <- scoring[fold == b]
  stopifnot(nrow(train) > 19000L, max(train$resolved) < b - 1L,
            max(train$resolved) < min(test$Date) - 1L, !any(train$gid %in% test$gid))
  preds <- test[, .(game_pk, Date, fold)]
  for (nm in names(forms)) {
    m <- glm(forms[[nm]], data = train, family = binomial(), na.action = na.fail)
    stopifnot(m$converged, all(is.finite(coef(m))))
    x <- test[, ..features]
    pred <- as.numeric(predict(m, newdata = x, type = "response"))
    stopifnot(length(pred) == nrow(test), all(is.finite(pred) & pred > 0 & pred < 1))
    set(preds, j = nm, value = pred)
    audit[[length(audit) + 1L]] <<- data.table(fold = b, train_n = nrow(train),
      last_final = max(train$resolved), first_test = min(test$Date), test_n = nrow(test),
      estimator = nm, term = names(coef(m)), coefficient = as.numeric(coef(m)))
  }
  preds[, y := test$y]
  preds
})
fwrite(rbindlist(audit), file.path(out, "folds.csv"))
fwrite(rbindlist(forecasts), file.path(out, "forecasts.csv"))
message("Wrote complete rolling forecasts.")
