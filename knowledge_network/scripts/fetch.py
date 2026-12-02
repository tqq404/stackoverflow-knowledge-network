"""Step 1: download every answered question in the tag and date range.

    python -m knowledge_network.scripts.fetch

Writes data/raw/<tag>_questions.jsonl (one question per line, answers embedded). Uses about
150 API requests; without STACK_API_KEY the daily quota is 300.
"""

from __future__ import annotations

import argparse
import logging

from knowledge_network.services.stackexchange import StackExchangeClient, fetch_to_jsonl
from knowledge_network.settings import get_settings


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--window-months", type=int, default=3,
                        help="months per request window (smaller if a window needs >25 pages)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    settings = get_settings()
    settings.ensure_dirs()
    client = StackExchangeClient(api_key=settings.api_key)
    count = fetch_to_jsonl(client, settings.tag, settings.from_date, settings.to_date,
                           settings.raw_questions_path, window_months=args.window_months)
    print(f"Saved {count:,} answered [{settings.tag}] questions to {settings.raw_questions_path}"
          f" using {client.requests_made} requests (quota left {client.quota_remaining}).")


if __name__ == "__main__":
    main()
