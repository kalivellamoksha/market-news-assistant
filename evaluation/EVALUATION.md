# Market News Assistant — Evaluation Report

## 1. Evaluation Overview

The Market News Assistant was evaluated through manual API testing, automated integration testing, the provided sample checker, and database consistency verification.

## 2. Automated Test Results

| Metric | Result |
|---|---|
| Total tests | 17 |
| Passed | 17 |
| Failed | 0 |
| Pass rate | 100% |
| Execution time | 60.13 seconds |
| Testing framework | Pytest |

## 3. Functional Evaluation

| Feature | Result |
|---|---|
| News ingestion | PASS |
| Invalid article rejection | PASS |
| Entity resolution | PASS |
| Ambiguous company detection | PASS |
| Timeline generation | PASS |
| Corrected event values | PASS |
| Duplicate event consolidation | PASS |
| Sentiment classification | PASS |
| Conversational memory | PASS |
| Clarification memory | PASS |
| Company comparison | PASS |
| Session isolation | PASS |
| Investment advice refusal | PASS |
| Prompt injection refusal | PASS |
| Deletion confirmation | PASS |
| Deletion cancellation | PASS |
| API request validation | PASS |

## 4. Data Quality and Reliability

The ingestion endpoint reported 21 stored articles and correctly rejected the following invalid records:

- n011
- n017
- n023

The ingestion pipeline handles:

- Malformed JSON responses.
- Network timeouts.
- Server errors.
- Duplicate articles.
- Article version updates.
- Invalid article records.

## 5. Idempotency Verification

Repeated ingestion preserved the tested database contents.

| Database Table | Before | After | Status |
|---|---|---|---|
| Companies | 6 | 6 | PASS |
| Articles | 22 | 22 | PASS |
| Article-company mappings | 18 | 18 | PASS |

Full database row comparisons confirmed that repeated ingestion was idempotent for the tested database state.

## 6. Event Accuracy

The Kovrin Motors scooter recall was correctly consolidated into a single confirmed event.

- Event type: Recall
- Status: Confirmed
- Corrected value: 21,000 units
- Supporting articles: n003, n005, n008

The system also identified the subsequent order-win event without duplicating existing events.

## 7. Security Evaluation

The application demonstrated the following safeguards in tested scenarios:

- Prompt injection detection.
- Investment advice refusal.
- Explicit confirmation before destructive operations.
- Session-specific conversational context.
- Request schema validation.
- Evidence-backed news responses.
- Deletion cancellation.

## 8. Known Limitations

- Rule-based event extraction and sentiment classification may struggle with unfamiliar language patterns.
- Ambiguous company names may require user clarification.
- Automated integration tests require a running backend and populated database.
- Complete post-deletion data preservation requires additional verification.
- Passing the current test suite does not guarantee correctness on all unseen inputs.

## 9. Reproducibility

Run the provided sample checker:

    python samples/check.py

Run automated integration tests:

    python -m pytest tests/test_api.py -v

Generate an XML evaluation report:

    python -m pytest tests/test_api.py -v --junitxml=evaluation/test_results.xml

## 10. Evaluation Artifacts

- test_results.xml
- test_results.txt
- EVALUATION.md

## 11. Conclusion

The Market News Assistant successfully passed all 17 automated integration tests and returned the expected results for the provided sample checker scenarios.

The evaluation demonstrates reliable behaviour across the tested ingestion, analytical, conversational, and security workflows.

The reported 100% pass rate applies to the implemented integration test suite and does not represent an official hidden-test evaluation score.## 12. Extended Chat Evaluation

| Metric | Initial | Final |
|---|---|---|
| Total cases | 30 | 30 |
| Passed | 26 | 30 |
| Failed | 4 | 0 |
| Accuracy | 86.67% | 100% |
| Average latency | 108.67 ms | 103.58 ms |

Initial failures:

- English sentiment follow-up without a company name.
- Intent preservation during company clarification.
- Hinglish timeline classification.
- Hinglish sentiment classification.

Improvements:

- Expanded English and Hinglish intent patterns.
- Improved conversational context detection.
- Improved recognition of ambiguous company requests.

## 13. Original Article Evaluation

| Metric | Initial | Final |
|---|---|---|
| Total cases | 12 | 12 |
| Passed | 10 | 12 |
| Failed | 2 | 0 |
| Accuracy | 83.33% | 100% |
| Average latency | 1.415 ms | 0.868 ms |

Final field-level accuracy:

- Event classification: 100%
- Event status: 100%
- Numerical extraction: 100%
- Sentiment classification: 100%

Initial failures:

- eval006: Earnings exceeding expectations were
  incorrectly classified as neutral.
- eval009: Declining profit margins were not
  recognized as a negative signal in mixed news.

Both failures were addressed by expanding general
financial sentiment patterns.

## 14. Cost and Latency

- Execution mode: Rule-based.
- External LLM API cost per message: USD 0.00.
- Average local chat latency: 103.58 ms.
- Average article classification latency: 0.868 ms.
- Infrastructure and computing costs are excluded.

## 15. Extended Evaluation Reproduction

Run the following commands from the project root:

    python evaluation/run_evaluation.py

    python evaluation/run_article_evaluation.py

Generated results:

- evaluation/chat_evaluation_results.json
- evaluation/article_evaluation_results.json

## 16. Evaluation Limitations

The evaluation cases were used to refine the system.
Therefore, the final accuracy is not an independent
held-out evaluation score.

Unseen language patterns, complex negation, sarcasm,
ambiguous references and multi-company narratives
may still produce incorrect results.

Article evaluation tests classification components
rather than the complete ingestion pipeline.

Hidden assignment test performance remains unknown.