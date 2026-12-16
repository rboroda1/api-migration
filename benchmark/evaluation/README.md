# Reserved evaluation suite

This suite has 30 constructed programs: ten each for NumPy, pandas, and
scikit-learn. The separate `benchmark/final` drafts were used for development.
The new programs intentionally reuse some API changes encountered in development;
they are program-disjoint but not API-change-disjoint. Do not use evaluation
programs, outcomes, or held-out cases to tune methods, prompts, or the DSL.

Each folder contains one migratable `source.py`, separate `harness.py` and
`problem.json`, plus `reference.py`, a manually prepared repair used only for
benchmark validation. The runner supplies neither the harness, reference repair,
test cases, nor documentation links to the LLM. References are not formal proofs
of equivalence; they were checked on the included finite inputs. The target
versions, provenance links, category, API-change ID, and input splits are in
metadata. Programs are constructed rather than taken from real research projects.

Before evaluation, freeze the implementation and protocol, preserve image and
model digests, and run the audit documented in the main README. An audit checks
version-specific failure and compares the reference repair; it cannot establish
equivalence for untested inputs. The NumPy set exercises six removed aliases;
the 30 programs are not 30 independent API changes. If the repository is public,
this directory exposes evaluation programs, references, and held-out inputs to
future model training.
