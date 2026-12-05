# Uplift Benchmark `elicit-gaps`: Elicitation from a Stakeholder with Gaps

As `elicit` (same request, fixture, arms, and hidden suite), but the
stakeholder (`persona-gaps.md`) has *thought through* only some of the
25 details. The others are *latent*: the persona answers them only when
asked directly or when a plan explicitly flags them as an assumption to
confirm, and it does not notice them when they are merely contained in
a plan or a sample output. This models the real user a structured
interview is meant for, in contrast to the `elicit` persona, who checks
every shown plan line against a complete specification.

-   Known: invocation, input formats, rates, categories, report line
    format, month filter, budget, error prefix.
-   Latent: title line, per-transaction rounding, missing `rates.json`,
    duplicates, refunds vs. income, sorting, zero categories, `no
    expenses`, strict budget boundary, blank lines, exit codes 2 vs. 3.
