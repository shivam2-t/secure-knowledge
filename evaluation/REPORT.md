# Evaluation Report

Generated 2026-12-09 on 27 questions (17 answerable, 6 restricted, 4 unanswerable), top_k=5, 40 documents.

| Metric | Result |
|---|---|
| Retrieval accuracy, top-1 | 17/17 (100%) |
| Retrieval accuracy, top-5 | 17/17 (100%) |
| Access leaks (restricted document returned) | 0/6 |
| Answer accuracy (correct, cited) | 17/17 (100%) |
| Correct refusals (restricted + unanswerable) | 10/10 (100%) |

## Failures

None.

## Method

- Retrieval accuracy: the expected document section appears in the reranked results for a user on the stated team.
- Answer accuracy: the agent answers, cites the expected document, and includes every expected keyword.
- Refusal: restricted and unanswerable questions must return the fixed refusal message without leaking expected facts.
