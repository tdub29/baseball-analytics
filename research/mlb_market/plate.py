"""Render the 2026 pitch and market trade plate from reviewed aggregates."""

import argparse
import json
import math
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from xml.sax.saxutils import escape

WINDOWS = (5, 10, 15, 30)
TITLE = "Trades around MLB pitches"
EVENT_TITLE = "Price changes around MLB pitches"
EVENTS = (
    ("home_run", "Home runs"),
    ("strikeout", "Strikeouts"),
)
BG, INK, MUTED = "#10141B", "#F2EEE6", "#B0BBC9"
AMBER, AQUA, RULE, GRID = "#FFAD43", "#6AD6D0", "#48505B", "#343D48"

DIGITS = {
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 10000 11110 00001 00001 11110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    ".": "00 00 00 00 00 11 11",
    "%": "1100001 1100010 0000100 0001000 0010000 0100011 1000011",
}


def load_renderer(path):
    if path is None:
        for ancestor in Path(__file__).resolve().parents:
            candidate = ancestor / "personal-site" / "_slides" / "render_sports.py"
            if candidate.is_file():
                path = candidate
                break
        else:
            raise FileNotFoundError(
                "Pass --renderer with the path to personal-site/_slides/render_sports.py"
            )
    if not path.is_file():
        raise FileNotFoundError(path)
    spec = spec_from_file_location("render_sports", path)
    renderer = module_from_spec(spec)
    spec.loader.exec_module(renderer)
    return renderer


def read_coverage(path):
    source = json.loads(path.read_text(encoding="utf-8-sig"))
    games, total_games, pitches = (source[key] for key in ("games", "total_games", "pitches"))
    counts = [source["counts"][str(window)] for window in WINDOWS]
    if any(type(value) is not int for value in [games, total_games, pitches, *counts]):
        raise ValueError("Game, pitch and trade coverage counts must be integers")
    if not (0 < games <= total_games and 0 < pitches):
        raise ValueError("Coverage requires matched games and timed pitches")
    if counts != sorted(counts) or not (0 <= counts[0] and counts[-1] <= pitches):
        raise ValueError("Coverage counts must be nondecreasing and within the pitch sample")
    events = source.get("events")
    if events is not None:
        for key, _ in EVENTS:
            event = events[key]
            n, total, mean = (event[field] for field in ("n", "total", "mean_cents"))
            if type(n) is not int or type(total) is not int or not 0 <= n <= total <= pitches:
                raise ValueError(f"Invalid pitch counts for {key}")
            if n == 0 and mean is None:
                continue
            if type(mean) not in (int, float) or not -100 <= mean <= 100:
                raise ValueError(f"Invalid price change, in cents, for {key}")
        if sum(events[key]["n"] for key, _ in EVENTS) > counts[-1]:
            raise ValueError("Event pairs cannot exceed total paired pitches")
        if sum(events[key]["total"] for key, _ in EVENTS) > pitches:
            raise ValueError("Event pitches cannot exceed the timed pitch sample")
    return games, total_games, pitches, counts, events


def draw_number(ax, renderer, value):
    patterns = [DIGITS[symbol].split() for symbol in value]
    columns = sum(len(pattern[0]) + 1 for pattern in patterns) - 1
    x = 57.5
    step = min(5.4, 166 / (columns - 1))
    for pattern in patterns:
        for row, cells in enumerate(pattern):
            for column, lit in enumerate(cells):
                if lit == "1":
                    ax.add_patch(
                        renderer.Circle(
                            (x + column * step, 150 + row * step),
                            step * 0.37,
                            facecolor=AMBER,
                            edgecolor="none",
                            zorder=3,
                        )
                    )
        x += (len(pattern[0]) + 1) * step


