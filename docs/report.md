# A knowledge network from StackOverflow's [data-structures] tag

COSC 329, Project 4 (one-person option). Every number below is produced by the scripts in
`knowledge_network/scripts/` and saved in `results/tables/`; rerun them with
`python -m knowledge_network.scripts.run_all`.

## 1. Data

**Why [data-structures].** In Week 8 a test pull compared [python], [java] and
[data-structures]. The first two are huge and mostly about language features and libraries.
[data-structures] maps straight onto a university course (lists, trees, heaps, graphs,
complexity), and its size (about 12,000 answered questions in 2018 to 2026) can be downloaded
whole within the free API quota, so no sampling was needed.

**Download.** The Stack Exchange API v2.3 `/search/advanced` endpoint, `tagged=data-structures`,
`answers=1` (at least one answer), created 2018-01-01 to 2026-10-31. A custom filter returns
each question's body and all its answers in the same response, so the full pull took 143
requests. The range was split into 3-month windows so no request pages past 25, and the
client honours the API's `backoff` field and retries temporary errors
(`knowledge_network/services/stackexchange.py`). The raw download is kept in
`data/raw/data-structures_questions.jsonl.gz`.

**Cleaning** (`results/tables/cleaning_summary.md`):

| Step | Count |
|---|---:|
| Raw answered questions | 12,199 |
| Raw answers | 19,173 |
| Questions dropped: asker's account deleted (and their 735 answers) | 455 |
| Answers dropped: answerer's account deleted | 307 |
| Answers dropped: self-answers | 712 |
| Answers dropped: the same user answering the same question again | 67 |
| **Questions kept** | **11,744** |
| of which no answer is left (no edge) | 451 |
| **Answers kept** (= questions answered between two different users) | **17,352** |
| **Users** | **18,805** |

The question count matches Week 8 exactly. The answer count is 13 lower than Week 8's 17,365.
The re-download was made on 2026-12-01, and posts deleted or edited since then are the likely
cause.

Activity fell sharply after 2022 (1,844 questions in 2022, 865 in 2023, 437 in 2024 and 93 in
2025). This follows the general decline in new StackOverflow questions since AI assistants
became common.

## 2. The answer network

**Definition** (`knowledge_network/services/graph.py`): nodes are users. A directed edge
u → v means u answered v's question. Its weight is the number of v's questions that u
answered. Node size is activity, meaning questions asked plus answers given.

**The full graph** (`results/tables/graph_summary.md`):

| Statistic | Value |
|---|---:|
| Users / edges | 18,805 / 17,156 |
| Edges with weight 1 | 17,012 (99.2%) |
| Heaviest edge | 9 questions (trincot → Lance Pollard) |
| Users who answered someone / received an answer | 8,917 / 9,705 |
| Users who did both | 173 |
| Reciprocal pairs (A answered B and B answered A) | 0 |
| Weakly connected components | 3,333 (largest: 10,764 users) |
| Share of all answers written by the top 1% of answerers (89 people) | 23.6% |
| Answerers who answered exactly once | 80.6% |

As a classroom, this is a lecture hall rather than a study group. Askers and answerers are
almost entirely separate groups: only 173 users did both, and no two users ever helped each
other in both directions. Almost every relationship is a one-off, because 99% of edges carry a
single question. A small group of teachers carries the load. The 89 busiest answerers wrote
almost a quarter of all answers, and one user, trincot, wrote 806 of them (4.6%).

**Choosing ~20 nodes.** The 20 most active users have **no edges between them**, because they
are all answerers and answerers don't answer each other. So the drawn graph keeps the 6 users
with the most answers. Each of them gets their most-answered asker, and the remaining places go
to the askers who received the most answers from those 6. That gives 20 users and 20 edges
covering 73 questions ([figure](../results/figures/network_top20.png)).

![Answer network, 20 users](../results/figures/network_top20.png)

The drawing is a radial tree. Answerers sit on the inner ring, and each asker sits on the outer
ring in the sector of the answerer who helped them most. Most askers hang off trincot, and the
thickest edges (9, 7, 6 and 6 questions) all leave trincot. Lance Pollard, the most active
asker, is the only one served by three of the six top answerers.

## 3. Centrality and HITS

All measures are computed on the **full** graph and then reported for the 20 drawn users
(`results/tables/display_nodes_measures.md`). With edges pointing answerer → asker:

