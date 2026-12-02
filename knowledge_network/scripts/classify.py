"""Step 4b: classify every question at a Bloom's level and score the rules on the hand labels.

    python -m knowledge_network.scripts.classify

Writes:
- data/processed/questions_bloom.csv  question_id, bloom_v1, bloom_v2 (final), matched, evidence
- results/tables/bloom_evaluation.md  accuracy of v1 and v2 on the dev and test labels,
                                      and the v2 test confusion matrix
- results/tables/bloom_levels.csv     questions per level (v2)
- results/figures/bloom_levels.png
"""

from __future__ import annotations

import pandas as pd

from knowledge_network.services.bloom import LEVELS, accuracy_report, classify_v1, classify_v2
from knowledge_network.services.cleaning import load_tables
from knowledge_network.services.plotting import draw_level_bars
from knowledge_network.settings import get_settings


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def evaluation_markdown(labels: pd.DataFrame) -> str:
    lines = ["# Bloom's classifier against the hand labels", "",
             "The dev set was used once to refine the rules (v1 to v2). The test set was "
             "scored only after v2 was frozen: 68% exact, 85% within one level. Two code reviews "
             "then found bugs in v2 (see knowledge_network/services/bloom.py); the "
             "numbers below are after fixing them, with no further tuning.", "",
             "| Rules | Set | Questions | Exact level | Within one level |",
             "|---|---|---:|---:|---:|"]
    reports = {}
    for version, fn in (("v1", classify_v1), ("v2", classify_v2)):
        for split in ("dev", "test"):
            part = labels[labels["split"] == split]
            pred = [fn(t, b).level for t, b in zip(part["title"], part["body_text"])]
            rep = accuracy_report(list(part["label"]), pred)
            reports[(version, split)] = rep
            lines.append(f"| {version} | {split} | {rep['n']} | {pct(rep['accuracy'])} | "
                         f"{pct(rep['within_one'])} |")
    rep = reports[("v2", "test")]
    lines += ["", "## v2 on the test set: confusion matrix (rows = hand label, columns = rules)",
              "", "| Hand label | " + " | ".join(l[:4] + "." for l in LEVELS) + " |",
              "|---|" + "---:|" * len(LEVELS)]
    for t in LEVELS:
        lines.append(f"| {t} | " + " | ".join(str(rep["confusion"][t][p]) for p in LEVELS) + " |")
    lines += ["", "## v2 per level, test set", "", "| Level | Hand-labelled | Precision | Recall |",
              "|---|---:|---:|---:|"]
    for level, stats in rep["per_level"].items():
        lines.append(f"| {level} | {stats['support']} | {pct(stats['precision'])} | "
                     f"{pct(stats['recall'])} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    questions, _, _ = load_tables(settings.questions_csv, settings.answers_csv,
                                  settings.users_csv)
    rows = []
    for q in questions.itertuples(index=False):
        v1 = classify_v1(q.title, q.body_text)
        v2 = classify_v2(q.title, q.body_text)
        rows.append({"question_id": q.question_id, "bloom_v1": v1.level, "bloom_v2": v2.level,
                     "matched": v2.matched, "evidence": "; ".join(v2.evidence[:12])})
    bloom = pd.DataFrame(rows)
    bloom.to_csv(settings.bloom_csv, index=False)

    counts = bloom["bloom_v2"].value_counts().reindex(LEVELS, fill_value=0)
    counts.rename_axis("level").rename("questions").to_csv(settings.tables_dir / "bloom_levels.csv")
    draw_level_bars(counts.to_dict(), settings.figures_dir / "bloom_levels.png",
                    f"Bloom's level of {len(bloom):,} [{settings.tag}] questions (rules v2)")

    if settings.hand_labels_csv.exists():
        labels = pd.read_csv(settings.hand_labels_csv, keep_default_na=False)
        report = evaluation_markdown(labels)
        (settings.tables_dir / "bloom_evaluation.md").write_text(report, encoding="utf-8")
        print(report)
    else:
        print(f"No {settings.hand_labels_csv}: skipped the evaluation.")
    print(counts.to_string())
    print(f"Unmatched (defaulted to Applying): {(~bloom['matched']).sum():,}")


if __name__ == "__main__":
    main()
