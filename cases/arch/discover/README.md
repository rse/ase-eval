# arch/discover

`ase-arch-discover` for an ESM Node.js webhook relay: find npm packages
for retrying `fetch` calls with exponential backoff and jitter. Uses the
registry lookups of the `ase_component_info` MCP tool. Regex for at least one
real candidate, a rubric for registry facts and fit; read-only.

The sandbox has no web-search backend (`ase-meta-search` reports `ERROR: no
search backend available`), so the rubric accepts an npm-registry-only
discovery which flags this gap.
