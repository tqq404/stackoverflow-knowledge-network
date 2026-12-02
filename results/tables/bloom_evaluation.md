# Bloom's classifier against the hand labels

The dev set was used once to refine the rules (v1 to v2). The test set was scored only after v2 was frozen: 68% exact, 85% within one level. Two code reviews then found bugs in v2 (see knowledge_network/services/bloom.py); the numbers below are after fixing them, with no further tuning.

| Rules | Set | Questions | Exact level | Within one level |
|---|---|---:|---:|---:|
| v1 | dev | 60 | 18% | 45% |
| v1 | test | 40 | 22% | 38% |
| v2 | dev | 60 | 72% | 80% |
| v2 | test | 40 | 62% | 78% |

## v2 on the test set: confusion matrix (rows = hand label, columns = rules)

| Hand label | Reme. | Unde. | Appl. | Anal. | Eval. | Crea. |
|---|---:|---:|---:|---:|---:|---:|
| Remembering | 0 | 0 | 0 | 0 | 0 | 0 |
| Understanding | 0 | 1 | 1 | 0 | 1 | 0 |
| Applying | 0 | 0 | 9 | 0 | 1 | 2 |
| Analyzing | 0 | 0 | 1 | 2 | 0 | 0 |
| Evaluating | 0 | 0 | 3 | 3 | 12 | 0 |
| Creating | 0 | 0 | 2 | 0 | 1 | 1 |

## v2 per level, test set

| Level | Hand-labelled | Precision | Recall |
|---|---:|---:|---:|
| Remembering | 0 | n/a | n/a |
| Understanding | 3 | 100% | 33% |
| Applying | 12 | 56% | 75% |
| Analyzing | 3 | 40% | 67% |
| Evaluating | 18 | 80% | 67% |
| Creating | 4 | 33% | 25% |
