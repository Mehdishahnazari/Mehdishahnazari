#!/usr/bin/env python3
"""Generate animated Blue GitHub Contribution-Grid SVG cards for a GitHub Profile README."""

from __future__ import annotations

import base64
import html
import os
import textwrap
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import requests

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
AVATAR_PATH = ROOT_DIR / "avatar.jpg"

FONT_FAMILY = (
    "'JetBrains Mono', 'Fira Code', 'SFMono-Regular', "
    "Consolas, 'Liberation Mono', Menlo, monospace"
)
SVG_WIDTH = 840

# ==============================================================================
# Profile Configuration (Customize here or override via environment variables)
# ==============================================================================
PROFILE_CONFIG: dict[str, Any] = {
    "username": os.getenv("GITHUB_USERNAME", "Mehdishahnazari"),
    "name": "Mohammd Mehdi Shahnazari",
    "role": "DevOps Engineer · Automation · Infrastructure · Cloud · Reliability",
    "tagline": "Automate it. Version it. Monitor it. Make it reproducible.",
    "timeline": [
        {
            "year": "2026",
            "hash": "a9f4c2e",
            "ref": "HEAD -> main, tag: v4.0",
            "branch": 0,
            "summary": "DevOps & Cloud Infrastructure — Kubernetes, Terraform, GitOps & Reliability",
        },
        {
            "year": "2025",
            "hash": "7d1b80a",
            "ref": "tag: v3.0",
            "branch": 1,
            "summary": "CI/CD & Observability — GitLab CI, GitHub Actions, Prometheus & Grafana",
        },
        {
            "year": "2024",
            "hash": "3e8a19d",
            "ref": "tag: v2.0",
            "branch": 0,
            "summary": "Containers & Automation — Docker, Helm, Ansible, Traefik & Python",
        },
        {
            "year": "2023",
            "hash": "1c0f52b",
            "ref": "tag: v1.0",
            "branch": 0,
            "summary": "Linux Systems & Foundations — Nginx, PostgreSQL, Bash & Networking",
        },
    ],
    "stack": [
        {
            "category": "CLOUD & INFRA",
            "items": [
                ("Linux", 5),
                ("AWS", 4),
                ("Azure", 4),
                ("Terraform", 4),
                ("Ansible", 5),
            ],
        },
        {
            "category": "CONTAINERS & PROXY",
            "items": [
                ("Docker", 5),
                ("Kubernetes", 4),
                ("Helm", 4),
                ("Nginx", 5),
                ("Traefik", 4),
            ],
        },
        {
            "category": "CI/CD & AUTOMATION",
            "items": [
                ("GitHub Actions", 5),
                ("GitLab CI", 5),
                ("Jenkins", 4),
                ("Python", 5),
                ("Bash", 5),
            ],
        },
        {
            "category": "DATA & OBSERVABILITY",
            "items": [
                ("Prometheus", 4),
                ("Grafana", 5),
                ("Elasticsearch", 4),
                ("PostgreSQL", 4),
                ("Git", 5),
            ],
        },
    ],
    "featured_projects": [
        {
            "name": "container-infrastructure",
            "description": "Reproducible Docker & Traefik container stacks with TLS and registry automation.",
            "language": "Shell",
            "stars": 18,
            "forks": 4,
            "url": "https://github.com/Mehdishahnazari",
        },
        {
            "name": "cicd-pipeline-templates",
            "description": "Reusable GitLab CI and GitHub Actions workflows for build, scan, and deploy.",
            "language": "YAML",
            "stars": 24,
            "forks": 6,
            "url": "https://github.com/Mehdishahnazari",
        },
        {
            "name": "observability-stack",
            "description": "Prometheus, Grafana, and alerting rules for Linux nodes and Kubernetes workloads.",
            "language": "Python",
            "stars": 15,
            "forks": 3,
            "url": "https://github.com/Mehdishahnazari",
        },
        {
            "name": "iac-automation-modules",
            "description": "Modular Terraform and Ansible playbooks for repeatable cloud provisioning.",
            "language": "HCL",
            "stars": 21,
            "forks": 5,
            "url": "https://github.com/Mehdishahnazari",
        },
    ],
}


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    card: str
    border: str
    text: str
    muted: str
    scale: tuple[str, str, str, str, str]


THEMES: dict[str, Theme] = {
    "dark": Theme(
        name="dark",
        bg="#0d1117",
        card="#161b22",
        border="#30363d",
        text="#e6edf3",
        muted="#8b949e",
        scale=("#0a3069", "#0969da", "#2f81f7", "#58a6ff", "#79c0ff"),
    ),
    "light": Theme(
        name="light",
        bg="#ffffff",
        card="#f6f8fa",
        border="#d0d7de",
        text="#1f2328",
        muted="#656d76",
        scale=("#ddf4ff", "#80ccff", "#218bff", "#0969da", "#0550ae"),
    ),
}


@dataclass
class ProfileStats:
    total_commits: int
    total_prs: int
    total_issues: int
    total_stars: int
    total_contributions: int
    current_streak: int
    longest_streak: int
    repo_count: int
    languages: list[dict[str, Any]]
    projects: list[dict[str, Any]]
    recent_weeks: list[list[int]]
    updated_at: str


def esc(value: Any) -> str:
    """Escape text for safe XML/SVG embedding."""
    return html.escape(str(value), quote=True)


