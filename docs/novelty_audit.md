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

## Search log (2026-12-06, general web search)

| Query | Kept |
|---|---|
| McCardle 1985 "Information acquisition and the adoption of new technology" | McCardle 1985 |
| Ulu Smith 2009 "Uncertainty, information acquisition, and technology adoption" | Ulu and Smith 2009 |
| Sah Stiglitz 1986 architecture of economic systems, screening projects | Sah and Stiglitz 1986 |
| Clemen Winkler 1985 value of information from dependent sources | Clemen and Winkler 1985 |
| Nitzan Paroush 1982 optimal decision rules, dichotomous choice | Nitzan and Paroush 1982 |
| Smith Winkler 2006 optimizer's curse | Smith and Winkler 2006 |
| Howard 1966 information value theory | Howard 1966 |
| Blackwell 1953 equivalent comparisons of experiments | Blackwell 1953 |
| Pauker Kassirer 1980 threshold approach | Pauker and Kassirer 1980 |
| value of imperfect information project selection screening imperfect evaluator, portfolio | Keisler 2004; Vilkkumaa et al. 2014 |
| Ladha 1992 Condorcet jury theorem, correlated votes | not cited (dependence covered by Clemen and Winkler) |
| FrugalGPT cost and performance | not cited (reference limit) |
| value of information, LLM judge calls, answer selection, when to verify | no direct precedent found |
| majority vote then arbiter on disagreement, break-even | clinical double reading only; no formal break-even found |
| noisy pairwise comparisons versus plurality, probability of correct selection | no direct precedent found |

## Search scope and limits

- Queries covered value of information, technology adoption with imperfect
  information, project screening, test thresholds, expert aggregation, dependent
  sources, correlated Condorcet voting, tournament selection, adjudication of
  disagreements and decision-theoretic use of language-model judges.
- Bibliographic data for the DOI-bearing additions were checked against
  Crossref. Keisler, Vilkkumaa et al. and Smith and Winkler were also checked.
  Sah and Stiglitz (American Economic Review 76(4), 716-727, 1986) was checked
  against the RePEc/IDEAS and EconPapers records and the NBER working paper
  (no DOI found; Crossref returned nothing for it). Raiffa and Schlaifer (Boston,
  Division of Research, Graduate School of Business Administration, Harvard
  University, 1961) was checked against several library catalogue records.
- **Reading status, update (2026-12-06, OpenAlex and publisher abstracts).** Abstracts were read for McCardle
  (thresholds for adopt, reject or gather information), Howard (value of information with consequences), Pauker and
  Kassirer (testing and test-treatment thresholds), Clemen and Winkler (dependence limits the value of information,
  including its limit below perfect information), Keisler (simulated portfolios), Smith and Winkler (optimizer's
  curse), Blackwell (comparison of experiments; for dichotomies reduces to errors of the first and second kind),
  Vilkkumaa et al. (Bayesian modelling; analytic results on which projects to re-evaluate) and, second-hand,
  Nitzan and Paroush (optimal rule is a weighted majority with log-odds weights, for known competences). The wording
  of the paper matches all of these; the Vilkkumaa sentence was corrected. Full texts remain unread for the
  paywalled ones.
- **Earlier reading status.** Read in full or in the relevant parts: Ulu and
  Smith 2009 (also confirms McCardle's adopt, reject or gather-information model
  with thresholds) and the working-paper version of Sah and Stiglitz (abstract and
  introduction: error-prone decision makers accept or reject projects; hierarchy
  versus polyarchy aggregation). Read second-hand only: Keisler 2004, Vilkkumaa et
  al. 2014 and Smith and Winkler 2006, through a student report that cites them
  (value of information in portfolio selection studied mainly by simulation, with
  analytic results for normal values and estimates; post-decision disappointment).
  Abstract level only: Pauker and Kassirer, Clemen and Winkler, Blackwell. Not
  read: Nitzan and Paroush, Howard, Raiffa and Schlaifer, McCardle in the original
  (publisher pages block automated access; the Blackwell copy sat behind a bot
  check). Read these with library access before submission.
- "Not found" means not found by these searches, not proven absent. No
  systematic database review (Scopus, Web of Science) was run: only web search
  was available. A second web sweep for break-even or threshold analyses of a
  pairwise judge against voting again found no analytic precedent.

