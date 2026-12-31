#!/usr/bin/env Rscript
# Rscript --vanilla pregame_score.R <private_output_dir>
suppressPackageStartupMessages(library(data.table))
if (!requireNamespace("jsonlite", quietly = TRUE)) stop("The scorer requires jsonlite", call. = FALSE)

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L || !dir.exists(args[1L])) {
  stop("Usage: Rscript --vanilla pregame_score.R <private_output_dir>", call. = FALSE)
}
out <- normalizePath(args[1L], mustWork = TRUE)
forecasts <- c("model", "home_base", "team_base", "no_pitch", "no_team", "no_defense")
probabilities <- c(forecasts, "close")

read_required <- function(name, columns) {
  path <- file.path(out, name)
  tab <- withCallingHandlers(
    fread(path, colClasses = "character", na.strings = NULL, check.names = FALSE),
    warning = function(w) stop(conditionMessage(w), call. = FALSE)
  )
  if (anyDuplicated(names(tab)) || !all(columns %in% names(tab))) {
    stop(name, " has missing or duplicated column names", call. = FALSE)
  }
  tab[, ..columns]
}

number <- function(x, label, optional = FALSE) {
  x <- trimws(x)
  val <- suppressWarnings(as.double(x))
  absent <- is.na(x) | toupper(x) %in% c("", "NA", "NAN")
  if (any(is.na(val) & !absent) || (!optional && any(!is.finite(val)))) {
    stop("Invalid numeric input in ", label, call. = FALSE)
  }
  val
}

integer_input <- function(x, label, optional = FALSE, min = 0) {
  val <- number(x, label, optional)
  if (any(!is.na(val) & (!is.finite(val) | val < min | val != trunc(val)))) {
    stop("Invalid integer input in ", label, call. = FALSE)
  }
  val
}

date_input <- function(x, label) {
  parsed <- as.IDate(x, format = "%Y-%m-%d")
  if (anyNA(parsed) || any(x != format(parsed, "%Y-%m-%d")) ||
      any(format(parsed, "%Y") != "2026")) {
    stop("Invalid 2026 date in ", label, call. = FALSE)
  }
  parsed
}

prob_input <- function(x, label) {
  val <- number(x, label)
  if (any(val <= 0 | val >= 1)) {
    stop("Probability outside (0, 1) in ", label, call. = FALSE)
  }
  val
}

f <- read_required("forecasts.csv", c("game_pk", "Date", "fold", "y", forecasts))
m <- read_required("market.csv", c("game_pk", "date", "home", "away", "first_ms", "last_ms",
                                "completed", "home_runs", "away_runs", "reason", "close_ms", "close"))
f[, game_pk := integer_input(game_pk, "forecasts game_pk", min = 1)]
m[, game_pk := integer_input(game_pk, "market game_pk", min = 1)]
if (nrow(f) != 2429L || nrow(m) != 2429L || anyDuplicated(f$game_pk) || anyDuplicated(m$game_pk) ||
    !setequal(f$game_pk, m$game_pk)) {
  stop("Inputs must contain the same 2,429 unique game keys", call. = FALSE)
}
f[, Date := date_input(Date, "forecast Date")]
f[, fold := date_input(fold, "forecast fold")]
if (any(format(f$fold, "%u") != "1" | f$fold > f$Date)) {
  stop("Forecast fold must be a Monday on or before game date", call. = FALSE)
}
f[, y := integer_input(y, "forecast y")]
if (any(!f$y %in% c(0, 1))) stop("Forecast y must be binary", call. = FALSE)
for (col in forecasts) set(f, j = col, value = prob_input(f[[col]], col))

