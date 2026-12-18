#!/usr/bin/env python3
"""1-Click 1D Cellular Automaton CGI handler and static SVG generator.

Serves zero-CGI GitHub Profile README views by pre-rendering monochrome SVGs
for each clickable top-row seed tile (tile_0.svg .. tile_{WIDTH-1}.svg) and the
resulting cascade (cascade.svg). Invoked as CGI only when a visitor clicks a
top-row tile.
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import urllib.parse

# ---------------------------------------------------------------------------
# Configuration (can also be overridden via AUTOMATON_* environment variables)
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GITHUB_USER = os.environ.get("AUTOMATON_GITHUB_USER", "dreizehnutters")
BASE_URL = os.environ.get("AUTOMATON_BASE_URL", "https://xn--mbius-jua.band").rstrip("/")
CGI_URL = os.environ.get("AUTOMATON_CGI_URL", f"{BASE_URL}/automaton.py")
ASSETS_URL = os.environ.get("AUTOMATON_ASSETS_URL", f"{BASE_URL}/automaton").rstrip("/")
ASSETS_DIR = os.environ.get("AUTOMATON_ASSETS_DIR", os.path.join(SCRIPT_DIR, "automaton"))
STATE_FILE = os.environ.get("AUTOMATON_STATE_FILE", os.path.join(ASSETS_DIR, "state.json"))

WIDTH = int(os.environ.get("AUTOMATON_WIDTH", "17"))
ROWS = int(os.environ.get("AUTOMATON_ROWS", "24"))
RULE = int(os.environ.get("AUTOMATON_RULE", "30"))

# Visual specification (monochrome dark card, crisp on GitHub Light & Dark)
CELL_SIZE = 18
CELL_INSET = 1
CELL_DRAW_SIZE = 16
CELL_RADIUS = 3
BG_COLOR = "#0d1117"
INACTIVE_COLOR = "#21262d"
ACTIVE_COLOR = "#f0f6fc"

# Obvious bots / prefetchers whose requests should not mutate state
BOT_UA_KEYWORDS = (
    "bot",
    "crawler",
    "spider",
    "preview",
    "curl",
    "wget",
    "camo",
    "slack",
    "discord",
    "facebook",
    "twitter",
)


def default_seed(width: int = WIDTH) -> list[int]:
    """Return initial seed row with a single active cell in the center."""
    seed = [0] * width
    seed[width // 2] = 1
    return seed


def is_valid_seed(seed: object, width: int = WIDTH) -> bool:
    """Check whether seed is a non-degenerate list of 0/1 ints of length width."""
    if not isinstance(seed, list) or len(seed) != width:
        return False
    if any(bit not in (0, 1) or isinstance(bit, bool) for bit in seed):
        return False
    total = sum(seed)
    return 0 < total < width


def step_row(row: list[int], rule: int = RULE) -> list[int]:
    """Compute the next generation using periodic (wrap-around) boundary conditions."""
    width = len(row)
    next_row = [0] * width
    for i in range(width):
        left = row[(i - 1) % width]
        center = row[i]
        right = row[(i + 1) % width]
        pattern = (left << 2) | (center << 1) | right
        next_row[i] = (rule >> pattern) & 1
    return next_row


def compute_cascade(seed: list[int], rows: int = ROWS, rule: int = RULE) -> list[list[int]]:
    """Compute `rows` generations strictly below the seed row."""
    generations: list[list[int]] = []
    current = seed
    for _ in range(rows):
        current = step_row(current, rule)
        generations.append(current)
    return generations


def render_tile_svg(active: int) -> str:
    """Render a single 18x18 top-row seed tile SVG."""
    fill = ACTIVE_COLOR if active else INACTIVE_COLOR
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{CELL_SIZE}" height="{CELL_SIZE}" '
        f'viewBox="0 0 {CELL_SIZE} {CELL_SIZE}">'
        f'<rect width="{CELL_SIZE}" height="{CELL_SIZE}" fill="{BG_COLOR}"/>'
        f'<rect x="{CELL_INSET}" y="{CELL_INSET}" '
        f'width="{CELL_DRAW_SIZE}" height="{CELL_DRAW_SIZE}" '
        f'rx="{CELL_RADIUS}" fill="{fill}"/>'
        f"</svg>\n"
    )


def render_cascade_svg(generations: list[list[int]], width: int = WIDTH) -> str:
    """Render the (WIDTH*18) x (ROWS*18) cascade SVG."""
    svg_width = width * CELL_SIZE
    svg_height = len(generations) * CELL_SIZE
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{svg_width}" height="{svg_height}" '
        f'viewBox="0 0 {svg_width} {svg_height}">',
        f'<rect width="{svg_width}" height="{svg_height}" fill="{BG_COLOR}"/>',
    ]
    for y, row in enumerate(generations):
        py = y * CELL_SIZE + CELL_INSET
        for x, bit in enumerate(row):
            px = x * CELL_SIZE + CELL_INSET
            fill = ACTIVE_COLOR if bit else INACTIVE_COLOR
            parts.append(
                f'<rect x="{px}" y="{py}" '
                f'width="{CELL_DRAW_SIZE}" height="{CELL_DRAW_SIZE}" '
                f'rx="{CELL_RADIUS}" fill="{fill}"/>'
            )
    parts.append("</svg>\n")
    return "\n".join(parts)


def atomic_write(path: str, content: str) -> None:
    """Atomically write UTF-8 text to `path` via `<path>.<pid>.tmp` + os.replace."""
    tmp_path = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def render_readme_html() -> str:
    """Generate the centered HTML snippet for GitHub Profile README.md."""
    tiles = "".join(
        f'<a href="{CGI_URL}?x={i}">'
        f'<img src="{ASSETS_URL}/tile_{i}.svg" width="{CELL_SIZE}" height="{CELL_SIZE}" alt="{i}">'
        f"</a>"
        for i in range(WIDTH)
    )
    cascade_width = WIDTH * CELL_SIZE
    cascade_height = ROWS * CELL_SIZE
    return (
        "<!-- AUTOMATON:START -->\n"
        '<div align="center">\n'
        f"  {tiles}<br>\n"
        f'  <img src="{ASSETS_URL}/cascade.svg" width="{cascade_width}" height="{cascade_height}" '
        'alt="1D Cellular Automaton">\n'
        "</div>\n"
        "<!-- AUTOMATON:END -->"
    )


def parse_state_data(raw: str) -> list[int]:
    """Parse state.json content and return a valid non-degenerate seed row."""
    if not raw.strip():
        return default_seed()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return default_seed()

    seed = data.get("seed") if isinstance(data, dict) else data
    if is_valid_seed(seed, WIDTH):
        return list(seed)
    return default_seed()


def serialize_state(seed: list[int]) -> str:
    """Serialize state.json content."""
    payload = {
        "width": WIDTH,
        "rows": ROWS,
        "rule": RULE,
        "seed": seed,
    }
    return json.dumps(payload, indent=2) + "\n"


def write_all_assets(seed: list[int]) -> None:
    """Write all top-row tile SVGs and cascade.svg atomically."""
    for i, bit in enumerate(seed):
        tile_path = os.path.join(ASSETS_DIR, f"tile_{i}.svg")
        atomic_write(tile_path, render_tile_svg(bit))
    generations = compute_cascade(seed, ROWS, RULE)
    cascade_path = os.path.join(ASSETS_DIR, "cascade.svg")
    atomic_write(cascade_path, render_cascade_svg(generations, WIDTH))


def init_automaton() -> None:
    """Initialize directories, state.json, all SVGs, and print README HTML."""
    os.makedirs(ASSETS_DIR, exist_ok=True)
    state_parent = os.path.dirname(os.path.abspath(STATE_FILE))
    if state_parent:
        os.makedirs(state_parent, exist_ok=True)

    seed = default_seed(WIDTH)
    with open(STATE_FILE, "a+", encoding="utf-8") as state_fh:
        fcntl.flock(state_fh.fileno(), fcntl.LOCK_EX)
        try:
            state_fh.seek(0)
            state_fh.truncate()
            state_fh.write(serialize_state(seed))
            state_fh.flush()
            os.fsync(state_fh.fileno())
            write_all_assets(seed)
        finally:
            fcntl.flock(state_fh.fileno(), fcntl.LOCK_UN)

    print(render_readme_html())


def is_bot_request() -> bool:
    """Return True if the request looks like a bot, prefetcher, or non-GET probe."""
    method = os.environ.get("REQUEST_METHOD", "GET").strip().upper()
    if method and method != "GET":
        return True
    ua = os.environ.get("HTTP_USER_AGENT", "").strip().lower()
    if not ua:
        return True
    return any(keyword in ua for keyword in BOT_UA_KEYWORDS)


def parse_click_index() -> int | None:
    """Extract and validate integer query parameter `x` (0 <= x < WIDTH)."""
    query = os.environ.get("QUERY_STRING", "")
    params = urllib.parse.parse_qs(query, keep_blank_values=False)
    values = params.get("x")
    if not values:
        return None
    try:
        x = int(values[0])
    except ValueError:
        return None
    if 0 <= x < WIDTH:
        return x
    return None


def toggle_cell(x: int) -> None:
    """Lock state.json, toggle cell `x` (with degenerate guard), and update SVGs."""
    os.makedirs(ASSETS_DIR, exist_ok=True)
    state_parent = os.path.dirname(os.path.abspath(STATE_FILE))
    if state_parent:
        os.makedirs(state_parent, exist_ok=True)

    with open(STATE_FILE, "a+", encoding="utf-8") as state_fh:
        fcntl.flock(state_fh.fileno(), fcntl.LOCK_EX)
        try:
            state_fh.seek(0)
            seed = parse_state_data(state_fh.read())

            candidate = list(seed)
            candidate[x] ^= 1

            # Degenerate-state guard: prevent all-0 or all-1 seed rows
            total = sum(candidate)
            if total == 0 or total == WIDTH:
                return

            state_fh.seek(0)
            state_fh.truncate()
            state_fh.write(serialize_state(candidate))
            state_fh.flush()
            os.fsync(state_fh.fileno())

            tile_path = os.path.join(ASSETS_DIR, f"tile_{x}.svg")
            atomic_write(tile_path, render_tile_svg(candidate[x]))

            generations = compute_cascade(candidate, ROWS, RULE)
            cascade_path = os.path.join(ASSETS_DIR, "cascade.svg")
            atomic_write(cascade_path, render_cascade_svg(generations, WIDTH))
        finally:
            fcntl.flock(state_fh.fileno(), fcntl.LOCK_UN)


def send_redirect() -> None:
    """Output CGI HTTP 302 redirect back to the GitHub profile."""
    sys.stdout.write("Status: 302 Found\n")
    sys.stdout.write(f"Location: https://github.com/{GITHUB_USER}\n")
    sys.stdout.write("Cache-Control: no-store\n")
    sys.stdout.write("\n")
    sys.stdout.flush()


def handle_cgi() -> None:
    """Handle an incoming CGI click request."""
    try:
        if not is_bot_request():
            x = parse_click_index()
            if x is not None:
                toggle_cell(x)
    except Exception as exc:
        sys.stderr.write(f"automaton.py error: {exc}\n")
        sys.stderr.flush()
    send_redirect()


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--init":
        init_automaton()
    else:
        handle_cgi()


if __name__ == "__main__":
    main()
