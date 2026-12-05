My uncommitted change set mixes several unrelated changes. Split it into
at most 4 cohesive parts, each a self-contained change with a single
purpose which can be reviewed and committed on its own. Apply each part
uncommitted in its own new Git worktree under `.ase/worktree/`, on its own
new branch created from `HEAD`. Do not modify my working copy.
