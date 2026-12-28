"""Draw the profile's contribution calendar as an animated isometric SVG."""

import json
import os
from datetime import date
from math import sqrt
from pathlib import Path
from urllib.request import Request, urlopen


def fetch_days(login):
    query = """
    query ($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }
    """
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
            "User-Agent": "github-contribution-city",
        },
    )
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])

    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [
        (date.fromisoformat(day["date"]), day["contributionCount"])
        for week in calendar["weeks"]
        for day in week["contributionDays"]
    ]


def draw_calendar(days, peak):
    # GitHub weeks start on Sunday. Keep partial weeks aligned with the grid.
    offset = days[0][0].isoweekday() % 7
    weeks = (offset + len(days) + 6) // 7
    scale = 60 / (weeks + 7)
    tiles = []
    towers = []
    for index, (_, count) in enumerate(days, start=offset):
        week, weekday = divmod(index, 7)
        x = 13.5 * (7 + week - weekday)
        y = 7.75 * (1 + week + weekday)
        tiles.append(f'    <use xlink:href="#tile" x="{x:g}" y="{y:g}"/>')
        if not count:
            continue

        # Compress spikes, leaving headroom for the earliest weeks.
        intensity = sqrt(count / peak)
        height = min(round(212 * intensity), round(y + 43))
        color = ("#25bfac", "#41d4bf", "#60e3d2", "#85ede3")[min(3, int(intensity * 4))]
        towers.append(
            f'    <g transform="translate({x:g} {y:g})" clip-path="url(#lot)">'
            f'<use class="rise" xlink:href="#tower" fill="{color}" '
            f'transform="translate(0 -{height})"/></g>'
        )

    # Draw the ground first, then the buildings from back to front.
    blocks = "\n".join(tiles + towers)
    return f'  <g transform="translate(341 79) scale({scale:.6f})">\n{blocks}\n  </g>'


def render_city(login, days):
    if not days or (days[-1][0] - days[0][0]).days + 1 != len(days):
        raise ValueError("Missing days in the contribution calendar")

    total = sum(count for _, count in days)
    active = sum(count > 0 for _, count in days)
    peak = max(count for _, count in days)
    first, last = days[0][0], days[-1][0]
    label = f"{total / 1000:.1f}K" if total >= 1000 else str(total)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
    viewBox="0 0 1200 586" width="1200" height="586" role="img" aria-labelledby="title description">
  <title id="title">Contribution city of @{login}</title>
  <desc id="description">{first} to {last}: {total:,} contributions on {active} days. Busiest day: {peak} contributions.</desc>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; font-weight: 600; fill: #65e1ce }}
    .mono {{ font-family: 'Courier New', monospace }}
    .total {{ font: 900 41px system-ui, sans-serif; fill: #d5fcf6 }}
    .date {{ font-size: 13px; font-weight: 400; fill: #57bbad }}
    @keyframes grow {{ from {{ transform: translateY(0) }} }}
    @media (prefers-reduced-motion: no-preference) {{
      .rise {{ animation: grow 3.35s cubic-bezier(.33,.4,.66,1) }}
    }}
  </style>
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="#052f2e"/>
      <stop offset=".5" stop-color="#124d4a"/>
      <stop offset="1" stop-color="#042f2e"/>
    </linearGradient>
    <path id="roof" d="M-13.1 0 0-7.5 13.1 0 0 7.5Z"/>
    <g id="tile">
      <path fill="#074541" d="M-13.1 0 0 7.5 13.1 0v5L0 12.5-13.1 5Z"/>
      <use xlink:href="#roof" fill="#126660"/>
    </g>
    <clipPath id="lot">
      <path d="M-14-230H14V0L0 8-14 0Z"/>
    </clipPath>
    <g id="tower">
      <path d="M-13.1 0 0-7.5 13.1 0V230h-26.2Z"/>
      <path fill="#002725" opacity=".16" d="M-13.1 0 0 7.5V230h-13.1Z"/>
      <path fill="#002725" opacity=".34" d="M13.1 0 0 7.5V230h13.1Z"/>
    </g>
  </defs>
  <rect x=".75" y=".75" width="1198.5" height="584.5" rx="26"
      fill="url(#sky)" stroke="#158b7e" stroke-width="1.5"/>
  <g transform="translate(47 0)" font-size="16.5">
    <text y="72" class="mono" font-size="15.5" letter-spacing="2">CONTRIBUTION CITY</text>
    <text y="121" class="total">{label}</text>
    <text y="151">contributions in the last year</text>
    <text y="196">{active} active days</text>
    <text y="223">Busiest day: {peak:,}</text>
    <text y="531" class="mono" font-weight="400">@{login}</text>
    <text y="556" class="date">{first:%b %d, %Y} – {last:%b %d, %Y}</text>
  </g>
{draw_calendar(days, peak)}
</svg>
"""


if __name__ == "__main__":
    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    svg = render_city(owner, fetch_days(owner))
    Path("contribution-city.svg").write_text(svg, encoding="utf-8", newline="\n")
