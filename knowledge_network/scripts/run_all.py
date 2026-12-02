"""Run every step after the download, in order.

    python -m knowledge_network.scripts.run_all            # clean, network, classify, Bloom's
    python -m knowledge_network.scripts.run_all --fetch    # download first (uses API quota)

The hand-label sample is not redrawn: data/labels/hand_labels.csv is kept as it is.
"""

from __future__ import annotations

import argparse
import sys

from knowledge_network.scripts import bloom_network, classify, clean, fetch, network


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="download the data first (about 150 API requests)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # user names include non-Latin scripts
        sys.stdout.reconfigure(encoding="utf-8")
    steps = [("clean", clean.main), ("network", network.main), ("classify", classify.main),
             ("bloom_network", bloom_network.main)]
    if args.fetch:
        steps.insert(0, ("fetch", lambda: fetch.main([])))
    for name, step in steps:
        print(f"\n=== {name} ===")
        step()


if __name__ == "__main__":
    main()