def wrap_lines(text: str, max_chars: int, max_lines: int = 2) -> list[str]:
    """Wrap text to a fixed number of lines with an ellipsis when truncated."""
    words = text.strip()
    if not words:
        return [""]
    lines = textwrap.wrap(words, width=max_chars, break_long_words=True)
    if len(lines) <= max_lines:
        return lines
    clipped = lines[:max_lines]
    tail = clipped[-1]
    if len(tail) > max_chars - 3:
        tail = tail[: max_chars - 3].rstrip()
    clipped[-1] = f"{tail}..."
    return clipped


def format_number(value: int) -> str:
    """Format integers compactly for dashboard counters."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 10_000:
        return f"{value / 1_000:.1f}k"
    return f"{value:,}"


# ==============================================================================
# Avatar Base64 Data-URI Embedding (Preserves pre-styled ./avatar.jpg)
# ==============================================================================
def _detect_mime_type(raw: bytes, path: Path) -> str:
    """Detect image MIME type from magic bytes or filename suffix."""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if path.suffix.lower() == ".png":
        return "image/png"
    return "image/jpeg"


def load_avatar_data_uri(avatar_path: Path) -> str | None:
    """Read ./avatar.jpg verbatim and encode it as a base64 data URI."""
    if not avatar_path.exists():
        print(f"[warn] {avatar_path.name} not found; rendering geometric fallback badge.")
        return None
    raw = avatar_path.read_bytes()
    mime = _detect_mime_type(raw, avatar_path)
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{encoded}"


# ==============================================================================
# GitHub GraphQL Client + Sample Fallback
# ==============================================================================
GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    repositories(
      first: 100
      ownerAffiliations: OWNER
      isFork: false
      orderBy: {field: STARGAZERS, direction: DESC}
    ) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        primaryLanguage {
          name
        }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
            }
          }
        }
      }
    }
    pinnedItems(first: 4, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          stargazerCount
          forkCount
          primaryLanguage {
            name
          }
        }
      }
    }
  }
}
"""


def compute_streaks(weeks: list[dict[str, Any]]) -> tuple[int, int, list[list[int]]]:
    """Compute current streak, longest streak, and quantized recent 24-week grid."""
    days: list[tuple[str, int]] = []
    week_levels: list[list[int]] = []

    all_counts = [
        day["contributionCount"]
        for week in weeks
        for day in week.get("contributionDays", [])
    ]
    max_count = max(all_counts, default=1) or 1

    for week in weeks[-24:]:
        col_levels: list[int] = []
        for day in week.get("contributionDays", []):
            cnt = int(day.get("contributionCount", 0))
            if cnt <= 0:
                col_levels.append(0)
            else:
                ratio = cnt / max_count
                level = 1 + min(4, int(ratio * 4.99))
                col_levels.append(level)
        while len(col_levels) < 7:
            col_levels.append(0)
        week_levels.append(col_levels[:7])

    for week in weeks:
        for day in week.get("contributionDays", []):
            days.append((day["date"], int(day["contributionCount"])))

    days.sort(key=lambda item: item[0])

    longest = 0
    running = 0
    for _, cnt in days:
        if cnt > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    today_iso = datetime.now(timezone.utc).date().isoformat()
    for idx in range(len(days) - 1, -1, -1):
        day_str, cnt = days[idx]
        if cnt > 0:
            current += 1
        elif idx == len(days) - 1 and day_str == today_iso:
            # Allow today to still be 0 without breaking yesterday's active streak.
            continue
        else:
            break

    return current, longest, week_levels


def build_sample_stats(config: dict[str, Any]) -> ProfileStats:
    """Return realistic fallback stats when GITHUB_TOKEN is unavailable."""
    today = date.today()
    recent_weeks: list[list[int]] = []
    for w in range(24):
        col: list[int] = []
        for d in range(7):
            seed = (w * 7 + d * 3 + (w ^ d)) % 11
            if seed in (0, 3):
                col.append(0)
            else:
                col.append(1 + ((w + d * 2 + seed) % 5))
        recent_weeks.append(col)

    return ProfileStats(
        total_commits=642,
        total_prs=48,
        total_issues=31,
        total_stars=78,
        total_contributions=914,
        current_streak=19,
        longest_streak=46,
        repo_count=16,
        languages=[
            {"name": "Python", "percent": 34.0, "bytes": 142000},
            {"name": "Shell", "percent": 22.0, "bytes": 92000},
            {"name": "HCL", "percent": 18.0, "bytes": 75000},
            {"name": "Dockerfile", "percent": 12.0, "bytes": 50000},
            {"name": "YAML", "percent": 9.0, "bytes": 38000},
            {"name": "Go", "percent": 5.0, "bytes": 21000},
        ],
        projects=list(config["featured_projects"][:4]),
        recent_weeks=recent_weeks,
        updated_at=today.isoformat(),
    )


