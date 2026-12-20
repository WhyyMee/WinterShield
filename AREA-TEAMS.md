# WinterShield · Delhi area teams

## Existing Mumbai stack

From the extracted WinterShield-Areas folder on Ubuntu, with Docker, Buildx and your AWS CLI session ready, run these commands in order.

    python3 update_requests.py --check
    python3 setup_areas.py check
    python3 update_requests.py
    python3 setup_areas.py users
    python3 setup_areas.py brand

Save the rollback command before deployment. The update builds locally and replaces the existing application image. AWS charges may apply. The user step uses the existing Cognito pool and prompts privately for each missing account. Keep the existing coordinator login. Confirmed users with the correct role are skipped. If enrollment stops, inspect the account with wintershield_users.py check and use resume only for a user you created. Brand changes apply only to this app client. Rolling back the container does not undo account creation, branding, shifts or accepted demand.

## Receive requests

Sign in to Notifications and start an 8-hour shift. End it before signing out early. Availability is an explicit duty setting, independent of browser presence. If nobody is on duty, new requests wait. Each inbox refresh and decision selects the on-duty base with the shortest Haversine distance from the shelter, rounded to whole metres. Username breaks ties. This uses the midpoint of each area’s simulated shelters. It does not track a person or estimate driving time. Existing pending requests are included. Only the currently assigned coordinator can read the contact or decide. Other coordinator tools, including inventory, continue to operate citywide.

| Area | Login | Shelters | Volunteers |
| --- | --- | --- | --- |
| North | coordinator | S01, S06 | V01, V04 |
| East | coordinator-east | S02, S07 | V02, V05 |
| Central | coordinator-central | S03, S09 | V07, V09 |
| West | coordinator-west | S04, S08 | V03, V06 |
| South | coordinator-south | S05, S10 | V08, V11 |

V10 and V12 through V15 remain in the citywide pool. The assigned pair gets home-area tasks first in the list, after their existing claims. A team assignment does not override origin, capacity or ownership rules. Eligible tasks remain claimable across areas.

## Plan distribution

Select a shelter or filter by need. The explorer shows supply routes, open need, home team and each component of the zone score. The score is the sum of normalized contributions capped at 30 cold, 25 vulnerability, 25 unmet share, 10 wind and 10 waiting. Forecast problems keep the existing HOLD behavior. Manual scores and simulated replay remain labeled. The guided stages explain the unchanged CP-SAT objectives.

Use the stock-delay slider in the AWS workspace to withhold units from one origin in a temporary snapshot. Run simulation compares CP-SAT and FCFS using that same snapshot. It cannot be approved and does not reserve stock. Generate optimized plan uses the actual available stock. Check the quantities before approving.

## Checks after deployment

Start North and East. Submit a test through the public Request link for S02. East should see it at 2.64 km. End the East shift and refresh North. Only North should see the pending request if no other team is active. Reject the test to leave demand unchanged. Check the Cognito page in a private window and open the Ridge collection point at narrow and wide sizes. Confirm that all four labels fit. The system is a simulation. Do not enter beneficiary data.
