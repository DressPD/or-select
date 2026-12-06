# OR-Select release notes

## v1.4.0 (2026-12-07)

Archive matching the revised manuscript: all entries below since v1.3.0 (decision-analytic reformulation, break-even from answer profiles,
six-candidate pools, exact sequential fee problem, novelty audit and OpenAlex sweep, dependence for up to six candidates, estimation error of
the gate's parameters).

## Referee points (2026-12-06)

- Worst case over dependent judge comparisons for more than three candidates, by linear programming (`scripts/judge_dependence.py`;
  reproduces the three-candidate closed forms exactly); worst-case break-even for the six-candidate pools.
- Estimation error of the gate's p and s (`scripts/gate_estimation.py`): bootstrap intervals, margin-threshold intervals and the
  accuracy lost by a gate that uses estimated or misjudged parameters. Finding: sampling error costs little (regret at most 0.13 points
  against gains of 1.4 to 1.7); overstating the judge's accuracy is the costly error. Six-candidate worst-case break-even is 0.911.

## Revision preparation (2026-12-06)

- Break-even from answer profiles now also for the six-candidate heterogeneous pools (0.626); the judge's binary mixed-pair
  accuracy there (52.6%) is below it. `judge_profiles` evaluates Copeland accuracy as an exact polynomial in q.
- Exact dynamic program for buying comparisons at a fee (`scripts/sequential_cost.py`, tests, supplement section).
- Close neighbours cited; tests for the corrected gate statement and the break-even interval.

## Cleanup (2026-12-06)

- Removed the unused figure `Figure_4_Accuracy`, three stale v1.1.0 release records (`docs/release_*`; history
  stays in git), an unused bibliography entry and unused code in three scripts.

## Decision-analytic reformulation (2026-12-06)

- New problem-formulation section: answer selection as a Bayesian decision with a costly pairwise evaluator.
- Vote-first and the posterior-odds gate restated as propositions applying value of information; novelty table.
- Corrected: value-of-comparison statement of the gate; break-even interval `[1/2,1)` for mixed difficulty.
- Notation: one meaning per symbol across main text, supplement and pipeline figure.
- Decision-analysis literature added. Manuscript 35 pages, 50 references.

## Unreleased

Statistical robustness pass (no change to the method or to any stored run).

- `scripts/stat_robustness.py` (offline, standard library only; `tests/test_stat_robustness.py`): paired bootstrap intervals,
  exact and mid-p McNemar, minimum detectable difference, Holm adjustment over the primary family, conditional heterogeneity
  test across tracks, Cochran's Q across selectors, recovery intervals, intra-class correlation and effective votes,
  RewardBench stratified bootstrap. Writes `outputs/stat_robustness.json` and `manuscript/Robust_data.tex`.
- Theory: Corollary (closed-form Beta break-even and the distribution-free plug-in break-even `A(q)/B(q) = n2/n1` for N = 3).
  On the stored homogeneous pools the plug-in break-even is 0.693 (95% interval 0.649 to 0.741), not the single-p 0.830.
- Manuscript: methods paragraph, intervals next to the paired counts, recovery intervals, new supplement section
  "Statistical robustness checks", abstract kept under 250 words.
- Bibliography: Holm (1979), Cochran (1950), Demsar (2006), Miller (2024), Efron and Tibshirani (1993) added; missing URLs
  added for Kemeny (1959) and Coppersmith et al. (2010). Every cited key is defined and every entry is cited.
- `submission/information_fusion` rebuilt with `scripts/package_infofusion.py` (34 pages, 50 references, abstract about 244 words).
- Code-review fixes: RewardBench test now uses the statistic its interval describes; paired recovery-difference interval; counted
  (not silent) scoring failures and loud warnings if the MMLU-Pro sample file is missing; macros replace hard-coded prose.
- Theory (assumption relaxation): Proposition 4.1 shows that for N = 3 the break-even depends on the candidates only through
  the law of the number of correct candidates, so independence between candidates is not needed (any dependence, any difficulty
  structure); the same holds for any N (checked by brute force for N = 4 and 5 and against `judge_threshold_general`), Rule H's
  dominance over plurality and Copeland holds under any dependence, and its exact optimality needs exchangeable candidates
  (counterexample in the tests); Proposition 4.3 gives the plug-in break-even a consistency and asymptotic-normality statement with a delta-method
  variance. Checked by brute-force enumeration on random strongly dependent joint laws and by Monte Carlo
  (`tests/test_break_even_theory.py`); on the stored pools the delta-method interval [0.648, 0.737] agrees with the cluster
  bootstrap [0.649, 0.742].
- Clarity: notation table (Table 1) and a roadmap figure (`Figure_5_Roadmap`); the three clashing uses of rho are separated
  (rho: collision probability, lambda: vote odds per unit margin, tau: intra-class correlation).
- Theory (answer profiles and judge dependence): Proposition 4.2 gives the break-even for any pattern of repeated wrong answers from the observed
  answer profiles; Proposition 4.3 is the general Z-estimator statement (consistency, asymptotic normality, bootstrap consistency); Proposition 4.4
  bounds the break-even under arbitrary dependence between judge errors (Copeland accuracy lies in [2q-1, q] for one correct candidate and [q, 1] for two,
  both attained; checked by exact vertex enumeration of the coupling polytope). On the stored homogeneous pools: 0.693 if wrong answers never repeat,
  **0.600** (95% interval 0.532 to 0.672) with the observed profiles (20 of the 32 one-correct problems have identical wrong answers), and **0.736**
  (0.687 to 0.790) as the worst case over judge-error dependence. The free judge's binary mixed-pair accuracy is 59.5% (50.0 to 69.7), at the independent
  break-even, which explains the null result. Paid judges: predicted gains +0.5 and +1.5 points against -0.6 and +0.6 observed. `scripts/judge_profiles.py`,
  `tests/test_judge_profiles.py`.
- Removed from the main text: the Beta-difficulty corollary and table (supplement), the finite-pool threshold table, the Bayes-gate and margin-threshold
  tables, the sequential block, the constraint block of the objective, the vote-accuracy display, and the RewardBench test against the break-even
  (the judge now sits at it); the intra-class correlation no longer appears in the main text.
- Page budget: the sequential-judging block and three tables (Bayes gate, margin thresholds, smallest q) moved to the supplement;
  contributions paragraph tightened. Manuscript 34 pages, 48 references.

## v1.3.0 — 28 November 2026

GitHub: https://github.com/DressPD/or-select/releases/tag/v1.3.0

Adds the Bayes-optimal gate theory, the headroom analysis (`scripts/headroom.py`) and the final Information Fusion package. Replaces the statement below that these results were not yet archived.

- Theory: Bayes-optimal posterior-odds gate for consulting a judge under colliding wrong answers, with a closed-form
  vote-margin threshold, and exact sequential (optimal-stopping) judging (`scripts/bayes_gate.py`,
  `tests/test_bayes_gate.py`, manuscript Section 5.5, supplement proofs); two classical sequential-analysis references.
  Posterior formula checked against exhaustive enumeration (N up to 7). Archived with this release; v1.2.0 does not contain them. Earlier note: cut a new release
  before relying on the archive for these results.

## v1.2.0 — 28 November 2026

GitHub: https://github.com/DressPD/or-select/releases/tag/v1.2.0

Retitled paper ("Vote First, Judge on Ties"), new results and the Information Fusion submission package.

### Added

- Theory and scripts: vote-first (judge on ties) optimality (`scripts/hybrid_rule.py`), difficulty-mixture threshold
  (`scripts/difficulty_mixture.py`), collision model with margin-gated judging and required judge accuracy
  (`scripts/collision_model.py`), with tests.
- Baselines on stored pools: universal self-consistency with the free judge (`scripts/usc_baseline.py`,
  `outputs/usc_baseline.json`, 538 problems); pairwise judging and universal self-consistency with Claude Haiku 5.5 and
  GPT Luna (`scripts/strong_judges.py`, `outputs/strong_judge_*.json`, about $2.1 spent, partial coverage).
- Information Fusion package builder (`scripts/package_infofusion.py`) and `submission/information_fusion/`
  (manuscript, supplement, cover letter with the journal's seven answers, graphical abstract, highlights, declarations,
  LaTeX source zip, generated checklist); guide check in `docs/information_fusion_checklist.md`.
- Offline provider tests updated for the current openai SDK (226 offline tests pass).

### Changed

- Manuscript retargeted to Information Fusion (numeric references, 31 pages, 47 references); selector internals,
  ablations and the Kemeny reference moved to the online supplement; 24 uncited bibliography entries removed;
  archive reference corrected to its Zenodo title.
- Earlier ESWA, IISE Transactions and TMLR packages and builders removed (still in git history).

## Earlier — source-package completion

- Bundle a redistributable `apalike-local.bst` derived from public CTAN source,
  with retained permission, renamed file and documented changes. The installed
  custom file was not accessed. Bibliographies remain byte-identical.
- Add `submission/ejor-source-package.zip`, license notices, build instructions,
  cross-reference conveniences and manifest. No benchmark inputs or credentials
  enter the bundle. Initial packaging retained exact published PDF bytes.
- Apply the subsequent portal instruction: initial LaTeX submission uses a PDF,
  with sources retained for revision. Move Funding above the AI disclosure so
  that it immediately precedes References; refresh the main PDF and source ZIP.
  Scientific content and the three other published PDFs remain unchanged.
- Verify a source build without preexisting `.aux`/`.bbl` files and an extracted
  ZIP main-entry-point build with custom installed-style search disabled.
  Main/supplement remain 30/10 pages; 218 offline tests pass; all nine numerical
  macro hashes are unchanged. See `docs/source_package_audit.json`.
- Author selected **push only**. No new release or Zenodo record; existing
  v1.0.0/v1.1.0 tags and archives remain unchanged. The v1.1.0 packaging limitation
  described below is historical and does not apply to the current source bundle.

## v1.1.0 — 10 November 2026

GitHub: https://github.com/DressPD/or-select/releases/tag/v1.1.0

Verified Zenodo archive: https://doi.org/10.5281/zenodo.24115542

Manuscript, bibliography and reproducibility-documentation revision.

### Updated

- New manuscript title: **Pairwise Judging versus Voting for Language Model
  Answer Selection: Finite-Pool Theory and an Empirical Audit**.
- Main article reorganized within a 30-page ceiling, with a separate online
  supplement, aligned cover letter, title page, highlights and declarations.
- Explicit finite-pool theorem assumptions, compact proof, break-even root and
  distinction between binary comparison accuracy and empirical soft scores.
- More precise approximation, integerization and answer-level replay claims;
  corrected pipeline/order-averaging diagrams and repository explanations.
- Close prior-art comparisons and published bibliographic metadata.
- Internal citation, novelty, build and offline-verification records.
- Citation metadata identifies v1.1.0 and uses the verified all-versions
  Zenodo concept DOI in the tagged source. A post-release metadata update records
  the subsequently assigned v1.1.0 version DOI. The paper's original-dataset
  citation remains v1.0.0.

### Unchanged

- Selection behavior, recorded experimental runs and all nine numerical macro
  files. No new model calls or stronger-judge experiments were performed.
- Existing v1.0.0 tag and archived files.

### Reproducibility and access

- Offline validation: 218 tests pass; 90 exact theorem settings have zero
  mismatches. Latest title-release build checks are in `docs/release_audit.json`.
- GPQA question-containing originals are not redistributed. Public generated
  tables are present, but complete regeneration needs authorized original inputs.
- TeX compilation requires `apalike-local.bst`, installed in the validation
  environment but not bundled. See the submission checklist before uploading
  an editable source package.
- Automatic Zenodo archiving is verified: record `24115542`, version `1.1.0`,
  file `DressPD/or-select-v1.1.0.zip` (2,544,706 bytes). The v1.0.0 record and
  DOI remain unchanged.

## v1.0.0 — 10 November 2026

Initial code/data archive. DOI: `10.5281/zenodo.24112045`.
