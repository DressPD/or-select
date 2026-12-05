# Novelty audit (2026-12-06)

Question: which results are new, once answer selection is stated as a decision
with a costly, imperfect evaluator?

## Mapping to the investment problem

| Investment under uncertainty | Answer selection |
|---|---|
| Projects | Answer classes (candidates grouped by final answer) |
| Success probability after a free screen | Posterior given the answer partition |
| Imperfect evaluator with a fee | Pairwise judge with accuracy `q`, price per comparison |
| Commit to a project | Return an answer |

Differences: at most one class is correct (exclusive states); the evaluator is
relative, not absolute; the free signal is formed by the alternatives
themselves; common practice aggregates verdicts by a tournament that discards
the prior.

## Result by result

| Result (manuscript) | Closest established result | Assessment |
|---|---|---|
| Prop. 5.5, vote-first is Bayes-optimal | Zero value of information once the state is known (Raiffa and Schlaifer 1961; Howard 1966) | **Not new in principle.** Application |
| Prop. 5.6, posterior-odds gate | Value of a binary test; test thresholds (Pauker and Kassirer 1980); log-odds weights (Nitzan and Paroush 1982) | **Not new in principle.** Only the prior odds `lambda^(m1-m2)` come from the collision model |
| Thm. 5.1 and Cor. 5.1, Copeland versus vote break-even | Screening by fallible evaluators (Sah and Stiglitz 1986); voting versus judging (Komiyama et al. 2025) | **Not found** in the search. Elementary calculation |
| Props. 5.1 and 5.2 | Law of total probability | Elementary extension |
| Prop. 5.3, plug-in estimate | Estimating-equation asymptotics (van der Vaart 1998) | Standard method |
| Prop. 5.4, dependent judge errors | Fréchet bounds (Nelsen 2006); dependent sources (Clemen and Winkler 1985) | Application |
| Stored-run audit | Judges as selectors (JETTS) | New data, one free-tier judge |

## Verdict

No result is a deep new theorem. The defensible contribution is: the
decision-analytic formulation of the selection step, explicit break-even
conditions for the widely used verdicts-replace-vote rule, and a paired audit.
Whether that is enough for an operations research or decision analysis outlet
is a judgement for the supervisor.

## Search scope and limits

- Queries covered value of information, technology adoption with imperfect
  information, project screening, test thresholds, expert aggregation, dependent
  sources, correlated Condorcet voting, tournament selection, adjudication of
  disagreements and decision-theoretic use of language-model judges.
- Bibliographic data for the DOI-bearing additions were checked against
  Crossref. Sah and Stiglitz (journal data) and Raiffa and Schlaifer (book) were
  not checked against Crossref.
- **Full texts of the added references were not read.** Claims about them rest
  on abstracts, search summaries and standard knowledge. Read them before
  submission.
- "Not found" means not found by these searches, not proven absent. No
  systematic database review (Scopus, Web of Science) was run.
