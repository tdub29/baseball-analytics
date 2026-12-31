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

# `listed` (gid, pitteam, sp, sp_hand) replaces the guess before the opposing order is projected.
pregame_players <- function(targets, games, hitters, sp, listed = NULL) {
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
  if (!is.null(listed)) starts[listed, on = .(gid, pitteam), `:=`(sp = i.sp, sp_hand = i.sp_hand)]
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

# MLB's listed starter and the opening batting order for every game since 2016.
# The listing is the schedule's last stored probable. It is not rewritten to whoever
# pitched, so a late scratch stays listed. The order is the nine who started, never
# who later batted. Neither archive records when it was posted.
posted_players <- function(G) {
  source(file.path(SRC, "statsapi_pa.R"), local = TRUE)
  person <- as.data.table(readRDS(REGISTER))
  person <- person[!is.na(key_mlbam) & !is.na(key_retro) & key_retro != "",
                   .(mlbam = as.integer(key_mlbam), retro = key_retro)]
  cache <- rbindlist(lapply(list.files("data/mlb/raw/statsapi_lineups", "^20(1[6-9]|2[0-6])-.*[.]rds$",
                                       full.names = TRUE), function(f) as.data.table(readRDS(f))))
  cache[, Date := as.Date(Date)]
  # Final scores only pair the two archives' keys for the same past game.
  keys <- pk_crosswalk(G[season %in% 2016:2025, .(gid, Date = played, hometeam, visteam, hruns, vruns)],
                       cache[, .(game_pk, Date, home_id, away_id, home_score, away_score)])
  keys <- rbind(keys, G[season == 2026, .(gid, game_pk)])
  cache <- merge(merge(cache, keys, by = "game_pk"), G[, .(gid, season, hometeam, visteam)], by = "gid")
  stopifnot(!anyDuplicated(cache$gid), sum(cache$season == 2026) == 2429L)
  starters <- rbind(cache[, .(gid, pitteam = hometeam, id = home_sp)], cache[, .(gid, pitteam = visteam, id = away_sp)])
  starters <- starters[!is.na(id), .(gid, pitteam, sp = to_retro(id, person))]
  slots <- paste0("start_l", 1:9)
  past <- rbindlist(lapply(2016:2025, function(yr)
    fread(retro_file(yr, "teamstats"), select = c("gid", "team", "stattype", "gametype", slots))))
  past <- melt(past[gametype == "regular" & stattype == "value"], id.vars = c("gid", "team"),
               measure.vars = slots, value.name = "batter")
  past <- past[, .(gid, batteam = canonical_club(team), slot = as.integer(sub("start_l", "", variable)), batter)]
  now <- rbindlist(lapply(c("home", "away"), function(s) rbindlist(lapply(1:9, function(i)
    cache[season == 2026, .(gid, batteam = if (s == "home") hometeam else visteam, slot = i,
                            batter = to_retro(get(paste0(s, "_bat", i)), person))]))))
  list(starters = starters, order = rbind(past, now))
}

# Swap posted names into a projection. Plays supply only fixed handedness, never identity.
name_players <- function(targets, projected, listed, order, plays) {
  throws <- plays[, .N, by = .(sp = pitcher, pithand)][order(-N)][!duplicated(sp)]
  bats <- plays[, .N, by = .(season, batter, bathand)][order(-N)]
  ever <- bats[, .(N = sum(N)), by = .(batter, bathand)][order(-N)][!duplicated(batter)]
  bats <- bats[!duplicated(bats[, .(season, batter)])]
  starters <- copy(projected$starters)
  starters[listed, on = .(gid, pitteam), named := i.sp]
  starters[!is.na(named), `:=`(sp = named, sp_hand = fcoalesce(throws$pithand[match(named, throws$sp)], "R"))]
  evidence <- copy(projected$evidence)
  evidence[starters, on = .(gid, pitteam), `:=`(used_sp = i.sp, used_hand = i.sp_hand, listed = !is.na(i.named))]
  slots <- merge(order, targets[, .(gid, season)], by = "gid")
  slots[bats, on = .(season, batter), bathand := i.bathand]
  slots[is.na(bathand), bathand := fcoalesce(ever$bathand[match(batter, ever$batter)], "R")]
  stopifnot(nrow(slots) == 18L * nrow(targets), !anyDuplicated(slots[, .(gid, batteam, slot)]),
            !anyDuplicated(slots[, .(gid, batter)]), !anyNA(slots$batter), all(nzchar(slots$batter)),
            nrow(starters) == 2L * nrow(targets), !anyNA(starters$sp))
  list(starters = starters[, .(gid, pitteam, sp, sp_hand)],
       lineup = slots[, .(gid, batteam, batter, bathand, seq = slot, slot, sw = FALSE)], evidence = evidence)
}

# Date every play by when its game ended and save what the defense feature reads.
save_history <- function(P, G, pa, out) {
  release <- G$Date[match(P$gid, G$gid)]
  stopifnot(all(G$Date >= G$played), all(release >= P$Date), !anyNA(G$hruns), !anyNA(G$vruns),
            all(as.integer(format(G$Date, "%Y")) == G$season))
  P[, `:=`(Date = release, batteam = canonical_club(batteam), pitteam = canonical_club(pitteam))]
  stopifnot(all(P$batteam != P$pitteam))
  fwrite(G[, .(gid, game_pk, played, Date, season, hometeam, visteam, site, hruns, vruns)], file.path(out, "completed.csv"))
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
  P
}

# The five model inputs from expected counts, team run margin and defense.
pregame_design <- function(F, G, out) {
  # The original linear weights use 2015 and 2016, so start GLM training in 2017.
  P <- outcome_matrix(rbindlist(lapply(2015:2016, retro_pa)))
  tg <- P[, c(lapply(.SD, sum), list(R = sum(runs))), by = .(gid, batteam), .SDcols = OUT8]
  rv_fit <- lm(reformulate(OUT8[OUT8 != "out_ip"], "R"), tg)
  rv <- c(coef(rv_fit)[OUT8[OUT8 != "out_ip"]], out_ip = 0)
  rm(P, tg)
  runs <- function(prefix, side) as.numeric(as.matrix(F[, paste0(prefix, "_", OUT8, "_", side),
                                                          with = FALSE]) %*% rv[OUT8])
  diff_runs <- function(prefix) runs(prefix, "home") - runs(prefix, "away")
  F[, `:=`(d12 = diff_runs("sp12"), d3 = diff_runs("sp3"), dpen = diff_runs("pen"))]
  tm <- rbind(G[, .(team = hometeam, Date, season, margin = hruns - vruns)],
              G[, .(team = visteam, Date, season, margin = vruns - hruns)])
  bounds <- add_season(tm[, .(start = min(Date), end = max(Date)), by = season], F)
  tm[, t := season_day(Date, season, bounds)][, n := 1]
  rdx <- function(club) {
    q <- data.frame(entity = club, Date = F$Date - 1L, season = F$season,
                    t = season_day(F$Date - 1L, F$season, bounds))
    sums <- asof_decay(transform(as.data.frame(tm), entity = team), q, c("margin", "n"), 120, 0.75)
    sums[, 1] / (sums[, 2] + 5)
  }
  F[, drd := rdx(hometeam) - rdx(visteam)]
  def <- der_gap(F, lag = 1L, forward = TRUE, replay = out)
  F[, dder := def$dder[match(gid, def$gid)]]
  F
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
  P <- save_history(P, G, pa, out)
  G <- G[, .(gid, game_pk, played, Date, season, hometeam, visteam, site, hruns, vruns)]
  list(plays = P, games = G, targets = targets)
}

# One day's games from MLB's schedule: listed starters, and a batting order once all nine are posted.
# Postponed games and the later part of a suspended game are not that day's games.
read_slate <- function(games, day) {
  games <- Filter(function(g) identical(g$officialDate, as.character(day)) &&
                    !grepl("^(Postponed|Cancelled)", g$status$detailedState), games)
  games <- games[!duplicated(vapply(games, `[[`, 0L, "gamePk"))]
  sides <- rbindlist(lapply(games, function(g) rbindlist(lapply(c("home", "away"), function(s) {
    team <- g$teams[[s]]
    starter <- team$probablePitcher
    bats <- unlist(lapply(g$lineups[[paste0(s, "Players")]], `[[`, "id"))
    data.table(game_pk = g$gamePk, side = s, club = toupper(team$team$teamCode), team = team$team$abbreviation,
               sp_id = if (is.null(starter)) NA_integer_ else starter$id,
               sp_name = if (is.null(starter)) NA_character_ else starter$fullName,
               order = list(if (length(bats) == 9L && !anyDuplicated(bats)) bats else integer()))
  }))))
  meta <- rbindlist(lapply(games, function(g) data.table(game_pk = g$gamePk, Date = day, venue_id = g$venue$id,
    first_pitch = as.POSIXct(g$gameDate, format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"))))
  list(games = meta, sides = sides)
}

# History completed before the day, and as targets the day's games plus one date from the reviewed
# replay. pregame_today.R stops unless that date reproduces its reviewed inputs.
CANARY <- as.Date("2025-09-20")
todays_inputs <- function(P, G, out) {
  source(file.path(SRC, "gamelogs.R"), local = TRUE)
  source(file.path(SRC, "statsapi_pa.R"), local = TRUE)
  day <- as.Date(Sys.getenv("PREGAME_DAY"))
  year <- as.integer(format(day, "%Y"))
  games <- readRDS(file.path(out, "slate.rds"))
  G <- fread(file.path(Sys.getenv("PREGAME_BASE"), "completed.csv"))
  G[, `:=`(Date = as.Date(Date), played = as.Date(played))]
  last <- max(G$season)                          # later seasons are read from MLB as their games finish
  stopifnot(year >= 2026L, last >= 2025L, year >= last)
  live <- Filter(function(yr) nrow(final_games(feed_schedule(yr))) > 0, setdiff(seq(last, year), last))
  pa <- rbindlist(lapply(c(if (last > 2025L) 2026:last, live), statsapi_pa, raw = TRUE))
  pa[, gid := paste0("MLB", game_pk)]
  G <- rbind(G, rbindlist(lapply(live, function(yr) {
    ended <- statsapi_parsed(yr)$games
    statsapi_games(yr, raw = TRUE)[, .(gid = paste0("MLB", game_pk), game_pk, played = Date,
      Date = ended$completed[match(game_pk, ended$game_pk)], season, hometeam = canonical_club(hometeam),
      visteam = canonical_club(visteam), site, hruns, vruns)]
  })))
  venue <- id_maps(year)$venue
  slate <- merge(games$games, dcast(games$sides, game_pk ~ side, value.var = "club"), by = "game_pk")
  slate[, site := fcoalesce(venue$site[match(venue_id, venue$venue_id)], paste0("venue", venue_id))]
  targets <- rbind(G[played == CANARY, .(gid, game_pk, Date = played, season, site, visteam, hometeam)],
                   slate[, .(gid = paste0("MLB", game_pk), game_pk, Date, season = year, site,
                             visteam = canonical_club(away), hometeam = canonical_club(home))])
  G <- G[Date < day]
  P <- rbind(P, pa[, names(P), with = FALSE])[gid %in% G$gid]
  stopifnot(setequal(P$gid, G$gid), !anyDuplicated(G$gid), !anyDuplicated(targets$gid))
  list(plays = save_history(P, G, pa[gid %in% G$gid], out), games = G, targets = targets)
}

# One row per posted hitter. No rows, with the same columns, before any order is posted.
posted_orders <- function(sides) {
  full <- which(lengths(sides$order) == 9L)
  data.table(gid = rep(sides$gid[full], each = 9L), batteam = rep(sides$club[full], each = 9L),
             slot = rep(1:9, length(full)), id = as.integer(unlist(sides$order[full])))
}

# Listed starters and posted orders for the day. A club without a listing keeps the rotation guess and
# one without a posted order keeps its last order against that throwing hand.
todays_players <- function(targets, games, hitters, sp, out) {
  source(file.path(SRC, "statsapi_pa.R"), local = TRUE)
  person <- as.data.table(readRDS(REGISTER))[!is.na(key_mlbam) & !is.na(key_retro) & key_retro != "",
                                             .(mlbam = as.integer(key_mlbam), retro = key_retro)]
  slate <- readRDS(file.path(out, "slate.rds"))
  hand <- function(id, what) {
    h <- slate$hands[[what]][match(id, slate$hands$id)]
    ifelse(h %in% c("L", "R"), h, "R")
  }
  sides <- copy(slate$sides)[, `:=`(gid = paste0("MLB", game_pk), club = canonical_club(club))]
  listed <- sides[!is.na(sp_id), .(gid, pitteam = club, sp = to_retro(sp_id, person), sp_hand = hand(sp_id, "throws"))]
  posted <- posted_orders(sides)[, .(gid, batteam, batter = to_retro(id, person), bathand = hand(id, "bats"), seq = slot, slot, sw = FALSE)]
  day <- pregame_players(targets[gid %in% sides$gid], games, hitters, sp, listed)
  day$evidence[, `:=`(listed = paste(gid, pitteam) %in% listed[, paste(gid, pitteam)],
                      posted = paste(gid, batteam) %in% posted[, paste(gid, batteam)])]
  L <- as.data.table(readRDS(file.path(Sys.getenv("PREGAME_BASE"), "features-slots.rds"))$L)
  L <- L[gid %in% targets$gid & Date == CANARY]
  lineup <- rbind(L[, .(gid, batteam, batter, bathand, seq, slot, sw)], posted,
                  day$lineup[!posted, on = .(gid, batteam)][, .(gid, batteam, batter, bathand, seq, slot, sw)])
  starters <- rbind(unique(L[, .(gid, pitteam = opp, sp, sp_hand)]), day$starters)
  stopifnot(nrow(lineup) == 18L * nrow(targets), !anyDuplicated(lineup[, .(gid, batteam, slot)]), !anyNA(lineup$batter),
            nrow(starters) == 2L * nrow(targets), !anyDuplicated(starters[, .(gid, pitteam)]), !anyNA(starters$sp))
  list(starters = starters, lineup = lineup, evidence = day$evidence)
}
