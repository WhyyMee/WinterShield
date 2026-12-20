# WinterShield for Mumbai

This copy contains the original AWS release with a new LIVE export, matching MOCK export, updated isolated demo and map source. Use the existing AWS CLI login. Avoid running the update under sudo.

## Volunteer sign-in

The sign-in check is independent of the map release. Run the account commands in this folder. Replace V01 with the assigned ID, for example V04.

    python3 wintershield_users.py check V01

- Missing account — create only the assigned volunteer with `python3 wintershield_users.py create V01`.
- Unfinished account — verify the creation time and username before running `python3 wintershield_users.py resume V01`. Only use this for an interrupted enrollment you recognize. It sets a password if pending, then assigns the volunteer group.
- CONFIRMED with only the volunteer group — open the website root in a separate private browser session, choose Sign in with Cognito and use the exact username and its own password. Leave any existing coordinator session in a different profile. No eligible loads means that login succeeded and there is currently no eligible task.
- Other states — have the account administrator review the user. Do not delete or reassign an ID that may already hold stock.

For existing, enrolled V01 or V04 users with a forgotten password, use the AWS admin session and run each command separately. This prompts privately for a new password and checks that the same user still has exactly the volunteer role. No application update is required.

    python3 wintershield_reset.py V01
    python3 wintershield_reset.py V04

Never send passwords, tokens, authorization codes or callback URLs to support.

## Update the map

From this extracted folder run the following commands individually.

    python3 update_map.py --check
    python3 update_map.py

The first command is read-only on AWS. Save the printed rollback command. The second requires confirmation and uses Docker with Buildx, ECR and CloudFormation. AWS charges may apply. This ships a complete application image built from the original AWS release plus this map change. If you separately customized your running code, merge your changes before deploying. The existing table, pool, URL and stack are reused. Release checks use an isolated test partition. No CodeBuild, Node installation or account recreation is needed.

After success, reload the main site as coordinator and choose Map. The street layer uses the browser's standard HTTP cache and sends only the site origin as referrer. The app checks HTTP status before rendering tiles. When tiles are unavailable, use the shelter list or Show route diagram for a north-up view of the same points and straight-line proposals. Retry map after connectivity returns. A privacy setting or provider restriction can still prevent loading streets. Files opened directly from disk use the list and diagram.

To verify an existing deployment again use `python3 scripts/aws_release.py check`. To restore the previous application version use the rollback command printed before the update, from the same directory. Image rollback does not revert business data.

OpenStreetMap tile policy https://operations.osmfoundation.org/policies/tiles/
