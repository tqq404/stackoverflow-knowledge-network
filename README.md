# StackOverflow Knowledge Network

**StackOverflow's [data-structures] tag, studied as an open classroom: who teaches whom, and
at what level of Bloom's taxonomy.**

This project downloads every answered [data-structures] question posted from January 2018 to
October 2026, using the official [Stack Exchange API](https://api.stackexchange.com/). It
covers 12,199 questions and their answers, and then:

1. builds a directed network where users are nodes and an edge points from the person who
   answered to the person who asked,
2. measures the network with in-degree centrality, out-degree centrality, and HITS hub and
   authority scores,
3. places every question at one Bloom's taxonomy level, using the verbs of the ACM
   [Bloom's for Computing](https://ccecc.acm.org/assessment/blooms-for-computing) table,
4. splits the network into one edge per Bloom's level, to see who answers which kind of
   question.

The full write-up is in **[`docs/report.md`](docs/report.md)**.

![Who answers whom: 20 users](results/figures/network_top20.png)


## Key findings

| Question | Finding |
|---|---|
| How big is the network? | 18,805 users, 17,156 answerer → asker edges and 17,352 answered questions, after cleaning. |
| Study group or lecture hall? | **Lecture hall.** Only 173 users both ask and answer, and no two users ever answered each other. 99% of edges carry a single question, and the top 1% of answerers (89 people) wrote 24% of all answers. |
| Who are the hubs? | **trincot** (hub score 0.39: 806 answers to 740 different people), then Matt Timmermans and Nina Scholz. |
| Who are the authorities? | The askers served by the strongest hubs: Lance Pollard, Pravin Poudel and Sougata Mukherjee. |
| What do people ask? | Applying 44%, Evaluating (mostly debugging) 30%, Understanding 10%, Analyzing 9%, Creating 6%, Remembering 2%. |
| How accurate is the classifier? | 62% exact and 78% within one level on 40 held-out labelled questions. Matching verbs alone scores 22%. |
| Do the busiest answerers take harder questions? | Slightly. 48% of their questions are at Analyzing or above, against 43% for everyone else (p < 0.001). But the number of answers a user gives doesn't predict level (ρ = −0.08). |

## Assignment checklist

| Requirement | Where it is |
|---|---|
| Extract data with the official Stack Exchange API, one tag, saved as CSV | `knowledge_network/services/stackexchange.py`, `data/processed/questions.csv`, `answers.csv`, `users.csv` |
| Directed graph: users are nodes, edge from answerer to asker | `knowledge_network/services/graph.py` |
| Node size = questioning and answering activity | `results/figures/network_top20.png` (size = asked + answered) |
| Edge thickness = questions answered between the pair | `results/figures/network_top20.png` (width and label = count) |
| Filter to about 20 nodes by frequency | `select_display_nodes` in `graph.py`: the 6 top answerers plus the askers they answer most |
| In-degree centrality, out-degree centrality, hub and authority, explained | `results/tables/display_nodes_measures.md`, [`docs/report.md` §3](docs/report.md#3-centrality-and-hits) |
| Each question at a Bloom's level, using the ACM verb table | `knowledge_network/services/bloom.py`, `data/processed/questions_bloom.csv`, [`docs/report.md` §4](docs/report.md#4-blooms-taxonomy) |
| A separate edge per Bloom's level, thickness = frequency | `results/figures/bloom_network_multiedge.png` |
| A separate graph for each Bloom's level | `results/figures/bloom_network_by_level.png` |


## How the pipeline works

```mermaid
flowchart LR
    api["Stack Exchange API"] --> fetch["1. fetch"] --> raw[("raw download<br/>.jsonl.gz")]
    raw --> clean["2. clean"] --> csv[("questions / answers / users<br/>CSV")]
    csv --> net["3. network<br/>graph, centrality, HITS"]
    csv --> cls["4. classify<br/>Bloom's level"]
    labels[("labelled sample<br/>100 questions")] --> cls
    net --> bn["5. bloom_network<br/>one edge per level"]
    cls --> bn
```

| Step | What it does | Main output |
|---|---|---|
| **1. Fetch** | Queries `/search/advanced` with `tagged=data-structures` and `answers=1`, in 3-month windows. A custom filter puts each question's answers in the same response, so the download takes 143 requests. The client follows the API's `backoff` instruction and retries temporary errors. | `data/raw/data-structures_questions.jsonl.gz` |
| **2. Clean** | Drops deleted accounts, self-answers and repeat answers by the same user, and removes code blocks from question bodies. Result: 11,744 questions, 17,352 answers, 18,805 users. | `data/processed/*.csv`, `results/tables/cleaning_summary.md` |
| **3. Network** | Edge answerer → asker. Edge weight is the number of questions answered; node size is questions asked plus answers given. Measures are computed on the full graph. The drawing shows 20 users: the 6 top answerers plus the askers they answered most. | `results/figures/network_top20.png`, `results/tables/display_nodes_measures.md` |
| **4. Classify** | Places each question at one Bloom's level. v1 matches the ACM verbs. v2 adds title weighting, a filter for nouns like "linked *list*", and question phrases such as "time complexity" or "segmentation fault". Both are scored on a 60/40 dev/test split of 100 labelled questions. | `data/processed/questions_bloom.csv`, `results/tables/bloom_evaluation.md` |
| **5. Bloom's network** | Splits each edge into one edge per Bloom's level. Draws a combined figure, one panel per level with the same node positions, and the level mix of each top answerer. | `results/figures/bloom_*.png`, `results/tables/bloom_*.csv` |

### Figures

| Figure | Shows |
|---|---|
| [`network_top20.png`](results/figures/network_top20.png) | The 20-user answer network (size = activity, width = questions answered) |
| [`bloom_levels.png`](results/figures/bloom_levels.png) | How many questions fall at each Bloom's level |
| [`bloom_network_multiedge.png`](results/figures/bloom_network_multiedge.png) | The same 20 users with one coloured edge per Bloom's level |
| [`bloom_network_by_level.png`](results/figures/bloom_network_by_level.png) | One panel per Bloom's level, same node positions |
| [`bloom_answerer_profiles.png`](results/figures/bloom_answerer_profiles.png) | The level mix of the questions each of the 15 top answerers answered |

### Reading the network measures

Edges point **from the answerer to the asker**. That sets how each measure reads:

- **In-degree centrality** is the share of other users who answered you: how many *different*
  helpers an asker reached.
- **Out-degree centrality** is the share of other users you answered: how many *different*
  people a helper reached.
- **Hub score** is high for users who answer the askers that other strong answerers also
  answer. These are the central helpers.
- **Authority score** is high for askers answered by strong hubs. Because of the edge
  direction this means a *well-served asker*, not an expert.

## Repository layout

```
knowledge_network/
├── settings.py            tag, date range, file paths, optional API key (.env)
├── services/              the project's logic
│   ├── stackexchange.py   API client: filter, date windows, backoff, retries
│   ├── cleaning.py        raw download → tidy tables (cleaning rules)
│   ├── graph.py           build the graph, pick the drawn nodes, summary statistics
│   ├── metrics.py         in/out-degree centrality, weighted HITS, ranks
│   ├── bloom.py           ACM verb table, classifiers v1 and v2, accuracy report
│   ├── bloom_graph.py     one-edge-per-level graph, answerer profiles, statistical tests
│   └── plotting.py        every figure
└── scripts/               one command per step
    ├── fetch.py  clean.py  network.py  sample_labels.py
    └── classify.py  bloom_network.py  run_all.py
tests/                     46 pytest tests on a small fake download (no network needed)
data/
├── raw/                   the API download (gzipped JSON lines)
├── processed/             cleaned CSVs and each question's Bloom's level
└── labels/                the 100 labelled questions (60 dev, 40 test)
results/
├── figures/               all charts and network drawings
└── tables/                every number quoted in the report
docs/
├── report.md              written analysis
├── labeling_guide.md      the rules used to label questions by Bloom's level
└── presentation_outline.md
```


## Running it

Requires **Python 3.12**.

```bash
git clone https://github.com/tqq404/stackoverflow-knowledge-network.git
cd stackoverflow-knowledge-network
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The download is included in the repository, so every result can be rebuilt **without calling
the API**:

```bash
python -m knowledge_network.scripts.run_all   # clean → network → classify → bloom_network
pytest                                        # 46 tests, no network needed
```

Or run the steps one at a time:

```bash
python -m knowledge_network.scripts.fetch          # re-download (about 150 of the 300 free daily requests)
python -m knowledge_network.scripts.clean
python -m knowledge_network.scripts.network
python -m knowledge_network.scripts.classify
python -m knowledge_network.scripts.bloom_network
python -m knowledge_network.scripts.sample_labels  # only to draw a new sample to label
```

### Settings

Copy `.env.example` to `.env` to change any of these. A blank value keeps the default.

| Variable | Default | Meaning |
|---|---|---|
| `STACK_API_KEY` | (none) | Optional [Stack Apps](https://stackapps.com/) key. Raises the daily quota from 300 to 10,000 requests. |
| `SO_TAG` | `data-structures` | The tag to study |
| `SO_FROM_DATE` / `SO_TO_DATE` | `2018-01-01` / `2026-10-31` | Question creation dates (both days included) |
| `DISPLAY_NODES` | `20` | Number of users in the drawn graph |
| `SEED` | `329` | Seed for the label sample and the layout |

To study another tag or period, change these and run
`python -m knowledge_network.scripts.run_all --fetch`. A new tag also needs a new labelled sample.

## Limitations

- **The Bloom's labels come from rules,** so read the level mix as a comparison between groups,
  not as a verdict on single questions. The 100 labelled questions are a first-pass labelling
  (see `docs/labeling_guide.md`).
- **Each question gets one level,** although many both ask for an implementation and report a
  bug.
- **Only answers are modelled.** Comments, votes and accepted answers are left out.
- **HITS scores only one connected block** (4,548 answerers and 6,121 askers around trincot).
  Everyone else scores 0.
- **A re-download can differ slightly,** as posts are deleted or edited over time. The data in
  this repository was downloaded on 2026-12-01.
