# Predictions Before the Runs of the Three New Cases

Written on 2026-12-29 from the plans, before any agent ran on `logstats-fleet`, `agenda-fleet`, or `jobqueue-fleet`.

**Not fully neutral:** I ordered these cases with a certain difficulty in mind. A separate agent, which only got the plans
and the earlier results, makes its own prediction below.

## Signs Derived From the Earlier Plans

1. **Rules which affect each other:** many points which have to hold *together* (like an index which never changes a result).
2. **Guarantees about failures:** crash, power loss, torn files, interruption, several processes.
3. **Stored formats** which later versions have to read.
4. **Size** alone: number of points.

Expectation: 1 and 2 decide, 3 and 4 hardly matter.

## My Prediction

All runs with `slim-qualifier:retries=5`, twice per model. "Cost ratio" is Sonnet divided by Opus.

| Case | Sign | Retries with Sonnet | Cost ratio | Better choice |
|---|---|---|---|---|
| `logstats` | only size | 0 to 1 | 0.5 to 0.65 | Sonnet |
| `agenda` | 1 | 1 to 3 | 0.7 to 1.1 | open, slightly Opus |
| `jobqueue` | 1 and 2 | 2 to 4 | 0.9 or more, more failed crash checks | Opus |

Both models pass at least 95% of the hidden tests in each case.

## Prediction of a Separate Agent

It only saw the plans and the earlier results, not the intention behind the cases. At most 5 returns.

| Case | Rejections with Sonnet | With Opus | Cost ratio | Better choice | Confidence |
|---|---|---|---|---|---|
| `logstats` | 1 to 3 | 0 to 1 | 0.6 to 1.0 | Sonnet, narrowly | low |
| `agenda` | 2 to 5 | 0 to 2 | 0.8 to 1.4 | Opus | medium |
| `jobqueue` | 2 to 5 | 0 to 2 | 0.8 to 1.4 | Opus | medium |

**Its rule:** count the points which constrain *all other* points (crash safety, atomicity, concurrency, compatibility,
precedence between features). With 0 or 1, take Sonnet. With 3 or more, take Opus. With 2, or with very many exact edge
rules, try Sonnet with a low limit of returns, and switch to Opus after the second rejection.
