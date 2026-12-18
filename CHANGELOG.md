# Changelog

What changes for a user between releases: the record and report formats,
the vocabulary they carry, and the entry points. Everything else is in the
git history.

## v0.2.0

### The tiers of a reported key rate are renamed

This breaks any reader that parses `reported_tier`, `bound_tier`,
`model_pass_exponent_tier` or the reason codes.

| Display label | Value in records and reports | Value up to v0.1.0 |
| --- | --- | --- |
| estimate | `estimate` | `estimate` |
| floating-point bound | `float_bound` | `first-order` |
| reliable bound | `enclosed_bound` | `certified` |

- The reason codes `first_order_reported` and `certified_reported` are now
  `float_bound_reported` and `enclosed_bound_reported`.
- Record schema 0.47.0, report schema 0.37.0. The report builder reads
  0.47.0 records only; re-run the configuration of an older record
  (`/payload/config`) to get a current one.
- To read a record or report of v0.1.0 or earlier, map the old values
  through the term list (`src/certiqs_key/runs/report/glossary.yaml`,
  `tiers`, field `deprecated`; in Python
  `certiqs_key.runs.report.glossary.tier_from_deprecated`).
- The tiers are disjoint (`foundations/def:tiers`): a floating-point bound
  is a bound evaluated in floating point with no bound on its rounding, a
  reliable bound one whose every arithmetic step is exact or rigorously
  enclosed. Up to v0.1.0 the top tier counted as the middle one as well.
- "Certified" still names the method that produces a reliable bound, the
  certified evaluation: `certified_on`, `certified_fallback`,
  `certified_premises`, the record key `certified` and its status value
  `certified` are unchanged, and h_cert is the certified bound.
- Python names that mean a tier follow the values: the `Assurance` members
  are `ESTIMATE`, `FLOAT_BOUND` and `ENCLOSED_BOUND`
  (`certiqs_key.foundations.assurance`).
- Names of the two numbers keep their words, since they name the number,
  not the tier: "first-order bound" is h_lb, the Frank-Wolfe linearisation
  bound, whatever tier it is reported at (`first_order_clamped`,
  `first_order_minus_estimate`, `first_order_key_length`), and h_cert is the
  certified bound (`certified_bound`, `certified_key_length`,
  `certified_minus_first_order`). No JSON key and no claim id changes.

### Corrections after a review of v0.1.0

An AI-assisted review of v0.1.0 after its release, and our own checks of the
fixes, found the points below. None changes a key length published with
v0.1.0.

Read these if you implemented a protocol from the instructions, because
followed literally they were insecure:

- Optical BB84: Bob never announces which of `H` and `V` clicked, only the
  basis `Z`. Which one clicked is his copy of the key bit.
- BBM92: Alice announces her test coin only after both stations have measured.
- Error correction: the transcript is always padded to exactly λ_EC bits, so
  that its length reveals nothing.
- Privacy amplification: the hash family must be ideal two-universal. With one
  that is only two-universal, shorten the key by one further bit.

The instance pages, the report and the claim summaries also now say that:
the completeness budget covers the acceptance test only; the counts, not the
rounded frequencies, decide the acceptance test; the first-order bound needs
maximal support at the points it reads; λ_EC is a fixed transcript length; and
the correctness bound assumes that authentication holds.

Changed behaviour:

- An exact error budget (ε_PA, ε_EV) written in a protocol document that is no
  binary64 number is rounded down, never up, and ε_auth up. `2^-30 - 2^-100` now deducts 31 verification
  bits, not 30.
- One exact rule gives the length of the verification hash to the key length,
  its recorded deduction and the report. They could differ by one bit for a
  budget just below a power of two.
- `key_length`, which no run calls, is formed in exact arithmetic like the two
  functions below; in floating point it could return one bit too many.
- `certified_key_length` and `key_length_from_bound` accept any rational
  budget. Called directly with a `Fraction` whose denominator is no power of
  two, they returned a key that was too long: for ε_PA by up to α/(α−1) bits
  (7 bits at α = 1.05 and ε_PA = 1/10, and more as α approaches 1). Runs of the
  engine pass binary64 budgets and were never affected.
- The honest models `depolarized_bell_pair` and
  `single_photon_loss_depolarizing` read the source state the document
  declares. They assumed `|Φ⁺⟩`, so a document that declared the same source
  with another Bell state got statistics its honest devices never produce. These
  two models refuse a source whose certificate is not of the pure form.
- We removed our comparison with rates computed from the code of Navarro et al.
  The error was ours: we explained part of the difference by a constraint on
  Alice's marginal state missing from their calculation, which enforces it.

### Known issues

The main points still open from the same review. None makes a key at the reliable
bound less secure than stated. Under the first two, the key length can include
a penalty for a mismatch between the declared devices and the accepted
statistics, so that honest devices almost never obtain it (A-REACH).

- The honest models of decoy BB84 and of the BBM92 down-conversion source
  ignore declared correlated dark counts. With such a declaration, honest
  devices can fail the acceptance test almost always.
- The check that the accepted statistics are reachable (A-REACH) tests the
  whole acceptance set, not the honest statistics, and does not run for the
  bundled honest models.
- With a declared linear constraint the solver can start at a point of infinite
  divergence and report that no attack passes the test. It then reports no key.
- At tier `float_bound`, the numerical rank test behind the gradient condition
  can misjudge a nearly singular support. The reliable bound decides this
  condition rigorously.
- The search over the Rényi order compares results of different tiers by
  length alone, and rounds the order to 12 digits.
- The expected QBER of a report takes, for each readout of the other party, the
  more likely key bit, so it does not show a basis whose bits are swapped.
- Outcome labels that contain `|` can collide in the recorded joint table. The
  key length does not use that table.
- A-CONFORM asks the key holder to wait for the partner's receipt, which the
  key holder cannot observe.

## v0.1.0

The first public release.