m[, date := date_input(date, "market date")]
for (col in c("first_ms", "last_ms", "close_ms")) {
  set(m, j = col, value = integer_input(m[[col]], col, optional = TRUE))
}
if (any(m$first_ms > m$last_ms, na.rm = TRUE)) stop("Game timestamps out of order", call. = FALSE)
if (anyNA(m$home) || anyNA(m$away) || any(!nzchar(trimws(m$home)) | !nzchar(trimws(m$away)) |
                                        m$home == m$away)) {
  stop("Invalid team IDs", call. = FALSE)
}
m[, completed := date_input(completed, "completion date")]
if (any(m$completed < m$date)) {
  stop("Invalid completed field", call. = FALSE)
}
m[, home_runs := integer_input(home_runs, "home_runs")]
m[, away_runs := integer_input(away_runs, "away_runs")]
m[, close := number(close, "close", optional = TRUE)]
m[, age_ms := first_ms - close_ms]
if (anyNA(m$reason)) stop("Missing market reason field", call. = FALSE)
d <- merge(f, m, by = "game_pk", sort = FALSE)
if (any(d$Date != d$date) || any(d$home_runs == d$away_runs) ||
    any(d$y != as.integer(d$home_runs > d$away_runs))) {
  stop("Inputs disagree on game date or home-win label", call. = FALSE)
}

d[, selection := fcase(
  nzchar(trimws(reason)), "source_exclusion",
  !is.finite(close) | close <= 0 | close >= 1, "missing_or_invalid_price",
  !is.finite(age_ms) | age_ms <= 0 | age_ms > 30000, "outside_30_seconds",
  default = "paired"
)]
counts <- d[, .(games = .N), keyby = selection]
reasons <- d[selection == "source_exclusion", .(games = .N), keyby = reason]
d[, calendar_week := Date - (as.integer(format(Date, "%u")) - 1L)]
d[, month := format(Date, "%Y-%m")]
columns <- c("game_pk", "Date", "fold", "calendar_week", "month", "y", "home", "away", "age_ms",
             "model", "close", setdiff(forecasts, "model"))
paired <- d[selection == "paired", ..columns]
if (nrow(paired) != 1602L || uniqueN(paired$home) != 30L || !all(paired$fold == paired$calendar_week))
  stop("Pinned cohort or forecast weeks changed", call. = FALSE)
fwrite(d[, .(games = .N, eligible = sum(selection == "paired")), keyby = .(home, month)],
       file.path(out, "coverage.csv"))
setorder(paired, Date, game_pk)
for (col in c("Date", "fold", "calendar_week")) set(paired, j = col, value = as.character(paired[[col]]))
wire <- copy(paired)
for (col in probabilities) set(wire, j = col, value = sprintf("%.17g", wire[[col]]))
fwrite(wire, file.path(out, "paired.csv"))
scored <- read_required("paired.csv", columns)
for (col in c("game_pk", "y", "age_ms", probabilities)) {
  set(scored, j = col, value = number(scored[[col]], col))
}
if (!all(vapply(columns, function(col) identical(paired[[col]], scored[[col]]), logical(1L)))) {
  stop("Paired CSV round-trip changed a value", call. = FALSE)
}

log_loss <- function(p, y) -(y * log(p) + (1 - y) * log(1 - p))
accuracy <- function(p, y) mean((p > 0.5) == (y == 1))
bootstrap <- function(gaps, cluster) {
  totals <- tapply(gaps, cluster, sum)
  sizes <- tapply(gaps, cluster, length)
  if (length(totals) < 2L) return(c(NA_real_, NA_real_))
  set.seed(20261005)
  draws <- replicate(1000L, {
    i <- sample(length(totals), replace = TRUE)
    sum(totals[i]) / sum(sizes[i])
  })
  quantile(draws, c(0.025, 0.975), type = 7, names = FALSE)
}

scored[, `:=`(model_ll = log_loss(model, y), close_ll = log_loss(close, y),
              model_brier = (model - y)^2, close_brier = (close - y)^2)]
scored[, `:=`(log_loss_gap = model_ll - close_ll, brier_gap = model_brier - close_brier,
              favorite = fcase(close > 0.5, "home", close < 0.5, "away", default = "even"))]
