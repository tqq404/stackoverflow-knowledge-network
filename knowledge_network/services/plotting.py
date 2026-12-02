"""Figures for the report and the presentation (matplotlib, saved as PNG).

Encodings used in every network figure:
- Node size: activity (questions asked + answers given), area grows with the square root so
  one very active user doesn't hide everyone else. The legend shows three reference sizes.
- Node colour: role in the cleaned data (answers only, asks only, or both).
- Edge: arrow from answerer to asker; width = number of questions answered.
- Bloom's figures reuse the same node positions, so a user is in the same place everywhere.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import networkx as nx  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from knowledge_network.services.bloom import LEVELS  # noqa: E402

TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
SURFACE = "#fcfcfb"
FADED = "#d9d8d4"
# Categorical palette (validated reference palette, light mode), fixed order.
ROLE_COLORS = {"answerer": "#2a78d6", "asker": "#eb6834", "answers and asks": "#1baf7a"}
LEVEL_COLORS = dict(zip(LEVELS, ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4",
                                 "#6250d6"]))


def node_role(attrs: dict) -> str:
    asked, given = attrs.get("questions_asked", 0), attrs.get("answers_given", 0)
    if asked and given:
        return "answers and asks"
    return "answerer" if given else "asker"


def node_sizes(graph: nx.Graph, max_activity: int) -> list[float]:
    return [size_for(graph.nodes[n].get("activity", 0), max_activity) for n in graph]


def size_for(activity: int, max_activity: int) -> float:
    return 140 + 1900 * math.sqrt(max(activity, 0) / max(max_activity, 1))


def layout(graph: nx.DiGraph, seed: int = 0) -> dict:
    """Fixed, readable positions for the display graph: a radial tree.

    The drawn graph is almost a set of stars (each asker is answered by one top answerer), so
    a force layout piles the askers on top of their answerer. Instead:
    - each user who answered someone in the graph gets a sector of the circle, sized by how
      many askers belong to them, and sits on an inner ring at the sector's centre;
    - every other user sits on an outer ring inside the sector of the answerer who answered
      them most (ties: the answerer with more answers overall).
    `seed` only rotates the picture, so reruns are identical.
    """
    answerers = sorted((n for n in graph if graph.out_degree(n) > 0),
                       key=lambda n: (-graph.nodes[n].get("answers_given", 0), n))
    if not answerers:
        return nx.circular_layout(graph)
    rank = {a: i for i, a in enumerate(answerers)}
    groups: dict = {a: [] for a in answerers}
    for node in graph:
        if node in rank:
            continue
        sources = [(d["weight"], -rank[u], u) for u, _, d in graph.in_edges(node, data=True)
                   if u in rank]
        owner = max(sources)[2] if sources else answerers[-1]
        groups[owner].append(node)
    shares = {a: len(groups[a]) + 0.6 for a in answerers}
    total = sum(shares.values())
    angle = (seed % 360) * math.pi / 180 + math.pi / 2
    pos: dict = {}
    for owner in answerers:
        width = 2 * math.pi * shares[owner] / total
        centre = angle - width / 2
        pos[owner] = (1.0 * math.cos(centre), 1.0 * math.sin(centre))
        members = sorted(groups[owner], key=lambda n: (-graph.nodes[n].get("activity", 0), n))
        for j, node in enumerate(members):
            frac = (j + 0.5) / len(members)
            a = angle - width * (0.3 / shares[owner] + frac * (1 - 0.6 / shares[owner]))
            radius = 2.2 + (0.3 if (j % 2 and len(members) > 4) else 0.0)
            pos[node] = (radius * math.cos(a), radius * math.sin(a))
        angle -= width
    return pos


def short(name: str, limit: int = 16) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def _style(ax, title: str, subtitle: str | None = None) -> None:
    ax.set_facecolor(SURFACE)
    ax.set_axis_off()
    ax.set_title(title, loc="left", fontsize=13, color=TEXT, fontweight="bold", pad=18)
    if subtitle:
        ax.text(0, 1.0, subtitle, transform=ax.transAxes, fontsize=9, color=TEXT_SECONDARY,
                va="bottom")


def _labels(ax, graph, pos, sizes) -> None:
    for node, size in zip(graph, sizes):
        x, y = pos[node]
        offset = math.sqrt(size) / 2 + 3
        ax.annotate(short(graph.nodes[node].get("name", str(node))), (x, y),
                    xytext=(0, -offset), textcoords="offset points", ha="center", va="top",
                    fontsize=8, color=TEXT)


def _size_legend(ax, max_activity: int, values: list[int]):
    handles = [Line2D([], [], marker="o", linestyle="", markersize=math.sqrt(size_for(v, max_activity)),
                      markerfacecolor="none", markeredgecolor=TEXT_SECONDARY, label=f"{v}")
               for v in values]
    # Row spacing is in font-size units; it must exceed the largest circle's diameter
    # (in points) divided by the font size, or the circles overlap.
    biggest = max((math.sqrt(size_for(v, max_activity)) for v in values), default=10)
    return ax.legend(handles=handles, title="Activity (asked + answered)", loc="lower left",
                     bbox_to_anchor=(1.0, 0.0), frameon=False,
                     labelspacing=biggest / 8 * 0.9, handletextpad=biggest / 12,
                     borderpad=biggest / 16, fontsize=8, title_fontsize=9)


def _role_legend(ax):
    handles = [Line2D([], [], marker="o", linestyle="", markersize=9, markerfacecolor=c,
                      markeredgecolor=SURFACE, label=r) for r, c in ROLE_COLORS.items()]
    return ax.legend(handles=handles, title="Role", loc="upper left", bbox_to_anchor=(1.0, 1.0),
                     frameon=False, fontsize=8, title_fontsize=9)


def edge_width(weight: float) -> float:
    return 1.2 + 0.9 * (weight - 1)


def draw_network(graph: nx.DiGraph, pos: dict, path: Path, title: str, subtitle: str) -> None:
    max_activity = max((graph.nodes[n].get("activity", 0) for n in graph), default=1)
    sizes = node_sizes(graph, max_activity)
    colors = [ROLE_COLORS[node_role(graph.nodes[n])] for n in graph]
    fig, ax = plt.subplots(figsize=(13, 9), facecolor=SURFACE)
    _style(ax, title, subtitle)
    weights = [d["weight"] for _, _, d in graph.edges(data=True)]
    nx.draw_networkx_edges(graph, pos, ax=ax, width=[edge_width(w) for w in weights],
                           edge_color=TEXT_SECONDARY, alpha=0.75, arrows=True,
                           arrowstyle="-|>", arrowsize=14, node_size=sizes,
                           connectionstyle="arc3,rad=0.08")
    nx.draw_networkx_nodes(graph, pos, ax=ax, node_size=sizes, node_color=colors,
                           edgecolors=SURFACE, linewidths=2)
    # Number on edges with weight > 1 only (selective labels).
    heavy = {(u, v): d["weight"] for u, v, d in graph.edges(data=True) if d["weight"] > 1}
    if heavy:
        nx.draw_networkx_edge_labels(graph, pos, edge_labels=heavy, ax=ax, font_size=8,
                                     font_color=TEXT, bbox=dict(boxstyle="round,pad=0.15",
                                                                fc=SURFACE, ec="none"),
                                     connectionstyle="arc3,rad=0.08")
    _labels(ax, graph, pos, sizes)
    first = _role_legend(ax)
    ax.add_artist(first)
    second = _size_legend(ax, max_activity, _nice_values(max_activity))
    ax.add_artist(second)
    width_handles = [Line2D([], [], color=TEXT_SECONDARY, linewidth=edge_width(w), label=str(w))
                     for w in sorted({1, max(weights, default=1)} | ({3} if max(weights, default=1) > 3 else set()))]
    third = ax.legend(handles=width_handles, title="Questions answered (edge)",
                      loc="center left", bbox_to_anchor=(1.0, 0.62), frameon=False, fontsize=8,
                      title_fontsize=9)
    fig.tight_layout()
    # Legends added with add_artist are not counted by bbox_inches="tight" unless listed.
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches="tight",
                bbox_extra_artists=[first, second, third])
    plt.close(fig)


def _nice_values(max_activity: int) -> list[int]:
    candidates = [10, 50, 100, 250, 500, 800]
    values = [v for v in candidates if v <= max_activity]
    return [values[0], values[len(values) // 2], values[-1]] if len(values) >= 3 else values or [max_activity]


def draw_bloom_multiedge(multigraph: nx.MultiDiGraph, pos: dict, path: Path, title: str,
                         subtitle: str) -> None:
    """All levels on one figure: one curved edge per (pair, level), coloured by level."""
    max_activity = max((multigraph.nodes[n].get("activity", 0) for n in multigraph), default=1)
    sizes = node_sizes(multigraph, max_activity)
    size_of = dict(zip(multigraph, sizes))
    fig, ax = plt.subplots(figsize=(13, 9), facecolor=SURFACE)
    _style(ax, title, subtitle)
    pair_levels: dict[tuple, list[tuple[str, int]]] = {}
    for u, v, level, data in multigraph.edges(keys=True, data=True):
        pair_levels.setdefault((u, v), []).append((level, data["weight"]))
    for (u, v), items in pair_levels.items():
        items.sort(key=lambda t: LEVELS.index(t[0]))
        count = len(items)
        for i, (level, weight) in enumerate(items):
            rad = 0.08 + 0.14 * (i - (count - 1) / 2) if count > 1 else 0.08
            nx.draw_networkx_edges(nx.DiGraph([(u, v)]), pos, ax=ax, edgelist=[(u, v)],
                                   width=edge_width(weight), edge_color=LEVEL_COLORS[level],
                                   arrows=True, arrowstyle="-|>", arrowsize=12,
                                   node_size=[size_of[u], size_of[v]], nodelist=[u, v],
                                   connectionstyle=f"arc3,rad={rad:.3f}")
    nx.draw_networkx_nodes(multigraph, pos, ax=ax, node_size=sizes, node_color="#ffffff",
                           edgecolors=TEXT_SECONDARY, linewidths=1.2)
    _labels(ax, multigraph, pos, sizes)
    handles = [Line2D([], [], color=c, linewidth=3, label=l) for l, c in LEVEL_COLORS.items()]
    ax.legend(handles=handles, title="Bloom's level of the questions", loc="upper left",
              bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=9, title_fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def draw_bloom_small_multiples(multigraph: nx.MultiDiGraph, pos: dict, path: Path,
                               title: str) -> None:
    """One panel per level, same positions; that level's edges in colour, the rest faded."""
    max_activity = max((multigraph.nodes[n].get("activity", 0) for n in multigraph), default=1)
    sizes = [s * 0.45 for s in node_sizes(multigraph, max_activity)]
    fig, axes = plt.subplots(2, 3, figsize=(18, 11), facecolor=SURFACE)
    for ax, level in zip(axes.flat, LEVELS):
        edges = [(u, v, d["weight"]) for u, v, k, d in multigraph.edges(keys=True, data=True)
                 if k == level]
        total = sum(w for *_, w in edges)
        _style(ax, level, f"{len(edges)} edges, {total} questions answered")
        simple = nx.DiGraph()
        simple.add_nodes_from(multigraph.nodes(data=True))
        simple.add_weighted_edges_from(edges)
        involved = {n for u, v, _ in edges for n in (u, v)}
        colors = [LEVEL_COLORS[level] if n in involved else FADED for n in simple]
        if edges:
            nx.draw_networkx_edges(simple, pos, ax=ax, width=[edge_width(w) * 1.2 for *_, w in edges],
                                   edgelist=[(u, v) for u, v, _ in edges],
                                   edge_color=LEVEL_COLORS[level], arrows=True,
                                   arrowstyle="-|>", arrowsize=11, node_size=sizes,
                                   connectionstyle="arc3,rad=0.08")
        nx.draw_networkx_nodes(simple, pos, ax=ax, node_size=sizes, node_color=colors,
                               edgecolors=SURFACE, linewidths=1.5)
        for node, size in zip(simple, sizes):
            if node in involved:
                x, y = pos[node]
                ax.annotate(short(simple.nodes[node].get("name", str(node)), 14), (x, y),
                            xytext=(0, -(math.sqrt(size) / 2 + 2)), textcoords="offset points",
                            ha="center", va="top", fontsize=7, color=TEXT)
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def draw_level_bars(counts: dict[str, int], path: Path, title: str) -> None:
    """Horizontal bars: number of questions at each level (one series, so no legend)."""
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    levels = LEVELS[::-1]
    values = [counts.get(l, 0) for l in levels]
    bars = ax.barh(levels, values, color="#2a78d6", height=0.62)
    total = sum(values) or 1
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() + total * 0.005, bar.get_y() + bar.get_height() / 2,
                f"{value:,} ({value / total:.0%})", va="center", fontsize=9, color=TEXT)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=TEXT)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color(FADED)
    ax.spines["bottom"].set_color(FADED)
    ax.tick_params(colors=TEXT_SECONDARY)
    ax.set_xlabel("Questions", color=TEXT_SECONDARY)
    ax.set_xlim(0, max(values, default=1) * 1.22)
    fig.tight_layout()
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def draw_answerer_profiles(shares, path: Path, title: str) -> None:
    """100% stacked bars: the mix of Bloom's levels each top answerer answered.

    `shares` is a DataFrame indexed by answerer name with one column per level (fractions).
    """
    fig, ax = plt.subplots(figsize=(10, 0.45 * len(shares) + 1.8), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    left = [0.0] * len(shares)
    names = [short(str(n), 22) for n in shares.index]
    for level in LEVELS:
        values = list(shares[level]) if level in shares else [0.0] * len(shares)
        ax.barh(names, values, left=left, color=LEVEL_COLORS[level], label=level,
                edgecolor=SURFACE, linewidth=2, height=0.66)
        left = [l + v for l, v in zip(left, values)]
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=TEXT)
    ax.legend(ncols=6, loc="upper left", bbox_to_anchor=(0, -0.08 if len(shares) > 6 else -0.15),
              frameon=False, fontsize=8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=TEXT_SECONDARY, length=0)
    fig.tight_layout()
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
