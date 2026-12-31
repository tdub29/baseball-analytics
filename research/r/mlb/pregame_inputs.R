# Projection uses only dates, schedule keys, teams and the history released before T.
# The information used here was obtained free of charge from and is copyrighted by Retrosheet.

canonical_club <- function(x) sub("^ATH$", "OAK", x)

# Each row is a request, not a join to the actual starter for that game.
# Pick the longest rested of the last six starts. Use last season's most
# frequent rested starter if the current rotation has no eligible name.
starter_index <- function(day, year, previous, played, years, names) {
  recent <- previous[years[previous] == year]
  pool <- tail(recent, 6L)
  pool <- pool[!duplicated(names[pool], fromLast = TRUE)]
  rest <- day - played[pool] - 1L
  if (length(rest) && max(rest) >= 4) return(pool[which.max(rest)])
  past <- previous[years[previous] == year - 1L]
  if (length(past)) {
    used <- names[recent[day - played[recent] - 1L < 4L]]
    past <- past[!names[past] %in% used]
    if (length(past)) {
      counts <- table(names[past])
      last <- past[!duplicated(names[past], fromLast = TRUE)]
      return(last[order(-as.integer(counts[names[last]]), -played[last], names[last])[1L]])
    }
  }
  if (length(pool)) return(pool[which.max(rest)])
  stop("No eligible rotation")
}

# Reproduce the rotation advancement in rotation_starters(known = 2).
# The prior date's games have started, but their identities and results
# are embargoed. Each synthetic entry points back to its eligible source.
advance_rotation <- function(day, year, previous, played, years, names, turns) {
  if (!turns) return(starter_index(day, year, previous, played, years, names))
  origin <- previous
  d <- played[previous]
  s <- years[previous]
  pitchers <- names[previous]
  for (step in seq_len(turns)) {
    j <- starter_index(day - 1L, year, seq_along(d), d, s, pitchers)
    origin <- c(origin, origin[j])
    d <- c(d, day - 1L)
    s <- c(s, year)
    pitchers <- c(pitchers, pitchers[j])
  }
  origin[starter_index(day, year, seq_along(d), d, s, pitchers)]
}

pregame_players <- function(targets, games, hitters, sp) {
  schedule <- rbind(targets[, .(gid, Date, season, team = hometeam, opponent = visteam)],
                    targets[, .(gid, Date, season, team = visteam, opponent = hometeam)])
  hist <- merge(sp, games[, .(gid, played, released = Date, season)], by = "gid")
  # Do not derive the schedule from play-by-play participation.
  calendar <- rbind(games[, .(team = hometeam, played, season)],
                    games[, .(team = visteam, played, season)])
  previous_dates <- calendar[, .(turns = .N), by = .(team, season, Date = played + 1L)]
  schedule[previous_dates, on = .(team, season, Date), turns := i.turns]
  schedule[is.na(turns), turns := 0L]
  setorder(hist, pitteam, played, gid)
  by_club <- split(hist, hist$pitteam)
  starts <- rbindlist(lapply(split(schedule, schedule$team), function(tg) {
    h <- by_club[[tg$team[1]]]
    when <- as.integer(tg$Date)
    ends <- as.integer(h$released)
    days <- as.integer(h$played)
    ids <- vapply(seq_len(nrow(tg)), function(i) {
      use <- which(ends < when[i] - 1L & h$season >= tg$season[i] - 1L)
      advance_rotation(when[i], tg$season[i], use, days, h$season, h$sp, tg$turns[i])
    }, integer(1))
    data.table(gid = tg$gid, pitteam = tg$team, batteam = tg$opponent,
               Date = tg$Date, turns = tg$turns, sp = h$sp[ids], sp_hand = h$sp_hand[ids],
               pitcher_src = h$gid[ids], pitcher_final = h$released[ids])
  }))
  # A previous game's first nine are a proxy for its batting order, never
  # evidence that a player was announced for the target game.
  ok <- hitters[!is.na(batter), .(n = uniqueN(batter)), by = .(gid, batteam)][n == 9L]
  opponents <- merge(ok, hist, by = "gid", allow.cartesian = TRUE)[pitteam != batteam]
  setorder(opponents, batteam, played, gid)
  prior <- split(opponents, opponents$batteam)
  sources <- rbindlist(lapply(split(starts, starts$batteam), function(tg) {
    h <- prior[[tg$batteam[1]]]
    when <- as.integer(tg$Date)
    ends <- as.integer(h$released)
    ids <- vapply(seq_len(nrow(tg)), function(i) {
      use <- which(ends < when[i] - 1L)
      same <- use[h$sp_hand[use] == tg$sp_hand[i]]
      if (length(same)) return(same[length(same)])
      if (!length(use)) stop("Missing prior batting order")
      use[length(use)]
    }, integer(1))
    tg[, `:=`(src = h$gid[ids], lineup_final = h$released[ids],
               same_hand = h$sp_hand[ids] == sp_hand)]
    tg
  }))
  stopifnot(nrow(sources) == nrow(targets) * 2L, !anyDuplicated(sources[, .(gid, batteam)]),
            all(sources$lineup_final < sources$Date - 1L),
            all(sources$pitcher_final < sources$Date - 1L),
            all(sources$gid != sources$src & sources$gid != sources$pitcher_src))
  order <- merge(sources[, .(gid, batteam, src)],
                 hitters[, .(src = gid, batteam, batter, bathand, seq, slot, sw)],
                 by = c("src", "batteam"), allow.cartesian = TRUE)
  list(starters = starts[, .(gid, pitteam, sp, sp_hand)],
       lineup = order[, src := NULL], evidence = sources)
}