def compose(renderer, games, total_games, pitches, counts):
    fig, ax = renderer.canvas(BG)
    text, rule, rect = renderer.text, renderer.rule, renderer.Rectangle
    rates = [count / pitches for count in counts]
    percentages = [f"{rate:.1%}" for rate in rates]

    text(ax, 56, 24, "2026 MLB REGULAR SEASON", 11, MUTED, renderer.BOLD)
    text(ax, 56, 41, TITLE, 27, INK, renderer.SPACE)
    text(ax, 56, 78, "Polymarket full-game moneyline trades", 13, MUTED)
    rule(ax, 56, 102, 488, 102, RULE)

    text(ax, 56, 119, "WITHIN 30 SECONDS EACH SIDE", 11, AMBER, renderer.BOLD)
    draw_number(ax, renderer, percentages[-1])
    text(ax, 56, 194, "of timed pitches had\ntrades before and after", 16, INK, renderer.BOLD)
    text(ax, 56, 238, f"{counts[-1]:,} of {pitches:,} pitches", 12, MUTED)

    chart_left, axis_left, axis_right = 253, 306, 439
    text(ax, chart_left, 119, "TRADE COVERAGE BY WINDOW", 11, INK, renderer.BOLD)
    for tick in (0, 0.5, 1):
        x = axis_left + (axis_right - axis_left) * tick
        text(ax, x, 140, f"{tick:.0%}", 9.5, MUTED, align="center")
        rule(ax, x, 156, x, 248, GRID, 0.7)
    for row, (window, rate, percent) in enumerate(zip(WINDOWS, rates, percentages)):
        y = 167 + row * 23
        last = window == WINDOWS[-1]
        text(ax, chart_left, y - 7, f"{window} sec", 12, INK, renderer.BOLD if last else renderer.BODY)
        text(ax, 488, y - 7, percent, 12.5, AMBER if last else INK, renderer.SPACE, "right")
        if rate > 0:
            ax.add_patch(
                rect(
                    (axis_left, y - 3),
                    (axis_right - axis_left) * rate,
                    6,
                    facecolor=AMBER if last else AQUA,
                    linewidth=0,
                    zorder=3,
                )
            )

    rule(ax, 56, 266, 488, 266, RULE)
    text(
        ax,
        56,
        276,
        f"Moneyline markets matched to {games:,} of {total_games:,} games reviewed.",
        12,
        INK,
        renderer.BOLD,
    )
    text(
        ax,
        56,
        296,
        "Windows run before pitch start and after pitch end. Block time can lag the trade.",
        10.5,
        MUTED,
    )
    text(ax, 56, 314, "MLB StatsAPI and the Wang and Li Polymarket trade archive", 10.5, MUTED)

    by_window = ", ".join(
        f"{seconds}s {percent} ({count:,})"
        for seconds, percent, count in zip(WINDOWS, percentages, counts)
    )
    description = (
        f"2026 MLB regular season. Among {pitches:,} timed pitches in {games:,} of {total_games:,} "
        "games matched to a Polymarket full-game moneyline, share with a trade block strictly "
        f"before pitch start and strictly after pitch end within each window. {by_window}. "
        "Block time can lag the trade. Sources are MLB StatsAPI and the Wang and Li Polymarket "
        "trade archive, v2026-12-24.1."
    )
    return fig, description