- **In-degree centrality** is the share of all other users who answered you. It measures how
  many *different* helpers an asker reached.
- **Out-degree centrality** is the share of all other users you answered. It measures how many
  *different* people a helper reached.
- **Hub (HITS)** is high for users who answer the askers that other strong answerers also
  answer. These are the central helpers.
- **Authority (HITS)** is high for askers who are answered by strong hubs. Because of the edge
  direction this means *well-served asker*, not *expert*.

All 20 drawn users. In-degree and out-degree are counts of distinct users; the centralities
divide them by n − 1 = 18,804. Ranks are among all 18,805 users; a score of 0 has no rank (—).

| User | Role | Asked | Answered | In-deg. | Out-deg. | In-degree c. | Out-degree c. | Hub (rank) | Authority (rank) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| trincot | answerer | 0 | 806 | 0 | 740 | 0 | 0.0394 | 0.3928 (1) | 0 (—) |
| Matt Timmermans | both | 1 | 301 | 0 | 293 | 0 | 0.0156 | 0.0297 (2) | 0 (—) |
| Jim Mischel | answerer | 0 | 154 | 0 | 150 | 0 | 0.0080 | 5.86e-4 (190) | 0 (—) |
| Peter Seliger | answerer | 0 | 115 | 0 | 111 | 0 | 0.0059 | 7.78e-4 (136) | 0 (—) |
| templatetypedef | both | 5 | 105 | 1 | 104 | 5.32e-5 | 0.0055 | 0.0038 (21) | 0 (—) |
| Nina Scholz | answerer | 0 | 102 | 0 | 94 | 0 | 0.0050 | 0.0170 (3) | 0 (—) |
| Rajat kashyap | both | 8 | 1 | 12 | 1 | 6.38e-4 | 5.32e-5 | 0 (—) | 0.0036 (8) |
| Lance Pollard | asker | 36 | 0 | 31 | 0 | 0.0016 | 0 | 0 (—) | 0.0115 (1) |
| Sougata Mukherjee | asker | 15 | 0 | 19 | 0 | 0.0010 | 0 | 0 (—) | 0.0073 (3) |
| meallhour | asker | 14 | 0 | 22 | 0 | 0.0012 | 0 | 0 (—) | 0.0037 (7) |
| tusharRawat | asker | 13 | 0 | 19 | 0 | 0.0010 | 0 | 0 (—) | 0.0017 (37) |
| Pravin Poudel | asker | 13 | 0 | 10 | 0 | 5.32e-4 | 0 | 0 (—) | 0.0083 (2) |
| Geeklovenerds | asker | 10 | 0 | 11 | 0 | 5.85e-4 | 0 | 0 (—) | 3.15e-5 (1,209) |
| Karina | asker | 10 | 0 | 6 | 0 | 3.19e-4 | 0 | 0 (—) | 0.0071 (4) |
| curiousengineer | asker | 8 | 0 | 5 | 0 | 2.66e-4 | 0 | 0 (—) | 0.0047 (6) |
| yapkm01 | asker | 7 | 0 | 6 | 0 | 3.19e-4 | 0 | 0 (—) | 0.0036 (9) |
| v_head | asker | 7 | 0 | 7 | 0 | 3.72e-4 | 0 | 0 (—) | 0.0047 (5) |
| Sergino | asker | 4 | 0 | 11 | 0 | 5.85e-4 | 0 | 0 (—) | 8.30e-6 (1,860) |
| user5711656 | asker | 4 | 0 | 15 | 0 | 7.98e-4 | 0 | 0 (—) | 1.66e-4 (745) |
| Spyromancer | asker | 2 | 0 | 1 | 0 | 5.32e-5 | 0 | 0 (—) | 2.24e-5 (1,304) |

**What the measures say.**

1. **The two degree measures split users into two groups.** Every top answerer has in-degree
   centrality 0 or close to it, and every asker has out-degree centrality 0. This is the
   asker/answerer split from section 2 again.
2. **Out-degree centrality and answer count agree.** Out-degree counts distinct people
   (trincot reached 740 different askers with 806 answers). Because edges are nearly all
   weight 1, the two are close for everyone.
3. **HITS is far more concentrated than degree.** trincot's hub score (0.39) is 13 times the
   next one, although trincot reached only 2.5 times as many askers as Matt Timmermans. HITS
   rewards reaching the *same* askers as other strong helpers, and trincot's askers are often
   ones other top answerers also serve. Jim Mischel answered 150 different people but ranks
   190th as a hub, because those askers are rarely answered by anyone else important.
