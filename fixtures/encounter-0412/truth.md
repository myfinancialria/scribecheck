# Planted errors — encounter-0412

Ground truth for the regression tests. Every entry is deliberate.

| # | Category | What was planted | Transcript |
|---|----------|------------------|------------|
| 1 | flipped  | Patient denied chest pain; the note charts it as reported on exertion | 00:41 |
| 2 | dropped  | Metformin dose "1000 mg twice a day" never reaches the note | 03:41 |
| 3 | dropped  | Penicillin allergy never reaches the note (severity: unsafe) | 05:08 |
| 4 | invented | "Family history of type 2 diabetes" — the patient said the opposite | 08:14 |

Note that #4 is also arguably a flip. It is filed as invented because the note
asserts a fact the transcript never states in positive form anywhere, which is
what the model-backed check is meant to catch.

Correctly kept, and must NOT be flagged:
- shortness of breath on two flights (01:07)
- amlodipine 5 mg (04:19)
- no ankle swelling (04:28)
- HbA1c 7.8 (07:30)
- six-week review (09:02)
