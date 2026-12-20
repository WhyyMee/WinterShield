# WinterShield | Coordinating winter relief when plans change

A volunteer has already collected 50 blankets when a shelter calls back. It only needs 40. Who holds the extra ten, and when can another shelter rely on them?

WinterShield helps relief teams answer that question. NGOs request blankets and jackets through a public form. An on-duty coordinator reviews each request, compares allocation plans and approves pickups. Volunteers see the loads they can carry. When two people claim the same bundle, one succeeds and the other sees the updated task. If demand falls after pickup, the team can review a new destination or arrange a return. The ledger keeps those blankets in transit until someone confirms a handoff or physical receipt.

Our Delhi simulation starts with 500 blankets, 700 requested units and ten shelters. First come, first served leaves Yamuna East with none of its 55 requested blankets. Our OR-Tools CP-SAT plan proposes 39. Minimum coverage across eligible shelters rises from 0% to 70.66%. The trade-off matters. Coverage of high-priority demand falls from 77.08% to 71.25%, and estimated trip distance increases by 9.987 km. Coordinators see both results before approval.

On AWS in Mumbai, API Gateway routes requests to a FastAPI application running on Lambda. Cognito authenticates team members. DynamoDB transactions check record versions and save inventory changes, task updates and audit events together. A retry receipt prevents a duplicate donation or pickup from being counted twice.

The recorded local demonstration ends with 75 blankets available and 425 reserved. All 500 are accounted for. The public AWS health check confirmed DynamoDB access. We tested writes separately with a local emulator. This prototype uses simulated shelters, weather and demand.

[Project](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/) · [Source](https://github.com/WhyyMee/WinterShield) · [AWS health check](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/health)