def fetch_github_stats(config: dict[str, Any]) -> tuple[ProfileStats, bool]:
    """Query GitHub GraphQL API for live stats, falling back cleanly on error."""
    token = os.getenv("GITHUB_TOKEN", "").strip()
    username = config["username"]
    if not token:
        print("[info] GITHUB_TOKEN not set; using sample preview data.")
        return build_sample_stats(config), False

    try:
        response = requests.post(
            "https://api.github.com/graphql",
            json={"query": GRAPHQL_QUERY, "variables": {"login": username}},
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": f"{username}-profile-generator",
            },
            timeout=15,
            allow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"[warn] GitHub API request failed ({exc}); using sample preview data.")
        return build_sample_stats(config), False

    if payload.get("errors") or not payload.get("data", {}).get("user"):
        print(f"[warn] GitHub GraphQL returned errors/empty user: {payload.get('errors')}")
        return build_sample_stats(config), False

    user = payload["data"]["user"]
    contrib = user["contributionsCollection"]
    calendar = contrib["contributionCalendar"]
    repos_data = user["repositories"]
    repo_nodes = repos_data.get("nodes") or []

    current_streak, longest_streak, recent_weeks = compute_streaks(
        calendar.get("weeks") or []
    )

    total_stars = sum(int(repo.get("stargazerCount") or 0) for repo in repo_nodes)

    lang_bytes: dict[str, int] = {}
    for repo in repo_nodes:
        for edge in (repo.get("languages") or {}).get("edges") or []:
            lang_name = (edge.get("node") or {}).get("name")
            size = int(edge.get("size") or 0)
            if lang_name and size > 0:
                lang_bytes[lang_name] = lang_bytes.get(lang_name, 0) + size

    total_bytes = sum(lang_bytes.values())
    if total_bytes > 0:
        sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
        top_six = sorted_langs[:6]
        top_sum = sum(b for _, b in top_six) or 1
        languages = [
            {
                "name": name,
                "percent": round((byte_count / top_sum) * 100, 1),
                "bytes": byte_count,
            }
            for name, byte_count in top_six
        ]
    else:
        languages = build_sample_stats(config).languages

    pinned = [n for n in (user.get("pinnedItems") or {}).get("nodes") or [] if n]
    raw_projects = pinned if len(pinned) >= 2 else repo_nodes[:4]

    projects: list[dict[str, Any]] = []
    for repo in raw_projects[:4]:
        projects.append(
            {
                "name": repo["name"],
                "description": repo.get("description") or "No description provided.",
                "language": (repo.get("primaryLanguage") or {}).get("name") or "Config",
                "stars": int(repo.get("stargazerCount") or 0),
                "forks": int(repo.get("forkCount") or 0),
                "url": repo.get("url") or f"https://github.com/{username}/{repo['name']}",
            }
        )

    if len(projects) < 2:
        existing_names = {p["name"] for p in projects}
        for fallback_proj in config["featured_projects"]:
            if fallback_proj["name"] not in existing_names and len(projects) < 4:
                projects.append(fallback_proj)

    return (
        ProfileStats(
            total_commits=(
                int(contrib.get("totalCommitContributions") or 0)
                + int(contrib.get("restrictedContributionsCount") or 0)
            ),
            total_prs=int(contrib.get("totalPullRequestContributions") or 0),
            total_issues=int(contrib.get("totalIssueContributions") or 0),
            total_stars=total_stars,
            total_contributions=int(calendar.get("totalContributions") or 0),
            current_streak=current_streak,
            longest_streak=longest_streak,
            repo_count=int(repos_data.get("totalCount") or len(repo_nodes)),
            languages=languages,
            projects=projects,
            recent_weeks=recent_weeks,
            updated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        ),
        True,
    )