## Close neighbours found in the second sweep (abstracts only, not cited yet)

- Ji et al., arXiv:2608.25937 (Aug 2026), "Candidate supply and answer selection
  shape the value of LLM judging in multi-agent systems": empirical replay of
  fixed candidate pools; reports that combining answer frequency with the judge's
  evaluation raises accuracy. Closest to our audit design and to the "update the
  vote with the judge" idea. No analytic condition or accuracy model in the abstract.
  Now cited in the paper; two references were dropped to make room.
- Hua et al., arXiv:2610.18583 (Oct 2026), pairwise-guided logit adjustment: adds
  pairwise comparisons between sampled reasoning paths to voting. No external judge.
- Liu et al., arXiv:2501.13007, PairJudge RM: knockout-tournament selection that
  beats majority voting empirically.
- Caragiannis, Procaccia and Shah (already cited as `caragiannis2016noisy`):
  plurality versus pairwise-consistent rules under noisy rankings.

## Third sweep: OpenAlex (2026-12-06)

OpenAlex (open index, publications since 2018) was queried with five search
strings; the first eight hits of each were screened by title and, for the
relevant ones, the abstract. It is not Scopus or Web of Science, but it is
reproducible and free. Query strings and total hits:

| Query | Hits |
|---|---|
| LLM judge pairwise comparison versus majority voting answer selection accuracy | 2560 |
| value of information imperfect evaluator language model answer selection cost of verification | 23904 |
| Copeland aggregation noisy pairwise comparisons plurality accuracy comparison | 27 |
| imperfect evaluator project selection value of information screening uncertain projects | 9276 |
| self-consistency tie-breaking judge only when votes disagree | 4136 |

Relevant results (abstracts read, full texts not):

- **Agrawal et al., arXiv:2611.38395, "Verification Beats Voting, If the Verifier Is
  Stronger".** A zero-cost disagreement gate, then one verification call, then a
  deterministic acceptance rule; compares with self-consistency and universal
  self-consistency. Read verbatim (first third of the text): the call is made only
  when the samples disagree, "verification has nothing to arbitrate" otherwise, and a
  verification call is preferred when the likelihood ratio exceeds the ratio of the
  vote's odds, the same comparison of evidence as our gate. This is the practical
  analogue of vote-first selection, and the gate condition is established. **Vote-first
  judging as a design is not new; the optimality statement and the accuracy conditions
  are what we add.** Now cited and discussed in the paper.
- **Chen, arXiv:2606.27288, "When Does Combining Language Models Help? A
  Co-Failure Ceiling".** Any policy returning one member's answer has accuracy at
  most one minus the all-wrong rate; pairwise error correlation cannot identify it.
  Read verbatim: Proposition 1 states accuracy at most one minus the all-wrong rate
  for any policy whose output is almost surely one member's answer. Matches our oracle
  headroom. Now cited in the paper.
- **Zhang et al., arXiv:2608.18795, "Decomposing Wrong-Consensus Agreement in LLM
  Self-Consistency".** Wrong answers agree as strongly as right ones; supports our
  repeated-wrong-answer parameter. Cite or mention.
- **Bhope et al., arXiv:2602.03007, VOILA.** Value-of-information selection of input
  fidelity for visual question answering. Shows value-of-information framing is already
  used for language-model cost control; not about answer selection.
- **Wang et al., ACM 2026, Order-Balanced Pairwise Judge Aggregation.** Same
  forward and reverse order averaging as our pipeline; order-flip rates.
- **Guan and Du, arXiv:2611.08640, Aspect-wise Pairwise Tournaments.** Tournament
  selection; empirical.

**Effect on the novelty verdict.** The "specific" rows (break-even for verdicts
that replace the vote; dependence bounds) found no analytic precedent in any of the
three sweeps. The vote-first design itself has an empirical precedent, which the
paper must acknowledge. The reference limit of Information Fusion means two or three
swaps are needed.

## Not doable by this assessment

Library-access reading, a Scopus or Web of Science search (needs institutional
API keys), an expert read of Propositions 5.2 to 5.4 and the choice of venue.