summarize <- function(group) {
  scored[, .(games = .N, home_clusters = uniqueN(home), calendar_weeks = uniqueN(calendar_week),
             model_log_loss = mean(model_ll), close_log_loss = mean(close_ll),
             log_loss_gap = mean(log_loss_gap), median_log_loss_gap = median(log_loss_gap),
             model_brier = mean(model_brier), close_brier = mean(close_brier), brier_gap = mean(brier_gap),
             model_accuracy = accuracy(model, y), close_accuracy = accuracy(close, y)),
         keyby = group]
}
folds <- summarize("fold")
months <- summarize("month")
teams <- summarize("home")
weeks <- summarize("calendar_week")
primary_ci <- bootstrap(scored$log_loss_gap, scored$home)
historical_winner <- if (anyNA(primary_ci)) "undetermined" else if (primary_ci[2L] < 0) "M5" else
  if (primary_ci[1L] > 0) "Polymarket" else "undetermined"
home_brier <- mean((scored$home_base - scored$y)^2)
comparison <- rbindlist(lapply(c("model", "close", setdiff(forecasts, "model")), function(name) {
  p <- scored[[name]]
  loss <- log_loss(p, scored$y)
  brier <- mean((p - scored$y)^2)
  data.table(forecast = name, games = nrow(scored), log_loss = mean(loss),
             log_loss_gap_vs_close = mean(loss - scored$close_ll),
             log_loss_gap_vs_model = mean(loss - scored$model_ll), brier = brier,
             brier_skill_vs_close = 1 - brier / mean(scored$close_brier),
             brier_skill_vs_home = 1 - brier / home_brier, accuracy = accuracy(p, scored$y))
}))

calibrate <- function(p, y) {
  if (length(unique(y)) < 2L || length(unique(p)) < 2L) {
    return(list(intercept = NA_real_, slope = NA_real_, fit_status = "undefined"))
  }
  x <- qlogis(p)
  warned <- FALSE
  fit <- tryCatch(withCallingHandlers(glm(y ~ x, family = binomial()), warning = function(w) {
    warned <<- TRUE
    invokeRestart("muffleWarning")
  }), error = function(e) NULL)
  if (is.null(fit) || !fit$converged || warned || any(!is.finite(coef(fit)))) {
    return(list(intercept = NA_real_, slope = NA_real_, fit_status = "unstable"))
  }
  list(intercept = unname(coef(fit)[1L]), slope = unname(coef(fit)[2L]), fit_status = "fit")
}
cal <- melt(scored, id.vars = c("month", "favorite", "y"), measure.vars = c("model", "close"),
            variable.name = "forecast", value.name = "p", variable.factor = FALSE)
cal[, `:=`(overall = "all", bin = pmin(9L, floor(10 * p)))]
calibration <- function(group) {
  by_cohort <- c(group, "forecast")
  by_bin <- c(by_cohort, "bin")
  list(
    estimates = cal[, c(list(games = .N, observed = mean(y), predicted = mean(p)), calibrate(p, y)),
                    keyby = by_cohort],
    bins = cal[, .(games = .N, lower = bin[1L] / 10, upper = (bin[1L] + 1) / 10,
                   observed = mean(y), predicted = mean(p)), keyby = by_bin]
  )
}

gains <- scored[, .(gain = -sum(log_loss_gap)), by = home][order(-gain, home)]
positive_gains <- pmax(gains$gain, 0)
gain_total <- sum(positive_gains)
best_three <- head(gains$home, 3L)
without_best <- scored[!home %in% best_three]
left_out <- rbindlist(lapply(teams$home, function(team) {
  subset <- scored[home != team]
  data.table(home_removed = team, games = nrow(subset),
             log_loss_gap = if (nrow(subset)) mean(subset$log_loss_gap) else NA_real_)
}))
leave_range <- if (any(is.finite(left_out$log_loss_gap))) range(left_out$log_loss_gap, na.rm = TRUE) else
  c(NA_real_, NA_real_)
