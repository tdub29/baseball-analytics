#!/usr/bin/env Rscript
# Forecast a day's MLB games from the listed starters. Run from the checkout with the local MLB data.
#   Rscript --vanilla research/r/mlb/pregame_today.R [YYYY-MM-DD] [reviewed replay folder]
# No date means today, Eastern time. Run it again once batting orders are posted.
# A past date checks the pipeline: it hides everything after that morning and saves no forecast.
# Output stays in data/mlb/pregame_today/, private like the rest of data/.
# The information used here was obtained free of charge from and is copyrighted by Retrosheet.
suppressPackageStartupMessages(library(data.table))
setDTthreads(3L)
args <- commandArgs(TRUE)
SRC <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
for (f in c("windows.R", "retro.R", "matchup.R", "gamelogs.R", "pregame_inputs.R")) source(file.path(SRC, f))
now <- Sys.time()
today <- as.Date(format(now, tz = "America/New_York", format = "%Y-%m-%d"))
day <- if (length(args)) as.Date(args[1]) else today
base <- normalizePath(if (length(args) > 1) args[2] else "data/mlb/pregame26/named", mustWork = TRUE)
stopifnot(!is.na(day))
read_json <- retry(function(path) jsonlite::fromJSON(paste0(API, path), simplifyVector = FALSE))
schedule <- function(query) unlist(lapply(read_json(paste0("/schedule?sportId=1&gameType=R&", query))$dates, `[[`, "games"),
                                   recursive = FALSE)
slate <- read_slate(schedule(sprintf("date=%s&hydrate=lineups,probablePitcher,team", day)), day)
if (!nrow(slate$games)) {
  ahead <- schedule(sprintf("startDate=%s&endDate=%s", day + 1L, day + 180L))
  message("No regular-season games on ", day, ".",
          if (length(ahead)) paste0(" The next are on ", min(vapply(ahead, `[[`, "", "officialDate")), "."))
  quit(status = 0)
}
if (day >= today) {                              # a game that has begun can no longer be forecast
  slate$games <- slate$games[first_pitch > now]
  slate$sides <- slate$sides[game_pk %in% slate$games$game_pk]
  if (!nrow(slate$games)) { message("Every game on ", day, " has started."); quit(status = 0) }
}
ids <- unique(as.integer(na.omit(c(slate$sides$sp_id, unlist(slate$sides$order)))))
people <- unlist(lapply(split(ids, ceiling(seq_along(ids) / 100)), function(x)
  read_json(paste0("/people?personIds=", paste(x, collapse = ",")))$people), recursive = FALSE)
slate$hands <- data.table(id = vapply(people, `[[`, 0L, "id"),
                          bats = vapply(people, function(p) p$batSide$code %||% "", ""),
                          throws = vapply(people, function(p) p$pitchHand$code %||% "", ""))
out <- file.path("data/mlb/pregame_today", as.character(day))
dir.create(out, showWarnings = FALSE, recursive = TRUE)
out <- normalizePath(out)
saveRDS(slate, file.path(out, "slate.rds"))
unlink(file.path(out, "features.rds"))
Sys.setenv(PREGAME_DIR = out, PREGAME_DAY = as.character(day), PREGAME_BASE = base, FEAT_OUT = file.path(out, "features.rds"),
           LINEUP_MODE = "opening", STARTER_MODE = "listed", ASOF_LAG = 1L, FORWARD = 1L, HIT_X = 0, PIT_SC = 0,
           SWITCH = 0, BB_REGIME = 0, K_SET = "v2", K_GRID = "", TAMPER_FROM = "", TRUNCATE_FROM = "")
if (system2(file.path(R.home("bin"), "Rscript"), c("--vanilla", shQuote(file.path(SRC, "matchup_build.R")))) != 0)
  stop("Feature build failed")

F <- readRDS(file.path(out, "features.rds"))
G <- fread(file.path(out, "completed.csv"))[, `:=`(Date = as.Date(Date), played = as.Date(played))]
F <- pregame_design(F, G, out)
x <- c("d12", "d3", "dpen", "drd", "dder")
stopifnot(all(is.finite(as.matrix(F[, ..x]))), all(F$slots_home == 9 & F$slots_away == 9))
D <- fread(file.path(base, "design.csv"))[, `:=`(Date = as.Date(Date), resolved = as.Date(resolved))]
known <- F[Date == CANARY]
drift <- max(abs(as.matrix(known[, ..x]) - as.matrix(D[match(known$gid, gid), ..x])))
if (!nrow(known) || !is.finite(drift) || drift > 1e-9) stop("The ", CANARY, " games no longer match the reviewed inputs: ", drift)

# Weekly refit on games finished through Saturday: the reviewed rows, then the forecasts saved here.
book <- file.path(dirname(out), "forecasts.csv")
train <- D[, c("gid", "resolved", "y", x), with = FALSE]
if (file.exists(book)) {
  saved <- fread(book)[order(made_at)][!duplicated(gid, fromLast = TRUE)]
  saved <- merge(saved, G[, .(gid, resolved = Date, hruns, vruns)], by = "gid")[hruns != vruns]
  saved[, y := as.integer(hruns > vruns)]
  train <- rbind(train, saved[, names(train), with = FALSE])
}
monday <- as.Date(cut(day, "week", start.on.monday = TRUE))
train <- train[resolved < monday - 1L & !is.na(y)]
m <- glm(reformulate(x, "y"), data = train, family = binomial(), na.action = na.fail)
stopifnot(m$converged, nrow(train) > 19000L, !anyDuplicated(train$gid))
now_games <- F[Date == day]
now_games[, home_win := as.numeric(predict(m, newdata = now_games, type = "response"))]
seen <- fread(file.path(out, "projection_sources.csv"))
side <- function(s) {
  d <- slate$sides[side == s][match(now_games$game_pk, game_pk)]
  club <- if (s == "home") now_games$hometeam else now_games$visteam
  posted <- seen$posted[match(paste(now_games$gid, club), paste(seen$gid, seen$batteam))]
  setNames(data.table(d$team, fcoalesce(d$sp_name, "not listed"), ifelse(posted, "posted", "projected")),
           paste0(s, c("", "_starter", "_order")))
}
row <- cbind(now_games[, .(gid, game_pk, Date, first_pitch = slate$games$first_pitch[match(game_pk, slate$games$game_pk)], made_at = now)],
             side("away"), side("home"), now_games[, c("home_win", x), with = FALSE])
setorder(row, first_pitch, game_pk)
fwrite(row, file.path(out, "forecasts.csv"))
if (day == today) fwrite(row, book, append = file.exists(book))
print(row[, .(first_pitch_et = format(first_pitch, "%H:%M", tz = "America/New_York"), away, away_starter, home, home_starter,
              home_win = sprintf("%.1f%%", 100 * home_win), orders = paste(away_order, home_order, sep = "/"))], nrows = 40)
if (day < today) {
  old <- fread(file.path(base, "forecasts.csv"))[match(row$game_pk, game_pk), model]
  message("Past date, so nothing was saved as a forecast. ", sum(!is.na(old)), " of ", nrow(row),
          " games are in the reviewed replay. Largest probability difference: ", format(max(abs(old - row$home_win), 0, na.rm = TRUE)))
}