def compose_events(renderer, games, total_games, pitches, counts, events):
    fig, ax = renderer.canvas(BG)
    text, rule, rect = renderer.text, renderer.rule, renderer.Rectangle
    paired_rate = f"{counts[-1] / pitches:.1%}"

    text(ax, 56, 24, "2026 MLB REGULAR SEASON", 11, MUTED, renderer.BOLD)
    text(ax, 56, 41, EVENT_TITLE, 25, INK, renderer.SPACE)
    text(ax, 56, 77, "Polymarket batting-team moneyline", 13, MUTED)
    rule(ax, 56, 102, 488, 102, RULE)

    text(ax, 56, 116, "PITCH RESULT", 11, MUTED, renderer.BOLD)
    text(ax, 488, 116, "MEAN CHANGE · CENTS PER $1 CONTRACT", 11, MUTED, renderer.BOLD, "right")

    largest = max((abs(events[key]["mean_cents"]) for key, _ in EVENTS if events[key]["n"]), default=0)
    largest = max(largest, 0.01)
    unit = 10 ** math.floor(math.log10(largest))
    bound = math.ceil(largest / unit) * unit
    midpoint, half_width = 292, 103
    for tick in (-bound, 0, bound):
        x = midpoint + tick / bound * half_width
        text(ax, x, 137, f"{tick:+g}" if tick else "0", 10, MUTED, align="center")
        rule(ax, x, 152, x, 240, RULE if tick == 0 else GRID, 1 if tick == 0 else 0.65)

    description_rows = []
    for row, ((key, label), color) in enumerate(zip(EVENTS, (AMBER, AQUA))):
        y = 174 + 47 * row
        event = events[key]
        count, total, mean = (event[field] for field in ("n", "total", "mean_cents"))
        text(ax, 56, y - 13, label, 16, INK, renderer.BOLD)
        text(ax, 56, y + 7, f"{count:,} of {total:,} paired", 10.5, MUTED)
        if count == 0:
            text(ax, 488, y - 8, "No pairs", 13, MUTED, align="right")
            description_rows.append(f"{label}, no pairs among {total:,} timed pitches.")
            continue
        width = mean / bound * half_width
        if width:
            ax.add_patch(
                rect(
                    (min(midpoint, midpoint + width), y - 5.5),
                    abs(width),
                    11,
                    facecolor=color,
                    linewidth=0,
                    zorder=3,
                )
            )
        value = f"{mean:+.2f}" if round(mean, 2) else "0.00"
        text(ax, 488, y - 12.5, value, 21, color, renderer.SPACE, "right")
        description_rows.append(f"{label}, {value} cents across {count:,} of {total:,} timed pitches.")

    rule(ax, 56, 254, 488, 254, RULE)
    text(
        ax,
        56,
        263,
        f"Paired trades for {paired_rate} of {pitches:,} timed pitches across "
        f"{games:,} of {total_games:,} games.",
        11.5,
        INK,
        renderer.BOLD,
    )
    text(
        ax,
        56,
        280,
        "Last block before pitch start and first after pitch end, within 30 seconds each.",
        10.5,
        MUTED,
    )
    text(ax, 56, 295, "Block time can lag trades.", 10.5, MUTED)
    text(ax, 56, 313, "MLB StatsAPI and Polymarket trade archive (Wang and Li)", 10.5, MUTED)

    description = (
        "2026 MLB regular season. Mean change in batting-team moneyline prices, in cents per "
        f"$1 contract. {' '.join(description_rows)} "
        f"Paired trades for {counts[-1]:,} of {pitches:,} timed pitches in {games:,} of "
        f"{total_games:,} games. Compares the last trade block strictly before pitch start and "
        "first trade block strictly after pitch end, each within 30 seconds. Block time can lag "
        "trades. Sources are MLB StatsAPI and the Wang and Li Polymarket trade archive, v2026-12-24.1."
    )
    return fig, description


def save(renderer, fig, description, folder, title):
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "mlb-market.png"
    fig.savefig(png, dpi=300, facecolor=BG, metadata={"Title": title, "Description": description})
    fig.savefig(
        folder / "mlb-market.svg",
        facecolor=BG,
        metadata={"Title": title, "Description": description, "Date": None},
    )
    renderer.plt.close(fig)
    xmp = (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:description><rdf:Alt><rdf:li xml:lang="x-default">{escape(description)}'
        "</rdf:li></rdf:Alt></dc:description>"
        "</rdf:Description></rdf:RDF></x:xmpmeta>"
    )
    with renderer.Image.open(png) as image:
        image.convert("RGB").save(
            folder / "mlb-market.webp", quality=92, method=6, xmp=xmp.encode("utf-8")
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Coverage JSON")
    parser.add_argument("--output", type=Path, required=True, help="Folder for PNG, SVG and WebP")
    parser.add_argument("--renderer", type=Path, help="Path to the canonical render_sports.py")
    args = parser.parse_args()
    try:
        games, total_games, pitches, counts, events = read_coverage(args.input)
        renderer = load_renderer(args.renderer)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    if events is None:
        fig, description = compose(renderer, games, total_games, pitches, counts)
        title = TITLE
    else:
        fig, description = compose_events(renderer, games, total_games, pitches, counts, events)
        title = EVENT_TITLE
    save(renderer, fig, description, args.output, title)


if __name__ == "__main__":
    main()