# The replay reads the already parsed archive. Never refresh the feeds implicitly.
historical_inputs <- function(P, G, out) {
  source(file.path(SRC, "statsapi_pa.R"), local = TRUE)
  feed_schedule <- function(season) readRDS(file.path(FEED_DIR, sprintf("schedule_%d.rds", season)))
  statsapi_parsed <- function(season) readRDS(file.path(FEED_DIR, sprintf("parsed_%d.rds", season)))
  chadwick_register <- function() readRDS(REGISTER)
  latest <- fread(file.path(out, "market.csv"), select = c("game_pk", "date", "completed"))
  latest[, `:=`(date = as.Date(date), completed = as.Date(completed))]
  raw <- statsapi_games(2026, raw = TRUE)
  pa <- statsapi_pa(2026, raw = TRUE)
  stopifnot(!anyDuplicated(raw$game_pk), !anyDuplicated(latest$game_pk),
            nrow(raw) == 2429L, setequal(raw$game_pk, latest$game_pk),
            setequal(raw$game_pk, pa$game_pk),
            all(raw$Date == latest$date[match(raw$game_pk, latest$game_pk)]))
  raw[, gid := paste0("MLB", game_pk)]
  pa[, gid := paste0("MLB", game_pk)]
  dates <- rbindlist(lapply(2015:2025, function(yr) {
    dt <- fread(retro_file(yr, "gameinfo"), select = c("gid", "gametype", "date", "suspend"))
    dt[gametype == "regular", .(gid, final = as.Date(ifelse(is.na(suspend) | suspend == "",
                                                   as.character(date), as.character(suspend)), "%Y%m%d"))]
  }))
  G[, game_pk := NA_integer_]
  G <- rbind(G, raw[, names(G), with = FALSE])
  P <- rbind(P, pa[, names(P), with = FALSE])
  dates <- rbind(dates, latest[, .(gid = paste0("MLB", game_pk), final = completed)])
  stopifnot(!anyDuplicated(G$gid), !anyDuplicated(dates$gid), setequal(G$gid, dates$gid),
            setequal(G$gid, P$gid), !anyNA(dates$final))
  G[, `:=`(played = Date, hometeam = canonical_club(hometeam), visteam = canonical_club(visteam))]
  # No scores, batting order, game-length fields or weather in the target table.
  targets <- G[season >= 2016, .(gid, game_pk, Date, season, site, visteam, hometeam)]
  G[, Date := dates$final[match(gid, dates$gid)]]
  release <- G$Date[match(P$gid, G$gid)]
  stopifnot(all(G$Date >= G$played), all(release >= P$Date), !anyNA(G$hruns), !anyNA(G$vruns),
            all(as.integer(format(G$Date, "%Y")) == G$season))
  P[, `:=`(Date = release, batteam = canonical_club(batteam), pitteam = canonical_club(pitteam))]
  stopifnot(all(P$batteam != P$pitteam))
  G <- G[, .(gid, game_pk, played, Date, season, hometeam, visteam, site, hruns, vruns)]
  fwrite(G, file.path(out, "completed.csv"))
  fwrite(pa[, .(roe = sum(event == "field_error")), by = .(gid, team = canonical_club(pitteam))],
         file.path(out, "roe26.csv"))
  # A completed game enters the defensive aggregate once, even across a suspension.
  der <- P[outcome %in% c("single", "double", "triple", "out_ip"),
           .(bip = .N, outs = sum(outcome == "out_ip")), by = .(gid, Date, season, team = pitteam)]
  # A resumed game may even switch venues. Apply one game-level park adjustment
  # here so the full-game fielding error total is subtracted exactly once.
  der[, site := G$site[match(gid, G$gid)]]
  stopifnot(!anyDuplicated(der[, .(gid, team)]))
  saveRDS(der, file.path(out, "defense.rds"))
  list(plays = P, games = G, targets = targets)
}
