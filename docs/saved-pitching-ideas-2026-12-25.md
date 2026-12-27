# Pitching and scouting ideas from saved posts, 2026-12-25

None of these has been tested here. Numbers are the authors' claims unless stated. Any of them that becomes a model or a shown score goes through the predictive-modeling review first.

## Testable with public Statcast data

1. **Movement the spin does not explain.** Predict movement from velocity, spin rate and spin axis, then keep actual minus predicted. Large leftovers suggest seam-shifted wake. Examples: [Brad Keller's sinker](https://x.com/georgerlewis/status/2105073571232145490) and [Jake Irvin's sweeper](https://x.com/georgerlewis/status/2105085481956577643). No code was shared.
2. **Two fastballs that look alike and split.** [Magnus Mirroring](https://ericniesen.substack.com/p/magnus-mirroring-the-high-value-fastball) lists 293 pitchers whose four-seamer and sinker spin axes are within 5 degrees but finish about 9.2 inches apart (median). The sample was chosen for that trait, and four-seam whiff rate did not improve across it. Screen: axis gap under 5 degrees, then rank by movement gap.
3. **Repeating the main pitch.** [xwOBA_enjoyer](https://x.com/i/status/2090568295271305532) finds that, with two strikes, a pitcher's primary pitch has a much better run value per 100 when thrown right after itself than after a different pitch. Compare within pitcher and count first: pitchers repeat a pitch when it is already working, which could create the whole effect.
4. **Hitter power zones.** [@MNewell_11](https://x.com/MNewell_11/status/2121645694469747126) maps where each hitter does damage, then grades pitchers on avoiding those spots. Shrink small samples toward the league map.
5. **Pitch efficiency.** [eephus](https://x.com/ARKNDJL/status/2106078141546475530) compares pitches per inning and per at-bat with league average for pitchers and hitters.
6. **Arsenal grades partly repeat stuff.** [Driveline's R&D podcast](https://x.com/i/status/1923964817221570895) notes arsenal metrics are not independent of stuff, since harder throwers get bigger velocity gaps between pitches. Before adding an arsenal or pitch-count feature, test whether it improves held-out error with velocity and Stuff+ already in the model.

## Baseline to beat

**Strikeouts minus walks per batter faced.** [Tangotiger](https://x.com/tangotiger/status/2110376629155545547) notes that heavy modeling barely improves on it. Report every pitcher projection as its gain over this number on held-out seasons.

## Do not label a pitcher from pitch shapes alone

[ThornesThrows](https://x.com/ThornesThrows/status/1965048354670625082) lists 13 body and grip factors behind "pronator" and "supinator" labels, from torso lean and arm slot to thumb placement. Two uses:

- Say "supination-biased arsenal", which movement data can show, not "supinator", which it cannot.
- Do not compare the label across seasons without arm slot. Losing 10 degrees of torso lean can make a pitcher look like the other type, and low-level pitchers change with velocity and slot. This matters for transfer-portal scoring.

## Needs video

- **Pitch tipping.** [Trevor Megill, by @BenjaminKite__](https://x.com/BenjaminKite__/status/2121631986066338034): the model called 60% of pitches with 90% or more confidence and was right on 91% of those, one second before peak leg lift, from glove and hand position. [Mason Miller](https://x.com/BenjaminKite__/status/2121037800006922440): glove depth plus posture raised slider or fastball calls from 56% to 73%. Neither post says how it was validated. Before believing a result like this, hold out whole games, compare with always guessing the most common pitch, and report coverage next to accuracy.
- **Camera calibration.** [@tomdoyo](https://x.com/tomdoyo/status/2111894593604046857) measures backstop, base paths and home circle from satellite images, which gives reference points of known size in broadcast video.
- **Showing a pose model.** [@903124S](https://x.com/903124S/status/2136094053376934216) colors each joint on the body by how much it matters, in place of a bar chart.

## Command measured from intent

A [free-throw study](https://doi.org/10.1038/s41598-026-78848-w) builds an accuracy metric from 20,000+ tracked shots, [per Luke Blomm](https://x.com/LukeBlomm/status/2121715334583652515). Free throws have a known target, which pitches do not. The paper has not been read yet; the fetch failed.

## Added 2026-12-27, from recovered likes

Untested here, like the rest of this file.

- **Expected damage from the pitch alone.** [xDamage, by @Kfsharp4](https://x.com/Kfsharp4/status/1669434154587508757) predicts xwOBA on a swing from pitch shape, release and location, with no exit velocity. Uses: flag hittable pitches a hitter missed or took. The author reports an average of .353 on outs and .389 on extra-base hits, a small gap, and says it ignores hitter ability, so power hitters beat it over a season. No held-out test was shown.
- **Average with runners in scoring position is mostly noise.** A [reliability chart by @BenResnic_](https://x.com/BenResnic_/status/1958294660457410720) stays near 0.05 through 600 plate appearances, against about 0.3 for overall average (read off the chart). Do not use it as a hitter skill.
- **Side of the rubber, from video.** [@brewerhendrix](https://x.com/brewerhendrix/status/1919964660511523198) locates the rubber, then compares the back ankle with its center at peak leg lift, because release point alone does not show where a pitcher stands. Simple template matching first boxed the wrong object; the working version was shown on single frames, not a full set of pitchers.
