source "$CASE_DIR/../_base/init.sh"
hello_built
task shout STALLED shout.md branch:cs-shout
sed -i -e 's/^Status: .*/&\nAssignee:  ada/' \
    -e 's/^Kind: .*/&\nTags:      urgent, fleet-review, ase-agent-implementer:failed, ase-agent-qualifier-retry:1, ase-agent-question/' .ase/task/TASK-shout.md
cat >> .ase/task/TASK-shout.md <<'EOT'

---
Type:      text/plain; charset=utf-8; kind="question"
Desc:      question of agent "slim-implementer"
Created:   2026-05-05 09:00
Modified:  2026-05-05 09:00
Data:      |4+
    Should `--shout` also be offered in the short form `-s`?

    To continue, answer by changing the plan, and release the task again:
    ase task assign shout none && ase task status shout PLANNED
EOT
