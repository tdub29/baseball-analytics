# Offline regression for the projection boundary. No real forecasts or prices.
suppressPackageStartupMessages(library(data.table))
src <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1L]))
source(file.path(src, "pregame_inputs.R"))
day <- as.Date("2026-07-10")
G <- data.table(gid = c("left", "right", "late", "yesterday", "target", "future"),
                season = 2026L, played = day + c(-12L, -9L, -7L, -1L, 0L, 2L),
                Date = day + c(-12L, -9L, 4L, -1L, 0L, 2L))
G[, `:=`(hometeam = "AA", visteam = "BB")]
Tg <- data.table(gid = "target", Date = day, season = 2026L, hometeam = "AA", visteam = "BB")
bat <- CJ(gid = G$gid, batteam = c("AA", "BB"), slot = 1:9)
bat[, `:=`(batter = paste0(gid, batteam, slot), bathand = "R", seq = slot, sw = FALSE)]
pit <- CJ(gid = G$gid, pitteam = c("AA", "BB"))
pit[, `:=`(sp = paste0(gid, pitteam), sp_hand = ifelse(gid == "left", "L", "R"))]
asof <- pregame_players(Tg, G, bat, pit)
stopifnot(all(asof$evidence$pitcher_src == "right"), all(asof$lineup$slot %in% 1:9),
          all(asof$evidence$src == "right"), nrow(asof$lineup) == 18L,
          all(asof$evidence$turns == 1L))
idle <- pregame_players(Tg, G[gid != "yesterday"], bat, pit)
stopifnot(all(idle$evidence$pitcher_src == "left"), all(idle$evidence$turns == 0L))
# Removing even the target game's entire play-by-play must leave this forecast possible.
known <- G[Date < day - 1L]
trim <- pregame_players(Tg, G[played < day], bat[gid %in% known$gid], pit[gid %in% known$gid])
stopifnot(isTRUE(all.equal(asof, trim)))
# With a recorded suspension the game enters history only after it actually ends.
G[gid == "late", Date := day - 2L]
pit[gid == "late", sp_hand := "R"]
stopifnot(all(pregame_players(Tg, G, bat, pit)$evidence$src == "late"))
# All eligible prior starters are now right-handed. A post-cutoff player's
# identity, batting hand or pitcher must still have no effect.
pit[gid %in% known$gid, sp_hand := "R"]
pit[gid == "late", sp_hand := "R"]
bat[gid == "target", batter := "replacement"]
stopifnot(all(pregame_players(Tg, G, bat, pit)$evidence$src == "late"))
# Posted names. The listed lefty is scratched, "opener" throws the first pitch and
# "sub" bats early. None of that may enter. The unlisted club keeps its projection.
base <- pregame_players(Tg, G, bat, pit)
posted <- CJ(gid = "target", batteam = c("AA", "BB"), slot = 1:9)[, batter := paste0("start", batteam, slot)]
listing <- data.table(gid = "target", pitteam = "AA", sp = "lefty")
plays <- data.table(season = c(2025L, 2026L, 2026L, 2026L), batter = c("startAA1", "startAA1", "sub", "startBB2"),
                    bathand = c("R", "L", "L", "L"), pitcher = c("lefty", "opener", "opener", "opener"),
                    pithand = c("L", "R", "R", "R"))
named <- name_players(Tg, base, listing, posted, plays)
stopifnot(named$starters[pitteam == "AA", sp] == "lefty", named$starters[pitteam == "AA", sp_hand] == "L",
          named$starters[pitteam == "BB", sp] == base$starters[pitteam == "BB", sp],
          identical(named$evidence[order(pitteam), listed], c(TRUE, FALSE)),
          !any(c("opener", "sub") %in% c(named$starters$sp, named$lineup$batter)),
          setequal(named$lineup$batter, posted$batter), named$lineup[batter == "startAA1", bathand] == "L",
          named$lineup[batter == "startBB9", bathand] == "R")
# A listed starter also steers which past order is projected against him.
hands <- copy(pit)[, sp_hand := ifelse(gid == "left", "L", "R")]
steer <- pregame_players(Tg, G[gid != "late"], bat, hands, data.table(gid = "target", pitteam = "AA", sp = "lefty", sp_hand = "L"))
stopifnot(steer$starters[pitteam == "AA", sp] == "lefty", steer$evidence[pitteam == "AA", src] == "left",
          steer$evidence[pitteam == "BB", src] == "right")
# One day's schedule: a starter can be unlisted, eight names are not a posted order, and
# postponed games, repeats and games from another date are left out.
club <- function(code, sp = NULL) c(list(team = list(teamCode = code, abbreviation = toupper(code))),
                                    if (!is.null(sp)) list(probablePitcher = list(id = sp, fullName = paste("P", sp))))
men <- function(ids) lapply(ids, function(i) list(id = i))
game <- function(pk, date = "2027-04-01", state = "Scheduled")
  list(gamePk = pk, officialDate = date, gameDate = "2027-04-01T17:10:00Z", status = list(detailedState = state),
       venue = list(id = 1L), teams = list(home = club("aaa", 7L), away = club("bbb")),
       lineups = list(homePlayers = men(1:9), awayPlayers = men(11:18)))
april <- as.Date("2027-04-01")
slate <- read_slate(list(game(1L), game(1L), game(2L, state = "Postponed"), game(3L, "2027-03-31")), april)
stopifnot(slate$games$game_pk == 1L, format(slate$games$first_pitch, "%H:%M", tz = "UTC") == "17:10",
          slate$sides[side == "home", sp_id] == 7L, is.na(slate$sides[side == "away", sp_id]),
          identical(lengths(slate$sides$order), c(9L, 0L)), identical(slate$sides$club, c("AAA", "BBB")))
sides <- slate$sides[, gid := paste0("MLB", game_pk)]
stopifnot(identical(posted_orders(sides)$id, 1:9), all(posted_orders(sides)$batteam == "AAA"),
          nrow(posted_orders(sides[side == "away"])) == 0L, "batteam" %in% names(posted_orders(sides[side == "away"])))
# A season with no finished game starts on its first target date and leaves other seasons alone.
source(file.path(src, "windows.R"))
b <- add_season(data.table(season = 2026L, start = day, end = day + 9L), data.table(season = 2026:2027, Date = april))
stopifnot(nrow(b) == 2L, b$end[1] == day + 9L, season_day(april + 1L, 2027L, b) == 11)
message("Projection checks passed")
