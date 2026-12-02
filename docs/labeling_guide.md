# Hand-labelling guide: one Bloom's level per question

Used for the 100 questions in [`data/labels/hand_labels.csv`](../data/labels/hand_labels.csv)
(random sample, seed 329; first 60 = dev, last 40 = test). Each question gets the **one level
that matches what the asker needs from the answer**, read from the title and the code-free
body. The levels and their verbs follow the ACM
[Bloom's for Computing](https://ccecc.acm.org/assessment/blooms-for-computing) table.

| Level | The asker wants to... | ACM verbs that signal it | Example from the sample |
|---|---|---|---|
| Remembering | find or recall something that already exists: a built-in, a name, a library, a resource | define, find, identify, list, locate, recall, retrieve, select | "Is there a Dart idiom for Map.mapValues...?" |
| Understanding | have a concept, or code that already works, explained to them | describe, explain, interpret, summarize, infer | "Can someone explain Hoare's partitioning scheme to me?" |
| Applying | carry out a known technique for a concrete task | apply, implement, code, convert, use, write, solve | "Sort a Map<String,Map<String,String>> in desc order dart" |
| Analyzing | break something down: time or space complexity, how two things differ, tracing what code does | analyze, compare, contrast, deduce, examine, trace | "Analyzing time complexity of m operations in Union-Find structure" |
| Evaluating | judge, choose, debug or optimize: "which is best", "why is my code wrong", "make this faster" | assess, choose, debug, justify, optimize, test, verify | "What is wrong with this way to reverse a linked list recursively?" |
| Creating | devise a new algorithm or design for a problem with no ready-made answer | design, devise, develop, formulate, construct | "maximum number of subarrays that contains both maximum and minimum elements..." |

## Decisions for the hard cases

- **Debugging is Evaluating.** The ACM table lists *debug* under Evaluating. A question whose
  real request is "my code fails, what's wrong" is Evaluating even if the title says
  "implement" or "convert".
- **Optimizing working code is Evaluating; inventing the algorithm is Creating.** "How do I
  reduce the time complexity of my solution?" is Evaluating (*optimize*). A competitive-style
  problem statement with no working approach ("Given an array..., count...") is Creating.
- **"Which data structure should I use?" is Evaluating** (*choose*, *judge*), unless the asker
  must design something new around several requirements, which is Creating.
- **Implementing a textbook structure is Applying** ("delete in a BST"), not Creating.
- **Confusion about someone else's working code is Understanding**; confusion about why your own
  code fails is Evaluating.
- **Complexity questions are Analyzing**, including "is my analysis right?".

## Who labelled them

The 100 labels in this repository are a **first draft made by Claude (the AI assistant that
wrote the code)**, from the title and the first part of each body, following the rules above.
They were written before the classifier rules were refined. They should be checked and
corrected by the student before the evaluation numbers are reported as hand labels: edit the
`label` column, then rerun `python -m knowledge_network.scripts.classify`.
