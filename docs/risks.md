# Risks to test before the demo

| Priority | Failure | Acceptance check |
| --- | --- | --- |
| Critical | Duplicate claim or replay after a lost response | Race two subjects on one task. Require one owner, one 409 with current task and no extra capacity use on retry. |
| Critical | An old approval reserves stock twice | Change one input or expire the forecast between preview and approval. Require atomic rejection and unchanged balances. |
| Critical | Held units disappear or become available early | Execute both 50-unit branches. Reconcile each origin and item after every command, including a pending return. |
| High | A large approval cannot fit one transaction | Count distinct writes after merging by key. Reject before any write above 100 actions, 4 MB aggregate or 400 KB per item. Exercise the frozen seed against these limits. Never chunk an approval. |
| High | A forecast failure looks like a low score | Hold missing or stale inputs over three hours. Require a reasoned manual priority or clearly dated replay. Test with the network disabled. |
| High | A fair-looking plan cannot be carried | Check whole-trip packing and reachability for both algorithms. Preserve reservations and expose unreachable need. Measure on identical inputs, including ties and regressions. |
| High | Local demo keys or frontend-only permissions reach production | Exclude preview authentication from Lambda. Verify scope, group, ownership and direct API denial with real Cognito tokens. |
| High | Native solver packaging or AWS access fails late | Before UI polish, smoke-test the target Linux container architecture and check account access. Record a real DynamoDB commit. Label local fallback honestly. |

The global snapshot guard intentionally favors consistency over throughput. Unrelated writes can invalidate a draft. Re-preview on conflict and avoid refreshing the forecast during the short approval window.

[AWS DynamoDB limits](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Constraints.html)