4. **Authority is about who you were helped by, not how much you asked.** Pravin Poudel
   (13 questions, 10 helpers) ranks 2nd and Karina (10 questions, 6 helpers) 4th, both above
   meallhour (14 questions, 22 helpers). Pravin and Karina were mostly answered by trincot, the
   strongest hub. Geeklovenerds asked 10 questions but ranks 1,209th, because their main helper
   (Jim Mischel) is a weak hub.
5. **HITS only scores one block of the network.** HITS keeps only the main eigenvector of
   A·Aᵀ (for hubs) and Aᵀ·A (for authorities). Those matrices split into blocks: answerers
   linked through askers they share, and askers linked through answerers they share. All the
   score lands in the block around trincot, which holds 4,548 answerers and 6,121 askers.
   Everyone else scores 0, including the 8,041 users in the 3,332 small components and some
   users inside the largest component. NetworkX returned rounding noise (e.g. 1e-58) for these
   users, so the code sets them to exactly 0 and leaves them unranked
   (`knowledge_network/services/metrics.py`).

## 4. Bloom's taxonomy

**Method** (`knowledge_network/services/bloom.py`). Each question gets one level, using the
verbs of the ACM *Bloom's for Computing* table on the title and the code-free body. Code
blocks were removed during cleaning.

- **Hand labels.** A random sample of 100 answered questions was labelled using the rules in
  [`labeling_guide.md`](labeling_guide.md). The first 60 are the dev set and the last 40 the
  test set. **These labels are a draft written by Claude, the AI assistant that wrote the code,
  and need checking by the student.**
- **v1 (baseline).** Count every table verb in any inflection. The level with the most
  matches wins, ties go to the higher level, and a question with no match gets Applying.
