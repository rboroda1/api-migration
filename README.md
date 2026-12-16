# Python API migration: Methods 1, 2 and 3

This research prototype studies whether symbolic assistance helps a local language model migrate obsolete Python APIs while preserving behavior. **Method 1** sends the original source, library versions, and target traceback to an Ollama model, which returns a complete replacement. **Method 2** adds deterministic traceback and AST context to the same prompt. **Method 3** uses the same context but asks the model for JSON DSL operations, which a deterministic AST transformer validates and applies. The development suite and experimental metrics are preliminary; a larger final benchmark is future work.

## Files and data flow

- `experiment.py` is the CLI and coordinates attempts: reference run → target failure → model → candidate verification → held-out tests. It saves a timestamped JSON record in `results/` even when setup or generation fails.
- `llm.py` calls Ollama's local HTTP API and collects available inference timing and token counts. `methods/level1.py` owns the baseline prompt and returns a structured result. This boundary lets later methods produce the same result type without changing execution and verification.
- `symbolic/context_extractor.py` extracts candidate call locations, argument source, imports and enclosing assignment from the innermost matching `candidate.py` traceback frame. When multiple calls share a line, it can narrow them using a uniquely matching missing attribute or unexpected keyword from the exception; otherwise it reports ambiguity. The selected and full candidate lists are recorded. `methods/level2.py` adds that context to the Method 1 prompt and records analysis time.
- `symbolic/dsl.py` validates JSON instructions independently; `symbolic/transformer.py` applies them only to a unique target call; `methods/level3.py` prompts for instructions and records them and timing.
- `executor.py` executes source and a separate test harness in a fresh Docker container. It records execution time, standard output captured by the harness, errors, and timeouts. The model receives neither test cases nor the harness.
- `verifier.py` compares JSON-compatible primitive values, lists and dictionaries recursively, with tolerances for numbers. The current benchmark harness converts NumPy arrays to lists. DataFrames, arbitrary structured outputs, NaNs, and dtype-sensitive comparisons are not yet supported.
- `benchmark/sklearn_001/source.py` contains the code to migrate; `harness.py` imports and tests the candidate inside the container; `problem.json` contains metadata, development and separate held-out inputs, tolerances, and the API-change source. This is one benchmark program representing one unique API change.
- `environments/Dockerfile` builds the two pinned Python/library environments. `tests/test_baseline.py` checks the independent components; `.gitignore` excludes generated files.

The harness is separate from model-generated source and is never included in the prompt. It runs in the same Python process as the candidate, however, so it is not tamper-proof against deliberately adversarial Python; this is a prototype for research with locally generated code. Containers use no network or host directory mounts, run as an unprivileged user, drop capabilities, and apply resource and time limits. Docker itself and the host kernel remain part of the security boundary.

## Setup

Install and start Docker and Ollama. Pull the local model:

```bash
ollama pull qwen2.5-coder:7b
ollama list
```

From this directory, build both images (building requires network access; execution does not):

```bash
docker build -f environments/Dockerfile --build-arg SKLEARN_VERSION=1.1.3 -t api-migration-sklearn:1.1.3 .
docker build -f environments/Dockerfile --build-arg SKLEARN_VERSION=1.4.2 -t api-migration-sklearn:1.4.2 .
```

