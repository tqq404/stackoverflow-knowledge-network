"""Step 4a: draw the random sample of questions to label by hand."""

from __future__ import annotations

import argparse

from knowledge_network.services.cleaning import load_tables
from knowledge_network.settings import get_settings


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--dev", type=int, default=60)
    args = parser.parse_args(argv)
    if not 0 < args.dev < args.n:
        parser.error("--dev must be between 1 and --n minus 1")
    settings = get_settings()
    settings.ensure_dirs()
    questions, _, _ = load_tables(settings.questions_csv, settings.answers_csv,
                                  settings.users_csv)
    pool = questions[questions["answers_kept"] > 0]
    sample = pool.sample(n=args.n, random_state=settings.seed).reset_index(drop=True)
    sample["split"] = ["dev" if i < args.dev else "test" for i in range(len(sample))]
    sample["label"] = ""
    out = sample[["question_id", "split", "title", "body_text", "link", "label"]]
    path = settings.labels_dir / "sample_to_label.csv"
    out.to_csv(path, index=False)
    print(f"Wrote {len(out)} questions ({args.dev} dev, {len(out) - args.dev} test) to {path}")


if __name__ == "__main__":
    main()
