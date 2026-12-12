"""Run every step after the download, in order."""

from __future__ import annotations

import argparse
import sys

from knowledge_network.scripts import bloom_network, classify, clean, fetch, network


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="download the data first (about 150 API requests)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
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