week_ci <- bootstrap(scored$log_loss_gap, scored$calendar_week)
brier_ci <- bootstrap(scored$brier_gap, scored$home)
checks <- list(material = mean(scored$log_loss_gap) <= -0.010,
               interval = primary_ci[2] < 0, week_interval = week_ci[2] < 0,
               brier = brier_ci[2] < 0, majority = mean(weeks$log_loss_gap < 0) > 0.5,
               leave_one = max(left_out$log_loss_gap) < 0,
               concentrated = gain_total <= 0 || sum(head(positive_gains, 3L)) > gain_total / 2,
               drop_three = mean(without_best$log_loss_gap) < 0)
checks$clears_diagnostics <- all(unlist(checks[names(checks) != "concentrated"])) && !checks$concentrated
metrics <- list(
  diagnostics = checks,
  sample = list(source_games = nrow(f), paired_games = nrow(scored),
                excluded_games = nrow(f) - nrow(scored), selection = counts, source_reasons = reasons,
                median_age_ms = median(scored$age_ms)),
  primary = list(model_log_loss = mean(scored$model_ll), close_log_loss = mean(scored$close_ll),
                 gap = mean(scored$log_loss_gap), ci95 = primary_ci, historical_winner = historical_winner,
                 home_clusters = uniqueN(scored$home), draws = 1000L, seed = 20261005L,
                 contrast = "M5 minus Polymarket", status = "research_only"),
  brier = list(model = mean(scored$model_brier), close = mean(scored$close_brier), home = home_brier,
               gap = mean(scored$brier_gap), ci95 = bootstrap(scored$brier_gap, scored$home),
               skill_vs_close = 1 - mean(scored$model_brier) / mean(scored$close_brier),
               skill_vs_home = 1 - mean(scored$model_brier) / home_brier),
  comparisons = comparison,
  accuracy_rule = "Home pick above 0.5, away pick otherwise",
  dispersion = list(median_game_gap = median(scored$log_loss_gap),
                    mean_week_gap = mean(weeks$log_loss_gap), median_week_gap = median(weeks$log_loss_gap),
                    sd_week_gap = sd(weeks$log_loss_gap), iqr_week_gap = IQR(weeks$log_loss_gap),
                    week_gap_range = range(weeks$log_loss_gap),
                    fraction_weeks_better = mean(weeks$log_loss_gap < 0), weeks = weeks),
  calibration = list(target = "Home win", favorite_definition = "Side favored by Polymarket close, with ties separate",
                     bin_width = 0.1, overall = calibration("overall"), by_month = calibration("month"),
                     by_favorite = calibration("favorite")),
  concentration = list(definition = "Share of positive team totals of close minus model log loss",
                       team_gains = gains, positive_gain_total = gain_total,
                       top1_share = if (gain_total > 0) positive_gains[1L] / gain_total else NA_real_,
                       top3_share = if (gain_total > 0) sum(head(positive_gains, 3L)) / gain_total else NA_real_,
                       drop_best_three = list(teams = best_three, games = nrow(without_best),
                         log_loss_gap = if (nrow(without_best)) mean(without_best$log_loss_gap) else NA_real_,
                         ci95 = bootstrap(without_best$log_loss_gap, without_best$home))),
  robustness = list(calendar_weeks = uniqueN(scored$calendar_week),
                    calendar_week_ci95 = bootstrap(scored$log_loss_gap, scored$calendar_week),
                    brier_calendar_week_ci95 = bootstrap(scored$brier_gap, scored$calendar_week),
                    leave_one_team_out_gap_range = leave_range, leave_one_team_out = left_out)
)
fwrite(folds, file.path(out, "fold_summary.csv"))
fwrite(months, file.path(out, "month_summary.csv"))
fwrite(teams, file.path(out, "home_team_summary.csv"))
jsonlite::write_json(metrics, file.path(out, "metrics.json"),
                     auto_unbox = TRUE, digits = NA, pretty = TRUE, na = "null")
