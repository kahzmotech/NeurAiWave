# What the research supports

| Pattern in the app | Evidence | Main source | Reported result |
|---|---|---|---|
| Parkinson's-type motor change | Moderate | [Alfalahi 2022, 41 studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC9095860/) | Sensitivity 0.86, specificity 0.83 |
| Memory and thinking change (MCI, early Alzheimer's) | Limited: 6 studies | Same review | Sensitivity 0.85, specificity 0.82 |
| MS-type hand function and fatigue | Limited, phones only | [Lam 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC8358561), [Lam 2022](https://www.jmir.org/2022/11/e37614/PDF) | Slower key-to-key time tracked worse arm function |
| Low mood | Limited, mostly phones | [BiAffect study](https://escholarship.org/content/qt0nc3d91k/qt0nc3d91k.pdf?t=s0aulb) | More variable speed, shorter sessions, lower accuracy |
| Sudden change (stroke-like) | **Case reports only** | [Dystextia and dystypia](https://www.cambridge.org/core/product/4450DD743004AD733B80F7EDB8E4C577/core-reader), [texting as a first sign](https://mdedge.com/neurology/article/200709/stroke/perplexing-text-messages-may-be-sole-sign-stroke) | No sensitivity or specificity exists |

## What is our own judgement

The studies say *which* measurements move. They do not give weights or cut-offs
for comparing a person with their own past. The weights in `patterns.py` and the
thresholds in `analysis.py` are engineering choices, tested only on simulated
typing. They have **not been clinically validated**.

The patterns overlap heavily. Slower, less even typing appears in all of them,
and also with poor sleep, alcohol, cold hands, a sore wrist, a new keyboard or new
medicine. The app therefore shows every pattern that matches, with these
alternatives beside it.

## Finger tap test

Finger tapping is part of the standard movement examination for Parkinson's
disease (MDS-UPDRS part III). The version here is simplified, and its results
have not been checked against that examination. It is shown for comparison with
your own earlier tests only, and does not feed into the result or any alert.

## Quick typing test

A one-minute test for people who do not want to wait for a baseline. It compares
one test with other people, so it is **much less certain** than the main result,
and it never feeds into the result or any alert.

Usual ranges come from [Dhakal et al. 2018](https://www.pokristensson.com/pubs/DhakalEtAlCHI2018.pdf),
table 3: 168,960 people copying English sentences.

| Measure | Study | Range used here |
|---|---|---|
| Key hold time | mean 116 ms, SD 24 | 68 to 164 ms (2 SD) |
| Corrections | mean 6.3%, SD 4.5 | up to 15.3% (2 SD) |
| Speed | slowest tenth under 26, fastest tenth over 78 words/min | 26 to 78, shown but never flagged |

Limits of that comparison:

- The people were 24 years old on average, 68% were in the US, and 72% had taken a
  typing course. The values are not spread evenly, so 2 SD is a rough cut.
- The study reports no ranges for patients. The cut-offs are our own choice.
- In a [comparison of early Parkinson's tests](https://pmc.ncbi.nlm.nih.gov/articles/PMC6597101),
  a research typing index had 70% sensitivity and 80% specificity (39 controls and
  37 patients). Our test is simpler and has not been checked on patients at all.