The proposed NumPy 1.24.4 and SciPy 1.10.1 satisfy the published minimums for [scikit-learn 1.1.3](https://scikit-learn.org/1.1/min_dependency_table.html) and [1.4.2](https://scikit-learn.org/1.4/min_dependency_table.html); both NumPy and SciPy publish Python 3.10 support ([NumPy](https://pypi.org/project/numpy/1.24.4/), [SciPy](https://pypi.org/project/scipy/1.10.1/)). Docker build runs `pip check` to check the actual resolved installation. The specific image builds still need to be run and validated in your environment. The [scikit-learn 1.2 release notes](https://scikit-learn.org/1.4/whats_new/v1.2.html) document the `sparse` deprecation and planned 1.4 removal. No migration rule is encoded in the framework.

## Test and run

The host uses only Python standard-library modules. The harness unit test additionally uses host NumPy and skips if unavailable.

```bash
python3 -m unittest discover -s tests -v
python3 experiment.py --method level1 --problem sklearn_001
python3 experiment.py --method level2 --problem sklearn_001
python3 experiment.py --method level3 --problem sklearn_001
```

A successful run reports both execution and behavioral success for the development tests and held-out tests. The result JSON contains the source candidate, exact prompt and raw response, model settings, available token counts, execution records, and verification results. Inspect the candidate as well as the reported outputs. To choose another model or endpoint, use `--model MODEL` and `--host URL`; `--help` lists timeout, seed, temperature, and image options. An Ollama model name may be mutable; record the model digest, image digests and machine details separately for rigorous experiments. Timing includes container startup, and no standardized model warm-up has been implemented.

The old-environment reference must succeed, and the original must raise a runtime error in the target container before the model is called. A candidate must execute and match reference outputs on all provided cases. The held-out inputs are evaluated only after development cases pass and are not sent to the model. Passing finite tests is evidence on those inputs, not a proof of semantic equivalence. The runner checks the expected target error text; inspect the recorded traceback to confirm eligibility. To add a problem, create its source, harness and metadata in a new benchmark folder and adapt output serialization as needed.

## Context extraction limitations

The traceback filename must match `candidate.py`, which the current harness sets during compilation. The extractor chooses the innermost matching frame, then considers all calls whose source spans contain that line. When a line has multiple calls, the extractor can use an `AttributeError` missing attribute name or a `TypeError` unexpected keyword and callable name to select a syntactically matching call, but only when exactly one matches. It records all candidates and the evidence; otherwise it reports ambiguity. It does not use traceback column markers. Error text may originate in library code, and a syntactic match is not proof of root cause. Missing frames, invalid source or line, and lines with no call are reported explicitly and are still passed to the model. Imports are possible context, not resolved bindings; assignment and enclosing scope are syntactic ancestors, not inferred data flow. No type inference, interprocedural analysis, or library-specific rules are performed. Source columns use the AST convention of zero-based UTF-8 byte offsets.

## Method 3 DSL

Ollama receives a JSON schema and the model returns an object such as `{"operations": [{"operation": "rename_argument", "old_name": "sparse", "new_name": "sparse_output"}]}`. Operations are applied in order to the uniquely located call. `rename_function` changes a simple name or the final attribute; `rename_argument`, `remove_argument`, `add_argument`, and `replace_argument` operate on explicit keyword arguments. `reorder_arguments` uses a zero-based permutation of *all* positional arguments, e.g. `[1, 0]` swaps two. Calls with `**kwargs` cannot have keyword edits; starred positional arguments cannot be reordered. Each operation's fields and preconditions are checked. Unsupported instructions and ambiguous locations fail without falling back to full-source generation.

Values are JSON literals only: null, booleans, finite numbers, strings, lists, and objects with string keys, recursively. They become Python literal AST nodes; arbitrary Python expressions are not accepted. This intentionally excludes tuples, sets, bytes and expressions. `ast.unparse()` can change formatting and remove comments throughout the file even though only the target call's AST is modified. A reordered call can change evaluation order; the same behavioral verifier is used for all methods. The framework compiles generated code, but finite behavioral tests cannot establish equivalence. DSL and transformer failures, raw model responses and instructions are saved when available.

## Phase 4 experiments

The shared runner now supports all three methods, one problem or the five-problem development suite, and up to three model calls per method by default:

```bash
python3 experiment.py --method all --problem sklearn_001
python3 experiment.py --method all --benchmark sklearn --results-dir results/development-run
python3 aggregate.py results/development-run
```

Use `--max-attempts N` to set a common budget. Each retry starts from the original program and original traceback; it receives the previous failure category and error details, not the held-out tests. A syntactically invalid candidate, runtime failure, behavior mismatch, invalid DSL or invalid precondition can be retried. Ambiguous localization stops Method 3 because the same original location will remain ambiguous. Execution and behavioral success are tracked separately. Accepted development candidates are tested on held-out inputs once, without further repair. Individual attempts, prompts, raw model responses, DSL instructions, outputs, errors and verification are saved in each version-2 per-problem result JSON. The aggregator ignores older result formats; use a new results directory per run so repeated runs do not inflate problem counts. Runs continue after per-method failures and return a nonzero exit status when any held-out evaluation fails or is unavailable.

The five development programs cover four unique documented changes: OneHotEncoder `sparse`, AgglomerativeClustering `affinity`, Bagging `base_estimator` (two programs), and OneHotEncoder `get_feature_names`. They are not a final evaluation set. Each has multiple development and held-out cases; the output harness distinguishes sparse from dense values. Program eligibility checks that the old version executes and the target error contains the expected error text; this is still a lightweight check rather than proof of the cause.

Metrics include model calls, retries, available token counts and inference times, symbolic and transformation times, verification time, and migration time. Migration time excludes initial shared reference/target setup, includes held-out testing when performed, and includes container startup; it is not a pure inference benchmark. The runner uses no model warm-up before any method. Results may depend on load order and model caching; no digest or hardware inventory is automatically captured. AST-normalized text patch sizes and an AST node-type histogram distance are reported per candidate. Raw text and comment-count metrics are excluded from comparisons because AST unparsing removes comments and changes formatting. The histogram cannot detect name/value changes with unchanged node types and is not tree edit distance. Missing token counts are flagged and the total is null; partial input/output counts are not full totals. Radon and changes outside a target are not measured. No automatic label claims a particular API replacement is wrong: verifier failures and model errors are retained for manual categorization. Comparing finite outputs does not prove semantic equivalence.

## Final benchmark decisions

The current research set contains 24 development drafts and 30 reserved evaluation problems: ten each for NumPy, pandas, and scikit-learn. Each problem has one migratable Python source file, with separate harness, metadata, and reference repair. Problems will be constructed examples, and multiple programs may exercise the same API change; report both problem counts and unique API-change counts. Constructed examples may not reflect the complexity and distribution of real research code, and problems sharing an API change are not independent evidence of performance across distinct changes. Benchmark documentation links are for researcher provenance only and are not supplied to the model. Tests, metadata, and reference repairs are separate from the migratable source and are not provided to the model. Raw text diffs and comment counts are excluded from comparative code-change metrics; both original and migrated programs are normalized with AST unparsing before computing patch size. Historical result files may still contain raw metrics and should not be used for that comparison. The earlier 150-problem goal is future work; the current reserved set contains 30 problems.

## Final suite support (in progress)

The runner can discover final problems under `benchmark/final/<library>/<problem_id>/`, separate from the existing development problems. Each folder follows the existing `source.py`, `problem.json`, and separate `harness.py` layout. The source file alone is supplied to the migration method. Each final problem must declare `old_image` and `target_image` in its metadata; resolved image names are recorded in result configuration. Existing scikit-learn 1.1.3 → 1.4.2 development problems retain their default image names. Other version pairs must declare images or use explicit CLI overrides. Build and validate the declared images for each version pair before running.

When final problems are available, run `python3 experiment.py --suite final --benchmark numpy --method all` (or select `pandas`, `sklearn`, or `all`). An empty selection exits unsuccessfully. The final suite currently contains twenty-four constructed drafts (eight per library). Their old-version runs, intended target failures, and manually prepared reference migrations were checked on both development and held-out cases. They cover changes also represented in development examples, so they do not constitute a strictly API-change-disjoint final set. These drafts are development data rather than the reserved evaluation set. NumPy uses 1.23.5 → 1.24.4; pandas uses 1.5.3 → 2.0.3 with NumPy 1.24.4; scikit-learn uses 1.1.3 → 1.4.2. The Dockerfiles pin direct dependencies, but base image and transitive dependencies are not locked by digest; freeze those before final evaluation.

Build the additional images with `docker build -f environments/final/Dockerfile.numpy --build-arg NUMPY_VERSION=1.23.5 -t api-migration-numpy:1.23.5 .` and repeat for `1.24.4`. For pandas use `docker build -f environments/final/Dockerfile.pandas --build-arg PANDAS_VERSION=1.5.3 -t api-migration-pandas:1.5.3 .` and repeat for `2.0.3`.

## Running the current final-suite drafts

Start Docker Desktop and Ollama, make sure `qwen2.5-coder:7b` is installed, and build all images described above and in Setup. From the project root, run `python3 -m unittest discover -s tests -v`. To compare all three levels on the currently available NumPy drafts, use `python3 experiment.py --suite final --benchmark numpy --method all --results-dir results/final-numpy`. Substitute `pandas` or `sklearn` for each other library. To run all available drafts together, use `python3 experiment.py --suite final --benchmark all --method all --results-dir results/final-all`. These commands test only the current 24 drafts, not the reserved evaluation set.

To run a single level and problem, use `python3 experiment.py --suite final --problem pandas_final_005 --method level3 --results-dir results/one-case`. Substitute `level1` or `level2` for the other ablations. Inspect the output JSON for every attempt, including failures and held-out outcomes; summarize a run with `python3 aggregate.py results/final-all`. Use a new result directory per run because aggregating repeated runs counts them as separate records. Exit status 1 means at least one migration failed or was not evaluated, not necessarily that the runner malfunctioned.

The exception-based localization rule was added after inspection of the development results, including pandas final-suite drafts. Treat those drafts as development data for this choice, not an untouched final evaluation. Because Methods 2 and 3 share the extractor, both receive the changed context. Run all three methods again with fixed settings in a fresh results directory; older results from the prior localizer are not directly comparable. Report failure categories and time both across all attempts and conditional on comparable outcomes. A reduction in no-call localization failures can increase Method 3 model calls and elapsed time.

## Preparing a reserved evaluation

The `benchmark/final` folder contains development drafts, including examples used to tune the localizer; it is not an untouched evaluation set. The `benchmark/evaluation` directory contains 30 constructed reserved problems, ten per library. Their API changes overlap with development problems; they are new programs, not an API-change-disjoint set. Multiple examples may share an API change; report program counts and unique change counts. Constructed examples may not represent real research repositories.

The shared experimental runner supports `--suite evaluation` for the 30 reserved problems. Model warm-up and environment capture are opt-in for all suites; use both for a controlled experiment:

```bash
python3 experiment.py --suite evaluation --benchmark all --method all \
  --warmup --capture-environment --results-dir results/evaluation-run-01
python3 aggregate.py results/evaluation-run-01 --group-by library
python3 aggregate.py results/evaluation-run-01 --group-by difficulty
python3 aggregate.py results/evaluation-run-01 --group-by api_change_id
```

Warm-up makes one shared, fixed model call before the run and records its duration separately. Method order is deterministically rotated by problem ID; the order is recorded per result. Warm-up reduces cold-start effects but does not eliminate load, caching, temperature, or order effects; repeat runs and document hardware and other workloads. Environment capture records machine information, the local Ollama model digest when available, and Docker image IDs; it records lookup errors instead of assuming success. It also records source, harness, and metadata SHA-256 hashes. Inspect these records before using the measurements; lookup failures and mutable tags are not prevented automatically, and capturing image IDs does not itself pin images. Record the Git commit and dirty state separately, and pin base images and transitive dependencies before final evaluation.

Use `python3 benchmark_audit.py --suite evaluation --benchmark all --check-reference --output results/eligibility.json` to check that the original runs in its old image and fails with the expected error in the target image, for both splits. With `--check-reference`, it also compares the included manual reference repair to the old output on each split. These checks are finite tests, not proof of equivalence; reference repairs should be reviewed independently. Existing benchmark harnesses serialize selected outputs themselves; new problems can use `harnesses/structured.py` as their separate harness for strict NumPy arrays and pandas DataFrames/Series, including dtype, shape, labels, and non-finite values. Unsupported output types fail explicitly. This strict mode is not retroactively applied to earlier benchmarks; specify for each problem which observable properties matter. Finite tests do not prove equivalence.

Aggregation counts records, unique problem IDs, distinct documented API-change identifiers, evaluated held-out cases, and attempt-level failures; grouping is by method and the selected metadata field. Duplicate records are flagged but not removed; use a fresh result directory for every run. The current DSL remains unchanged. Failure categories are observations, not automatic proof that the DSL cannot express a migration. Treat reserved evaluation examples and held-out data as off-limits for method tuning. The example programs and reference repairs are not sent to the model, but a public repository could expose them to future model training.

## Frozen evaluation protocol

The reserved 30-problem suite is program-disjoint, but not API-change-disjoint, from the development drafts. Freeze only after checking the 30-case eligibility report, the model, the six Docker images, and these limitations. Once the implementation, DSL, prompts, and benchmark are frozen, do not tune them using evaluation results. If a change is necessary, document it as a new protocol and use a new evaluation set for confirmatory claims.

The protocol uses Qwen2.5-Coder 7B, temperature 0, seed 42, at most three LLM attempts per problem and method, a single shared warm-up, fixed host timeouts, and deterministic per-problem method rotation. Methods 2 and 3 share the localizer; Method 3 uses constrained JSON and deterministic transformations. No API documentation or held-out inputs are supplied in the prompt. Results include failures and must be reported per library and API change as well as overall. Timing includes execution-container startup and held-out verification where performed; compare all-problem results and comparable outcome groups separately.

The frozen manifest hashes runtime source and benchmark files, records the exact local model digest, each Docker image ID and installed package list, machine details, and the audited inputs. Capture requires a passing reference-repair audit for all 30 examples, with image and file hashes matching. The runner verifies the manifest and configuration, uses captured Docker image IDs, checks the Ollama model digest before and after each method, and stops on a mismatch. These checks detect, but cannot atomically prevent, a model tag changing during an in-flight call; they also do not guarantee bitwise deterministic inference or controlled machine load. A Docker image ID pins existing local image content, not a rebuild from a mutable base or transitive dependencies. To reproduce elsewhere, preserve/export the exact images and model or separately lock all build inputs. The manifest is not a replacement for a committed code snapshot; record the Git commit and changes.

After the manifest has been created, a frozen run must use a **new** results directory:

```bash
python3 experiment.py --suite evaluation --benchmark all --method all \
  --frozen-protocol protocol/frozen-v1.json --warmup --capture-environment \
  --results-dir results/frozen-v1-run-01
python3 aggregate.py results/frozen-v1-run-01
python3 aggregate.py results/frozen-v1-run-01 --group-by library
python3 aggregate.py results/frozen-v1-run-01 --group-by api_change_id
```

A nonzero exit can mean a migration failed within the budget; inspect the saved per-method records. A protocol violation stops the run and any affected record is invalid. Results and test behavior are finite evidence, not proof of semantic equivalence. The model may already have encountered these API changes during pretraining, and the public repository may expose reserved problems to future model training.