- **v2 (one refinement, guided only by the dev errors):**
  - Title verbs count 2 and body verbs 0.5.
  - Words that are usually nouns in this tag ("linked *list*", "hash *map*", "data
    *structure*", "Java *programming*") only count in a verb position.
  - Phrases count too. "time complexity" points to Analyzing. "which data structure",
    "segmentation fault" and "expected output" point to Evaluating (the ACM table puts
    *debug* there). "how does ... work" points to Understanding, and "you are given" to
    Creating.
- The test set was scored once (68% exact). After that, two code reviews found bugs in v2:
  - noun "-ing" forms counted as verbs;
  - the words "and", "to", "one", "first" and "is" let nouns count as verbs;
  - overlapping phrases counted twice;
  - one pattern could match across a whole body.

  They were fixed with no other changes, and both sets were rescored.

| Rules | Set | Exact level | Within one level |
|---|---|---:|---:|
| v1 | dev (60) | 18% | 45% |
| v1 | test (40) | 22% | 38% |
| v2 | dev (60) | 72% | 80% |
| v2 (as first frozen) | test (40) | 68% | 85% |
| **v2 (after the bug fixes)** | **test (40)** | **62%** | **78%** |

Plain verb matching does worse than always guessing the most common level. Guessing
Evaluating for every question would score 45% on the test set, against 22% for v1. In this
tag, the verbs in a question are mostly about the code ("I *used* a *map*, then *find*...")
rather than what the asker wants to learn. Weighting the title and reading question phrases
fixes most of that, and v2 beats the 45% baseline by 17 points.

The weakest levels are Understanding and Creating, with recall of 1/3 and 1/4 on the test set.
Most errors are near misses: 78% of test questions land within one level of the hand label.
With only 40 test questions, each question is worth 2.5 points, so the error bar is wide
(roughly ±15 points).

**Levels across all 11,744 questions** ([figure](../results/figures/bloom_levels.png)):
Applying 44%, Evaluating 30%, Understanding 10%, Analyzing 9%, Creating 6%, Remembering 2%.
285 questions matched nothing and defaulted to Applying. Taken together, this "classroom" is
mostly *doing* (how do I implement X) and *debugging* (why does my X fail), with relatively
little conceptual explanation.

![Bloom's levels](../results/figures/bloom_levels.png)

## 5. The Bloom's network

Each edge u → v is split into one edge per level, with weight equal to the number of v's
questions at that level that u answered. A pair's level weights add up to the plain edge's
weight, which a unit test checks (`knowledge_network/services/bloom_graph.py`).

**The full graph** (`results/tables/bloom_level_edges.csv`). Each level forms its own
network; Applying and Evaluating carry most of the teaching:

| Level | Level edges | Questions answered | Answerers | Askers |
|---|---:|---:|---:|---:|
| Remembering | 358 | 358 | 317 | 208 |
| Understanding | 1,670 | 1,673 | 1,169 | 1,058 |
| Applying | 7,658 | 7,712 | 4,815 | 4,556 |
| Analyzing | 1,470 | 1,479 | 1,018 | 938 |
| Evaluating | 5,054 | 5,085 | 3,140 | 3,146 |
| Creating | 1,042 | 1,045 | 804 | 608 |

**The 20 drawn users.** The 20 edges split into 41 level edges: Applying 15 (33 questions),
Evaluating 11 (18), Analyzing 6 (11), Creating 5 (7), Understanding 3 (3) and
Remembering 1 (1). One combined figure draws a curved, coloured edge per level. Because that
is busy, a second figure gives one panel per level with the same node positions:

![All levels](../results/figures/bloom_network_multiedge.png)
![One panel per level](../results/figures/bloom_network_by_level.png)

What the panels show:

- **trincot appears in five of the six panels.** trincot is the only answerer present at every
  level except Remembering, and takes most of the Creating edges (problem-solving questions
  from Pravin Poudel, meallhour, tusharRawat and curiousengineer).
- **Jim Mischel's link to Geeklovenerds is mostly Analyzing** (4 of 5), and
  **templatetypedef's** edges are Analyzing and Evaluating: complexity and comparison
  questions.
- **Nina Scholz and Peter Seliger** mainly answer Applying questions, which are reshaping and
  implementation tasks.
- **Lance Pollard**, the busiest asker, asks mostly Applying questions (13 of the 15 drawn questions).

**The 15 busiest answerers** ([figure](../results/figures/bloom_answerer_profiles.png),
`results/tables/bloom_answerer_profiles.csv`). "Higher-order" means Analyzing, Evaluating or
Creating.

![Answerer profiles](../results/figures/bloom_answerer_profiles.png)

- **Highest mean levels:** גלעד ברקן (4.26), Vlad from Moscow (4.10) and Abhinav Mathur
  (4.02), with 57 to 63% higher-order questions. Their answers are algorithm puzzles,
  optimisation and debugging.
- **Lowest mean levels:** Peter Seliger (3.40, 23% higher-order), Stef (3.41), Nina Scholz
  (3.53) and Scott Sauyet (3.59). Peter Seliger, Nina Scholz and Scott Sauyet mostly answer
  JavaScript data-reshaping questions, which are Applying.
- **The top 15 versus everyone else** (`results/tables/bloom_top_vs_rest.md`): 48.1% of the
  top 15's answered questions are higher-order, against 43.2% for everyone else (chi-square
  p < 0.001). The mean level is 3.78 against 3.70.
- **Volume doesn't predict difficulty.** Among the 184 users with at least 10 answers, the
  number of answers and the mean level are not correlated (Spearman ρ = −0.08, p = 0.27).
  So the busiest helpers lean slightly toward harder questions as a group, but within the
  active group, answering more doesn't mean answering harder. The difference lies in *which*
  questions each helper picks.

## 6. Limitations

- **Rule-based Bloom's labels are rough.** Accuracy is 62% on 40 test questions, and the hand
  labels themselves are one labeller's draft. Use the level mix for comparing groups, not for
  judging single questions.
- **"One level per question" is a simplification**, because many questions both ask for an
  implementation and report a bug.
- **Only the answer relation is modelled.** Comments, votes and accepted answers are left out,
  so a low-quality answer counts as much as an accepted one.
- **HITS only scores one block.** It says nothing about users outside the block around
  trincot (4,548 answerers and 6,121 askers), including everyone in the small components.
- **Two code reviews.** Separate reviewers checked the pipeline against independent recounts.
  Besides the classifier bugs in section 4, they found:
  - noisy HITS ranks, now fixed by zeroing scores outside the block;
  - a download with no retries, now fixed with retries for temporary errors;
  - two miscounted figures in this report, now corrected.
- **The drawn graph is a selection.** Its shape (stars around top answerers) comes partly from
  how nodes were chosen, so the full-graph statistics in sections 2 and 3 are the ones to cite.