# ==============================================================================
# Shared SVG Building Helpers
# ==============================================================================
def svg_shell(
    theme: Theme,
    width: int,
    height: int,
    title: str,
    styles: str,
    body: str,
) -> str:
    """Wrap card contents in a valid standalone animated SVG document."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <style>\n"
        f"    text {{ font-family: {FONT_FAMILY}; }}\n"
        f"    @keyframes fadeSlide {{\n"
        f"      from {{ opacity: 0; }}\n"
        f"      to {{ opacity: 1; }}\n"
        f"    }}\n"
        f"    @keyframes cellShimmer {{\n"
        f"      0%, 100% {{ opacity: 0.88; }}\n"
        f"      50% {{ opacity: 1; }}\n"
        f"    }}\n"
        f"    @keyframes cursorBlink {{\n"
        f"      0%, 49% {{ opacity: 1; }}\n"
        f"      50%, 100% {{ opacity: 0; }}\n"
        f"    }}\n"
        f"    .blink {{ animation: cursorBlink 1.15s steps(1, end) infinite; }}\n"
        f"    .fade-in {{ opacity: 0; animation: fadeSlide 0.55s ease forwards; }}\n"
        f"{styles}\n"
        f"  </style>\n"
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" '
        f'rx="10" fill="{theme.card}" stroke="{theme.border}" />\n'
        f"{body}\n"
        f"</svg>\n"
    )


def render_terminal_header(
    theme: Theme,
    prompt_cmd: str,
    right_badge: str = "",
    y: int = 28,
) -> str:
    """Render a consistent terminal title bar with blue contribution-square pips."""
    pips = [
        f'<rect x="{24 + i * 14}" y="{y - 10}" width="9" height="9" rx="2" fill="{theme.scale[i + 1]}" />'
        for i in range(3)
    ]
    badge_svg = ""
    if right_badge:
        badge_w = max(72, len(right_badge) * 7 + 20)
        badge_x = SVG_WIDTH - 24 - badge_w
        badge_svg = (
            f'<rect x="{badge_x}" y="{y - 14}" width="{badge_w}" height="20" rx="4" '
            f'fill="{theme.bg}" stroke="{theme.border}" />'
            f'<text x="{badge_x + badge_w / 2}" y="{y - 0.5}" text-anchor="middle" '
            f'font-size="11" font-weight="600" fill="{theme.scale[3]}">{esc(right_badge)}</text>'
        )

    return "\n".join(
        [
            *pips,
            f'<text x="76" y="{y - 1}" font-size="12" fill="{theme.muted}">'
            f'<tspan fill="{theme.scale[3]}" font-weight="700">$</tspan> {esc(prompt_cmd)}'
            f'<tspan class="blink" fill="{theme.scale[4]}"> ▋</tspan></text>',
            badge_svg,
            f'<line x1="20" y1="{y + 14}" x2="{SVG_WIDTH - 20}" y2="{y + 14}" '
            f'stroke="{theme.border}" stroke-width="1" />',
        ]
    )


# ==============================================================================
# Individual Card Renderers
# ==============================================================================
def render_header_svg(
    theme: Theme,
    avatar_data_uri: str | None,
    config: dict[str, Any],
    stats: ProfileStats,
) -> str:
    """Render header-{dark|light}.svg with embedded ./avatar.jpg and terminal bio."""
    height = 248
    avatar_size = 196
    avatar_x = 26
    avatar_y = (height - avatar_size) // 2

    if avatar_data_uri:
        avatar_block = [
            "<defs>",
            '  <clipPath id="avatar-clip">',
            f'    <rect x="{avatar_x}" y="{avatar_y}" width="{avatar_size}" height="{avatar_size}" rx="10" ry="10" />',
            "  </clipPath>",
            "</defs>",
            f'<rect x="{avatar_x - 3}" y="{avatar_y - 3}" width="{avatar_size + 6}" '
            f'height="{avatar_size + 6}" rx="12" fill="{theme.bg}" '
            f'stroke="{theme.scale[2]}" stroke-width="1.5" stroke-opacity="0.45" />',
            f'<image href="{avatar_data_uri}" x="{avatar_x}" y="{avatar_y}" '
            f'width="{avatar_size}" height="{avatar_size}" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#avatar-clip)" />',
            f'<rect x="{avatar_x}" y="{avatar_y}" width="{avatar_size}" height="{avatar_size}" '
            f'rx="10" ry="10" fill="none" stroke="{theme.scale[3]}" stroke-width="1.5" />',
        ]
    else:
        # Clean blue contribution-grid fallback if ./avatar.jpg is absent
        avatar_block = [
            f'<rect x="{avatar_x}" y="{avatar_y}" width="{avatar_size}" height="{avatar_size}" '
            f'rx="10" ry="10" fill="{theme.bg}" stroke="{theme.scale[3]}" stroke-width="1.5" />'
        ]
        for r in range(8):
            for c in range(8):
                lvl = (r * 3 + c * 5) % 5
                sx = avatar_x + 22 + c * 20
                sy = avatar_y + 22 + r * 20
                avatar_block.append(
                    f'<rect x="{sx}" y="{sy}" width="16" height="16" rx="2" fill="{theme.scale[lvl]}" />'
                )

    info_x = avatar_x + avatar_size + 30
    info_w = SVG_WIDTH - info_x - 24

    # Mini 24-week contribution sparkline strip along bottom-right.
    mini_cell = 8
    mini_gap = 3
    mini_pitch = mini_cell + mini_gap
    strip_y = 144
    strip_rects: list[str] = []
    for w_idx, week in enumerate(stats.recent_weeks[-24:]):
        for d_idx, lvl in enumerate(week[:5]):
            sx = info_x + 12 + w_idx * mini_pitch
            sy = strip_y + 10 + d_idx * mini_pitch
            if lvl == 0:
                fill = theme.card
                extra = f'stroke="{theme.border}" stroke-opacity="0.4"'
            else:
                fill = theme.scale[lvl - 1]
                dly = round(0.15 + w_idx * 0.03 + d_idx * 0.02, 3)
                extra = (
                    f'style="opacity:0; animation: fadeSlide 0.35s ease {dly}s forwards, '
                    f'cellShimmer 4s ease-in-out {dly + 0.6}s infinite;"'
                )
            strip_rects.append(
                f'<rect x="{sx}" y="{sy}" width="{mini_cell}" height="{mini_cell}" rx="2" '
                f'fill="{fill}" {extra} />'
            )

    legend_x = info_x + info_w - 134
    legend_y = strip_y + 28
    legend_items = [
        f'<text x="{legend_x}" y="{legend_y + 8}" font-size="10" fill="{theme.muted}">Less</text>'
    ]
    for i, col_hex in enumerate(theme.scale):
        lx = legend_x + 30 + i * 13
        legend_items.append(
            f'<rect x="{lx}" y="{legend_y}" width="9" height="9" rx="2" fill="{col_hex}" />'
        )
    legend_items.append(
        f'<text x="{legend_x + 98}" y="{legend_y + 8}" font-size="10" fill="{theme.muted}">More</text>'
    )

    body = "\n  ".join(
        [
            *avatar_block,
            f'<text x="{info_x}" y="42" font-size="12" fill="{theme.muted}">'
            f'<tspan fill="{theme.scale[3]}" font-weight="700">$</tspan> whoami --profile '
            f'<tspan fill="{theme.scale[4]}">@{esc(config["username"])}</tspan>'
            f'<tspan class="blink" fill="{theme.scale[3]}"> ▋</tspan></text>',
            f'<text x="{info_x}" y="78" font-size="24" font-weight="700" fill="{theme.text}" '
            f'class="fade-in">{esc(config["name"])}</text>',
            f'<text x="{info_x}" y="104" font-size="12.5" font-weight="600" fill="{theme.scale[3]}" '
            f'class="fade-in" style="animation-delay:0.1s">{esc(config["role"])}</text>',
            f'<text x="{info_x}" y="126" font-size="11.5" fill="{theme.muted}" '
            f'class="fade-in" style="animation-delay:0.2s">&gt; {esc(config["tagline"])}</text>',
            f'<rect x="{info_x}" y="{strip_y}" width="{info_w}" height="74" rx="6" '
            f'fill="{theme.bg}" stroke="{theme.border}" />',
            *strip_rects,
            *legend_items,
            f'<text x="{legend_x}" y="{strip_y + 62}" font-size="10.5" fill="{theme.muted}">'
            f'{esc(format_number(stats.total_contributions))} contributions / yr</text>',
        ]
    )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - Profile Header",
        styles="",
        body=body,
    )


def render_about_svg(theme: Theme, config: dict[str, Any]) -> str:
    """Render about-{dark|light}.svg styled as `git log --graph --oneline`."""
    entries = config["timeline"]
    row_h = 44
    start_y = 68
    height = start_y + len(entries) * row_h + 18

    rail_x_main = 42
    rail_x_branch = 62

    elements: list[str] = [
        render_terminal_header(theme, "git log --graph --oneline --decorate ~/timeline", "TIMELINE")
    ]

    # Vertical main branch line
    last_y = start_y + (len(entries) - 1) * row_h + 12
    elements.append(
        f'<line x1="{rail_x_main}" y1="{start_y + 6}" x2="{rail_x_main}" y2="{last_y}" '
        f'stroke="{theme.scale[2]}" stroke-width="2" />'
    )

    for idx, item in enumerate(entries):
        cy = start_y + idx * row_h + 12
        is_branch = item.get("branch", 0) == 1
        node_x = rail_x_branch if is_branch else rail_x_main

        if is_branch:
            # Draw branch-out and merge-back curves around the side branch commit
            elements.append(
                f'<path d="M {rail_x_main} {cy - 20} C {rail_x_main} {cy - 8}, '
                f'{rail_x_branch} {cy - 10}, {rail_x_branch} {cy} '
                f'C {rail_x_branch} {cy + 12}, {rail_x_main} {cy + 10}, '
                f'{rail_x_main} {cy + 22}" fill="none" stroke="{theme.scale[3]}" stroke-width="2" />'
            )

        node_color = theme.scale[4 if idx == 0 else (3 if is_branch else 2)]
        delay = round(idx * 0.12, 2)

        if idx == 0:
            elements.append(
                f'<rect x="{node_x - 8}" y="{cy - 8}" width="16" height="16" rx="3" '
                f'fill="{node_color}" fill-opacity="0.22" '
                f'style="animation: cellShimmer 2.2s ease-in-out infinite;" />'
            )
        elements.append(
            f'<rect x="{node_x - 5}" y="{cy - 5}" width="10" height="10" rx="2" '
            f'fill="{node_color}" stroke="{theme.bg}" stroke-width="1.5" />'
        )

        # Row background highlight on alternating lines
        row_x = 84
        row_w = SVG_WIDTH - row_x - 24
        ref_text = f"({item['ref']})"
        ref_w = len(ref_text) * 6.8 + 14
        summary_x = row_x + 126 + ref_w
        avail_px = (row_x + row_w - 14) - summary_x
        max_summary_chars = max(24, int(avail_px / 6.9))
        summary_lines = wrap_lines(item["summary"], max_chars=max_summary_chars, max_lines=1)

        elements.append(
            f'<g class="fade-in" style="animation-delay:{delay}s">'
            f'<rect x="{row_x}" y="{cy - 15}" width="{row_w}" height="32" rx="6" '
            f'fill="{theme.bg}" stroke="{theme.border}" />'
            f'<text x="{row_x + 12}" y="{cy + 5}" font-size="12" font-weight="700" '
            f'fill="{theme.scale[4]}">{esc(item["hash"])}</text>'
            f'<text x="{row_x + 76}" y="{cy + 5}" font-size="12" font-weight="700" '
            f'fill="{theme.text}">{esc(item["year"])}</text>'
            f'<rect x="{row_x + 116}" y="{cy - 8}" width="{ref_w:.1f}" height="18" rx="4" '
            f'fill="{theme.scale[0]}" stroke="{theme.scale[2]}" stroke-opacity="0.6" />'
            f'<text x="{row_x + 116 + ref_w / 2:.1f}" y="{cy + 4}" text-anchor="middle" '
            f'font-size="10.5" font-weight="600" fill="{theme.scale[4]}">{esc(ref_text)}</text>'
            f'<text x="{summary_x:.1f}" y="{cy + 5}" font-size="11.5" '
            f'fill="{theme.muted}">{esc(summary_lines[0])}</text>'
            f"</g>"
        )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - Git Log Timeline",
        styles="",
        body="\n  ".join(elements),
    )


def render_stack_svg(theme: Theme, config: dict[str, Any]) -> str:
    """Render stack-{dark|light}.svg styled as `$ ls ~/stack` terminal badge grid."""
    groups = config["stack"]
    row_h = 58
    start_y = 64
    height = start_y + len(groups) * row_h + 16

    elements: list[str] = [
        render_terminal_header(theme, "ls -la ~/stack", "TECH STACK")
    ]

    for g_idx, group in enumerate(groups):
        gy = start_y + g_idx * row_h
        cat_label = group["category"]
        items: list[tuple[str, int]] = group["items"]

        elements.append(
            f'<text x="24" y="{gy + 26}" font-size="11" font-weight="700" '
            f'fill="{theme.scale[3]}">{esc(cat_label)}</text>'
        )

        # Render up to 5 evenly distributed chips across x=188..816
        area_x = 188
        area_w = SVG_WIDTH - area_x - 24
        cols = max(5, len(items))
        chip_gap = 10
        chip_w = (area_w - chip_gap * (cols - 1)) / cols

        for i_idx, (tool_name, level) in enumerate(items):
            cx = area_x + i_idx * (chip_w + chip_gap)
            cy = gy + 2
            delay = round(g_idx * 0.08 + i_idx * 0.05, 2)

            pips = []
            for p in range(5):
                px = cx + 10 + p * 18
                py = cy + 29
                fill = theme.scale[min(4, p)] if p < level else theme.card
                stroke_attr = "" if p < level else f'stroke="{theme.border}" stroke-opacity="0.5"'
                pips.append(
                    f'<rect x="{px:.1f}" y="{py}" width="14" height="6" rx="2" '
                    f'fill="{fill}" {stroke_attr} />'
                )

            label = tool_name if len(tool_name) <= 15 else f"{tool_name[:13]}.."
            elements.append(
                f'<g class="fade-in" style="animation-delay:{delay}s">'
                f'<rect x="{cx:.1f}" y="{cy}" width="{chip_w:.1f}" height="44" rx="6" '
                f'fill="{theme.bg}" stroke="{theme.border}" />'
                f'<text x="{cx + 10:.1f}" y="{cy + 19}" font-size="11" font-weight="600" '
                f'fill="{theme.text}">{esc(label)}</text>'
                + "".join(pips)
                + "</g>"
            )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - Tech Stack",
        styles="",
        body="\n  ".join(elements),
    )


def render_stats_svg(
    theme: Theme,
    stats: ProfileStats,
    is_live: bool,
    config: dict[str, Any],
) -> str:
    """Render stats-{dark|light}.svg with blue waffle/block progress bars & streak."""
    height = 250
    mode_badge = f"LIVE · {stats.updated_at}" if is_live else "PREVIEW · SAMPLE"
    elements: list[str] = [
        render_terminal_header(
            theme,
            f"gh api graphql --stats @{config['username']}",
            mode_badge,
        )
    ]

    metrics = [
        ("Commits (Year)", stats.total_commits, max(stats.total_commits, 800)),
        ("Pull Requests", stats.total_prs, max(stats.total_prs, 60)),
        ("Issues Opened", stats.total_issues, max(stats.total_issues, 50)),
        ("Total Stars", stats.total_stars, max(stats.total_stars, 100)),
        ("Current Streak", stats.current_streak, max(stats.longest_streak, 30), "d"),
        ("Longest Streak", stats.longest_streak, max(stats.longest_streak, 60), "d"),
    ]

    # Left panel: 6 waffle-bar rows
    left_x = 24
    left_w = 500
    well_y = 58
    well_h = 172
    elements.append(
        f'<rect x="{left_x}" y="{well_y}" width="{left_w}" height="{well_h}" rx="8" '
        f'fill="{theme.bg}" stroke="{theme.border}" />'
    )

    blocks_count = 20
    block_size = 10
    block_gap = 3
    bar_x = left_x + 148

    for r_idx, metric in enumerate(metrics):
        label, value, cap = metric[0], metric[1], metric[2]
        suffix = metric[3] if len(metric) > 3 else ""
        ry = well_y + 22 + r_idx * 25
        filled = max(1 if value > 0 else 0, min(blocks_count, round((value / cap) * blocks_count)))

        elements.append(
            f'<text x="{left_x + 16}" y="{ry + 9}" font-size="11.5" font-weight="600" '
            f'fill="{theme.muted}">{esc(label)}</text>'
        )

        for b in range(blocks_count):
            bx = bar_x + b * (block_size + block_gap)
            if b < filled:
                scale_idx = min(4, (b * 5) // blocks_count)
                dly = round(r_idx * 0.06 + b * 0.02, 2)
                elements.append(
                    f'<rect x="{bx}" y="{ry}" width="{block_size}" height="{block_size}" rx="2" '
                    f'fill="{theme.scale[scale_idx]}" '
                    f'style="opacity:0; animation: fadeSlide 0.3s ease {dly}s forwards;" />'
                )
            else:
                elements.append(
                    f'<rect x="{bx}" y="{ry}" width="{block_size}" height="{block_size}" rx="2" '
                    f'fill="{theme.card}" stroke="{theme.border}" stroke-opacity="0.4" />'
                )

        val_str = f"{format_number(value)}{suffix}"
        elements.append(
            f'<text x="{left_x + left_w - 16}" y="{ry + 9}" text-anchor="end" '
            f'font-size="12" font-weight="700" fill="{theme.text}">{esc(val_str)}</text>'
        )

    # Right panel: Streak & Activity Matrix card
    right_x = left_x + left_w + 18
    right_w = SVG_WIDTH - right_x - 24
    elements.append(
        f'<rect x="{right_x}" y="{well_y}" width="{right_w}" height="{well_h}" rx="8" '
        f'fill="{theme.bg}" stroke="{theme.border}" />'
    )
    elements.append(
        f'<text x="{right_x + 18}" y="{well_y + 26}" font-size="11" font-weight="700" '
        f'fill="{theme.scale[3]}">CONTRIBUTION PULSE</text>'
    )
    elements.append(
        f'<text x="{right_x + 18}" y="{well_y + 56}" font-size="26" font-weight="700" '
        f'fill="{theme.text}">{esc(format_number(stats.total_contributions))}</text>'
    )
    elements.append(
        f'<text x="{right_x + 18}" y="{well_y + 74}" font-size="11" fill="{theme.muted}">'
        f'contributions across {esc(stats.repo_count)} public repos</text>'
    )

    # 16x5 contribution block grid inside right card
    grid_x = right_x + 18
    grid_y = well_y + 90
    g_cell = 11
    g_gap = 4
    for w_idx, week in enumerate(stats.recent_weeks[-16:]):
        for d_idx, lvl in enumerate(week[:5]):
            cx = grid_x + w_idx * (g_cell + g_gap)
            cy = grid_y + d_idx * (g_cell + g_gap)
            if lvl == 0:
                elements.append(
                    f'<rect x="{cx}" y="{cy}" width="{g_cell}" height="{g_cell}" rx="2" '
                    f'fill="{theme.card}" stroke="{theme.border}" stroke-opacity="0.4" />'
                )
            else:
                dly = round(0.1 + (w_idx + d_idx) * 0.025, 3)
                elements.append(
                    f'<rect x="{cx}" y="{cy}" width="{g_cell}" height="{g_cell}" rx="2" '
                    f'fill="{theme.scale[lvl - 1]}" '
                    f'style="opacity:0; animation: fadeSlide 0.35s ease {dly}s forwards, '
                    f'cellShimmer 3.8s ease-in-out {dly + 0.5}s infinite;" />'
                )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - GitHub Stats",
        styles="",
        body="\n  ".join(elements),
    )


def render_languages_svg(
    theme: Theme,
    stats: ProfileStats,
    is_live: bool,
    config: dict[str, Any],
) -> str:
    """Render languages-{dark|light}.svg as a blue contribution-square grid chart."""
    height = 240
    langs = stats.languages[:6]
    # Assign each language a distinct step in the blue scale (wrapping gracefully)
    lang_colors = [
        theme.scale[4],
        theme.scale[3],
        theme.scale[2],
        theme.scale[1],
        theme.scale[0],
        theme.scale[3],
    ]

    elements: list[str] = [
        render_terminal_header(
            theme,
            "gh repo list --languages --waffle",
            "LIVE" if is_live else "SAMPLE",
        )
    ]

    # Left: 100-square (20 x 5) Contribution Waffle Mosaic
    mosaic_x = 24
    mosaic_y = 58
    mosaic_w = 342
    mosaic_h = 160
    elements.append(
        f'<rect x="{mosaic_x}" y="{mosaic_y}" width="{mosaic_w}" height="{mosaic_h}" rx="8" '
        f'fill="{theme.bg}" stroke="{theme.border}" />'
    )
    elements.append(
        f'<text x="{mosaic_x + 16}" y="{mosaic_y + 24}" font-size="11" font-weight="700" '
        f'fill="{theme.muted}">100-CELL BYTE DISTRIBUTION (1 CELL = 1%)</text>'
    )

    # Allocate exactly 100 cells proportionally
    counts = [max(1, round(lang["percent"])) for lang in langs]
    diff = 100 - sum(counts)
    if counts:
        counts[0] = max(1, counts[0] + diff)

    cell_colors: list[str] = []
    for idx, cnt in enumerate(counts):
        cell_colors.extend([lang_colors[idx]] * cnt)
    cell_colors = cell_colors[:100]
    while len(cell_colors) < 100:
        cell_colors.append(theme.scale[0])

    cols, rows = 20, 5
    sq = 12
    gap = 4
    grid_ox = mosaic_x + 13
    grid_oy = mosaic_y + 42

    for i, fill_hex in enumerate(cell_colors):
        r = i // cols
        c = i % cols
        cx = grid_ox + c * (sq + gap)
        cy = grid_oy + r * (sq + gap)
        dly = round((c + r) * 0.025, 3)
        elements.append(
            f'<rect x="{cx}" y="{cy}" width="{sq}" height="{sq}" rx="2" fill="{fill_hex}" '
            f'style="opacity:0; animation: fadeSlide 0.35s ease {dly}s forwards, '
            f'cellShimmer 4.2s ease-in-out {dly + 0.5}s infinite;" />'
        )

    elements.append(
        f'<text x="{mosaic_x + 16}" y="{mosaic_y + 144}" font-size="10.5" fill="{theme.muted}">'
        f'Top {len(langs)} languages across non-fork repositories</text>'
    )

    # Right: Per-language horizontal contribution-grid bars
    right_x = mosaic_x + mosaic_w + 18
    right_w = SVG_WIDTH - right_x - 24
    elements.append(
        f'<rect x="{right_x}" y="{mosaic_y}" width="{right_w}" height="{mosaic_h}" rx="8" '
        f'fill="{theme.bg}" stroke="{theme.border}" />'
    )

    bar_blocks = 16
    b_size = 9
    b_gap = 3
    for idx, lang in enumerate(langs):
        ly = mosaic_y + 20 + idx * 23
        pct = float(lang["percent"])
        filled = max(1, min(bar_blocks, round((pct / 100.0) * bar_blocks * 1.8)))
        color = lang_colors[idx]

        elements.append(
            f'<rect x="{right_x + 16}" y="{ly}" width="10" height="10" rx="2" fill="{color}" />'
        )
        elements.append(
            f'<text x="{right_x + 34}" y="{ly + 9}" font-size="11.5" font-weight="600" '
            f'fill="{theme.text}">{esc(lang["name"])}</text>'
        )

        bx0 = right_x + 148
        for b in range(bar_blocks):
            bx = bx0 + b * (b_size + b_gap)
            if b < filled:
                dly = round(idx * 0.06 + b * 0.02, 2)
                elements.append(
                    f'<rect x="{bx}" y="{ly + 0.5}" width="{b_size}" height="{b_size}" rx="2" '
                    f'fill="{color}" style="opacity:0; animation: fadeSlide 0.3s ease {dly}s forwards;" />'
                )
            else:
                elements.append(
                    f'<rect x="{bx}" y="{ly + 0.5}" width="{b_size}" height="{b_size}" rx="2" '
                    f'fill="{theme.card}" stroke="{theme.border}" stroke-opacity="0.4" />'
                )

        elements.append(
            f'<text x="{right_x + right_w - 16}" y="{ly + 9}" text-anchor="end" '
            f'font-size="11.5" font-weight="700" fill="{theme.muted}">{pct:.1f}%</text>'
        )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - Top Languages",
        styles="",
        body="\n  ".join(elements),
    )


def render_projects_svg(
    theme: Theme,
    stats: ProfileStats,
    is_live: bool,
    config: dict[str, Any],
) -> str:
    """Render projects-{dark|light}.svg with 2-column featured repository cards."""
    projects = stats.projects[:4]
    rows = (len(projects) + 1) // 2
    card_h = 104
    row_gap = 14
    col_gap = 16
    start_y = 60
    height = start_y + rows * card_h + max(0, rows - 1) * row_gap + 22
    card_w = (SVG_WIDTH - 48 - col_gap) // 2

    elements: list[str] = [
        render_terminal_header(
            theme,
            "gh repo list --featured --limit 4",
            "FEATURED REPOS",
        )
    ]

    for idx, proj in enumerate(projects):
        row = idx // 2
        col = idx % 2
        cx = 24 + col * (card_w + col_gap)
        cy = start_y + row * (card_h + row_gap)
        delay = round(idx * 0.08, 2)

        desc_lines = wrap_lines(proj["description"], max_chars=46, max_lines=2)
        desc_svg = "".join(
            f'<text x="{cx + 16}" y="{cy + 48 + l_idx * 16}" font-size="11" '
            f'fill="{theme.muted}">{esc(line)}</text>'
            for l_idx, line in enumerate(desc_lines)
        )

        # Mini 2x2 blue contribution glyph beside repo name
        glyph = (
            f'<rect x="{cx + 16}" y="{cy + 15}" width="5" height="5" rx="1.5" fill="{theme.scale[2]}" />'
            f'<rect x="{cx + 23}" y="{cy + 15}" width="5" height="5" rx="1.5" fill="{theme.scale[4]}" />'
            f'<rect x="{cx + 16}" y="{cy + 22}" width="5" height="5" rx="1.5" fill="{theme.scale[3]}" />'
            f'<rect x="{cx + 23}" y="{cy + 22}" width="5" height="5" rx="1.5" fill="{theme.scale[1]}" />'
        )

        lang_name = proj.get("language") or "Config"
        stars = format_number(int(proj.get("stars") or 0))
        forks = format_number(int(proj.get("forks") or 0))

        elements.append(
            f'<g class="fade-in" style="animation-delay:{delay}s">'
            f'<rect x="{cx}" y="{cy}" width="{card_w}" height="{card_h}" rx="8" '
            f'fill="{theme.bg}" stroke="{theme.border}" />'
            + glyph
            + f'<text x="{cx + 36}" y="{cy + 26}" font-size="13" font-weight="700" '
            f'fill="{theme.scale[3]}">{esc(proj["name"])}</text>'
            + desc_svg
            + f'<rect x="{cx + 16}" y="{cy + 80}" width="9" height="9" rx="2" fill="{theme.scale[3]}" />'
            f'<text x="{cx + 30}" y="{cy + 88}" font-size="11" fill="{theme.text}">{esc(lang_name)}</text>'
            f'<text x="{cx + card_w - 16}" y="{cy + 88}" text-anchor="end" font-size="11" '
            f'fill="{theme.muted}">★ {esc(stars)}   ⑂ {esc(forks)}</text>'
            f"</g>"
        )

    return svg_shell(
        theme=theme,
        width=SVG_WIDTH,
        height=height,
        title=f"{config['name']} - Featured Projects",
        styles="",
        body="\n  ".join(elements),
    )


# ==============================================================================
# Entrypoint
# ==============================================================================
def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    stats, is_live = fetch_github_stats(PROFILE_CONFIG)
    avatar_data_uri = load_avatar_data_uri(AVATAR_PATH)

    generated_files: list[Path] = []
    for mode, theme in THEMES.items():
        outputs = {
            f"header-{mode}.svg": render_header_svg(theme, avatar_data_uri, PROFILE_CONFIG, stats),
            f"about-{mode}.svg": render_about_svg(theme, PROFILE_CONFIG),
            f"stack-{mode}.svg": render_stack_svg(theme, PROFILE_CONFIG),
            f"stats-{mode}.svg": render_stats_svg(theme, stats, is_live, PROFILE_CONFIG),
            f"languages-{mode}.svg": render_languages_svg(theme, stats, is_live, PROFILE_CONFIG),
            f"projects-{mode}.svg": render_projects_svg(theme, stats, is_live, PROFILE_CONFIG),
        }

        for filename, content in outputs.items():
            out_path = ASSETS_DIR / filename
            out_path.write_text(content, encoding="utf-8")
            generated_files.append(out_path)

    print(f"Generated {len(generated_files)} SVG assets in {ASSETS_DIR} (live={is_live}).")


if __name__ == "__main__":
    main()
