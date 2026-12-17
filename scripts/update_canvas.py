import json
import os
import re
import sys

USERNAME = "dreizehnutters"
REPO = f"{USERNAME}/{USERNAME}"
SIZE = 10

COLORS = {
    "red": "🟥",
    "orange": "🟧",
    "yellow": "🟨",
    "green": "🟩",
    "blue": "🟦",
    "purple": "🟪",
    "black": "⬛",
    "white": "⬜",
}

def load_grid():
    if os.path.exists("canvas.json"):
        with open("canvas.json", "r") as f:
            return json.load(f)
    return [["white" for _ in range(SIZE)] for _ in range(SIZE)]

def save_grid(grid):
    with open("canvas.json", "w") as f:
        json.dump(grid, f)

def render_table(grid):
    lines = ["<table>"]
    for y in range(SIZE):
        row = ["  <tr>"]
        for x in range(SIZE):
            emoji = COLORS.get(grid[y][x], "⬜")
            title = f"place:+{x},{y}+blue"
            body = "Change+'blue'+in+the+title+to:+red,+orange,+yellow,+green,+blue,+purple,+black,+or+white.+Then+click+Submit!"
            url = f"https://github.com/{REPO}/issues/new?title={title}&body={body}"
            row.append(f'    <td><a href="{url}">{emoji}</a></td>')
        row.append("  </tr>")
        lines.append("\n".join(row))
    lines.append("</table>")
    return "\n".join(lines)

def update_readme(table_html):
    with open("README.md", "r", encoding="utf-8") as f:
        content = f.read()

    pattern = r"(<!-- PLACE:START -->).*?(<!-- PLACE:END -->)"
    replacement = f"\\1\n{table_html}\n\\2"
    updated = re.sub(pattern, replacement, content, flags=re.DOTALL)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(updated)

if __name__ == "__main__":
    grid = load_grid()

    # Expected issue title format: "place: 3,4 red"
    if len(sys.argv) > 1:
        match = re.match(r"place:\s*(\d+)\s*,\s*(\d+)\s+(\w+)", sys.argv[1].strip().lower())
        if match:
            x, y, color = int(match.group(1)), int(match.group(2)), match.group(3)
            if 0 <= x < SIZE and 0 <= y < SIZE and color in COLORS:
                grid[y][x] = color
                save_grid(grid)

    update_readme(render_table(grid))
