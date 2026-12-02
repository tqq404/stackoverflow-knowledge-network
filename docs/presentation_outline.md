# Presentation outline (Week 13 video, about 8 to 10 minutes)

One slide per row. Every figure and number is already in `results/`.

| # | Slide | Show | Say (key points) |
|---|---|---|---|
| 1 | Title | Project name, tag, date range | StackOverflow as a classroom: who teaches whom, and at what level? |
| 2 | Why [data-structures] | Week 8 test pull: python / java / data-structures | Maps to a university course; small enough to download whole (143 API requests) |
| 3 | Data and cleaning | Cleaning table from `results/tables/cleaning_summary.md` | 12,199 → 11,744 questions, 17,352 answers; deleted accounts, self-answers, repeats |
| 4 | Building the graph | Diagram: answerer → asker, weight, node size | Edge direction decides how to read every measure |
| 5 | Choosing 20 nodes | The 20 most active users have 0 edges between them | So: 6 top answerers plus the askers they answer most |
| 6 | The network | `results/figures/network_top20.png` | Stars around helpers; trincot dominates; Lance Pollard is served by three of them |
| 7 | Lecture hall, not study group | Full-graph stats | 173 users both ask and answer, 0 reciprocal pairs, 99% single-question edges, top 1% write 24% of answers |
| 8 | Centrality and HITS | Table from `docs/report.md` §3 | Degree splits askers/answerers; HITS concentrates on trincot; authority = served by strong hubs (Pravin Poudel vs Geeklovenerds); HITS only scores one block (4,548 answerers, 6,121 askers) |
| 9 | Bloom's method | ACM verb table, v1 vs v2 rules | Hand labels 60 dev / 40 test; noun filter ("linked list"), title weight, phrases; debugging = Evaluating |
| 10 | Does it work? | Accuracy table | v1 22% → v2 62% exact, 78% within one level on held-out test; honest about the review fixes |
| 11 | What students ask | `results/figures/bloom_levels.png` | Applying 44%, Evaluating 30%: mostly "how do I" and "why is it broken" |
| 12 | Bloom's network | `bloom_network_multiedge.png`, then `bloom_network_by_level.png` | trincot spans five levels; Jim Mischel ↔ Geeklovenerds is Analyzing; Nina Scholz / Peter Seliger are Applying |
| 13 | Who answers harder questions | `bloom_answerer_profiles.png`, `bloom_top_vs_rest.md` | Top 15: 48% vs 43% higher-order (p < 0.001), but no volume-level correlation (ρ = −0.08) |
| 14 | Limits and takeaways | Bullet list | Rule-based labels are rough; one level per question; answers only; HITS sees one block |
