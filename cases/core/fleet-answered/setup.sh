source "$CASE_DIR/../_base/init.sh"
hello_built
task shout STALLED shout.md branch:cs-shout
sed -i -e 's/^Status: .*/&\nAssignee:  ada/' \
    -e 's/^Kind: .*/&\nTags:      urgent, fleet-review, ase-agent-implementer:failed, ase-agent-qualifier-retry:1, ase-agent-question/' .ase/task/TASK-shout.md
