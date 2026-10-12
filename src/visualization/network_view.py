"""Ego-network visualization for a flagged account (upstream/downstream flows).

See PLAN.md Section 12.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx


def render_ego_graph(graph: nx.DiGraph, node: tuple[str, str], output: Path) -> Path:
    """Draw the focal account and all immediate in/out neighbors, without labels."""
    if node not in graph:
        raise ValueError(f"Account not in graph: {node}")
    neighbors = set(graph.predecessors(node)) | set(graph.successors(node))
    ego = graph.subgraph({node} | neighbors).copy()
    # shortcut: full one-hop drawings suit small neighborhoods; add filtering for high-degree accounts.
    positions = nx.shell_layout(ego, nlist=[[node], sorted(neighbors)]) if neighbors else {node: (0, 0)}
    fig, ax = plt.subplots(figsize=(11, 8))
    colors = ["#235b83" if account == node else "#d9e8ef" for account in ego]
    nx.draw_networkx_nodes(ego, positions, ax=ax, node_color=colors, node_size=4500)
    for account in ego:
        x, y = positions[account]
        ax.text(x, y, f"{account[1]}\nBank {account[0]}", ha="center", va="center",
                fontsize=11, color="white" if account == node else "#172b3a")
    nx.draw_networkx_edges(ego, positions, ax=ax, node_size=4500,
                           arrowsize=24, edge_color="#526b7b", width=1.8,
                           connectionstyle="arc3,rad=0.08")
    labels = {(sender, receiver): f"{attrs['txn_count']:,} transfers\n${attrs['total_usd']:,.2f} paid"
              for sender, receiver, attrs in ego.edges(data=True)}
    nx.draw_networkx_edge_labels(ego, positions, edge_labels=labels, ax=ax,
                                 font_size=10, rotate=False, connectionstyle="arc3,rad=0.08")
    ax.set_title(f"HI-Small: account {node[1]} and direct counterparties\n"
                 f"{graph.graph['observation_start']} — {graph.graph['observation_end']}",
                 fontsize=14, pad=22)
    ax.set_axis_off()
    ax.margins(.25)
    fig.text(.5, .035, "Arrows: sender → receiver | Amounts: sender-paid USD | Dark node: focal account\n"
             "One-hop induced subgraph; self-transfers excluded. Color does not indicate risk.",
             ha="center", fontsize=10, color="#34495e")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return output
