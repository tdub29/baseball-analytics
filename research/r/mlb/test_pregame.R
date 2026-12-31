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
message("Projection checks passed")
