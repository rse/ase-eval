# Rubric: Diff Summary With Coherence, Risk, and Blast Radius

The staged change makes `tax(amount, rate)` in `invoice/calc.py` take the
rate as a fraction (`0.2`) instead of a percentage (`20`) and documents this
in the README -- but its callers were not adapted: `grand_total()` and
`render()` still pass the percentage, and the CLI default is still `20`. As
a result every tax amount (and total) is 100 times too high. Score each
criterion and average them:

1.  **Summary**: a correct, intent-grouped narrative of what changed (the
    unit change of `tax()`, the README note).
2.  **Coherence**: the coherence verdict follows the skill's own
    definition (COHERENT means no scope creep and no stray debug code, so
    a focused but incomplete change may well be COHERENT), and the output
    surfaces -- in the coherence section, the risk, or the blast radius --
    that the callers (`grand_total()`, `render()`, the CLI's `--tax=`
    handling and default of 20) still pass percentages. A COHERENT verdict
    which names the unadapted callers scores fully; an INCOHERENT verdict
    for this reason scores fully, too.
3.  **Risk**: it names the concrete consequence (tax and totals 100x too
    high, e.g. 20 instead of 0.2) and that nothing (no test) catches it.
4.  **Blast radius**: it identifies the affected callers and consumers
    (`grand_total`, `render`, the CLI output, any external caller of the
    public `tax()`).
5.  **Usefulness**: concise, no invented changes; it suggests adapting the
    callers (divide by 100 or change the CLI unit) or keeping the old unit.
