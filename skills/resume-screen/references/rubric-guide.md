# Rubric guide

```json
{
  "role": "Backend Developer",
  "must_have": [{"skill": "Python", "synonyms": ["django", "fastapi"]}],
  "nice_to_have": [{"skill": "Docker", "synonyms": ["containers"]}],
  "min_years": 3,
  "locations": ["Dhaka", "Remote"],
  "weights": {"must_have": 60, "nice_to_have": 20, "years": 15, "location": 5}
}
```

- `must_have` / `nice_to_have`: a string or `{"skill", "synonyms"}`. Matching is
  case-insensitive on whole words, so `C` does not match `CSS`, and `C++`, `C#`, `.NET` work.
- Add synonyms generously: frameworks imply languages (Django -> Python), tools imply skills.
- `min_years`: total months covered by date ranges (Jan 2020 - Present, 03/2019 - 12/2020,
  2018 - 2020, 2021-05 - 2023-01). Overlapping jobs count once. A year-only range covers
  January to December. CVs without dates get 0 years and a "to verify" note, not a penalty decision.
- `locations`: any listed word found counts as a match. Leave empty if location does not matter.
- `weights` add to 100. Score = must-have share x 60 + nice share x 20 + min(1, years/min) x 15
  + location x 5.

## Writing good must-haves

- Only what is needed on day one and can be shown on a CV.
- Not proxies: "top university", "no gaps" and "native speaker" screen out people, not skills.
- Keep 3-6. Everything else is nice-to-have or something to test in interview.
