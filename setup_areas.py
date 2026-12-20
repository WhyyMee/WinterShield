#!/usr/bin/env python3
"""Configure the existing Mumbai stack without changing existing account passwords."""
import argparse
import json
import sys
from pathlib import Path
import wintershield_users as users

ROOT = Path(__file__).resolve().parent
TEAMS = json.loads((ROOT / "config/teams.json").read_text())
COORDINATORS = [team["username"] for team in TEAMS]
VOLUNTEERS = sorted(v for team in TEAMS for v in team["volunteers"])

def app_client(pool):
    detail = users.aws("cloudformation", "describe-stack-resource", "--stack-name", users.STACK,
                       "--logical-resource-id", "Client")["StackResourceDetail"]
    if detail["ResourceType"] != "AWS::Cognito::UserPoolClient":
        raise RuntimeError("Unexpected app client resource.")
    client = detail["PhysicalResourceId"]
    found = users.aws("cognito-idp","describe-user-pool-client","--user-pool-id",pool,
                      "--client-id",client)["UserPoolClient"]
    if found["UserPoolId"] != pool or found["ClientId"] != client:
        raise RuntimeError("App client mismatch.")
    return client

def brand(pool):
    client = app_client(pool)
    css = ROOT/"portal/cognito.css"
    logo = ROOT/"portal/wordmark.png"
    if css.stat().st_size > 3000 or logo.stat().st_size > 99000:
        raise RuntimeError("Check portal asset sizes.")
    print("Update the WinterShield classic Cognito logo and CSS only. Pool",pool)
    if input("Type BRAND to apply the portal design: ").strip() != "BRAND":
        raise RuntimeError("Cancelled before updating branding.")
    args = ("--user-pool-id",pool,"--client-id",client)
    users.aws("cognito-idp","set-ui-customization",*args,"--css",css.as_uri(),
              "--image-file","fileb://"+str(logo))
    applied = users.aws("cognito-idp","get-ui-customization",*args)["UICustomization"]
    if applied.get("ClientId")!=client or not applied.get("ImageUrl") or "#ff8a5b" not in applied.get("CSS","").lower():
        raise RuntimeError("Portal customization could not be confirmed. Inspect the Cognito app client.")
    print("Verified hosted portal logo and CSS settings.")

def accounts(pool,names,write):
    missing=[]
    for name in names:
        row=users.inspect(pool,name)
        group="coordinator" if name in COORDINATORS else "volunteer"
        if row is None:
            print(name,"missing")
            missing.append(name)
        elif row[1:3]==("CONFIRMED",[group]):
            print(name,"confirmed",group,"· unchanged")
        else:
            raise RuntimeError("Inspect "+name+" with python3 wintershield_users.py check "+name+
                               ". Use resume only for your own unfinished enrollment.")
    if write:
        for name in missing:
            print("Enroll",name,"· supply a distinct password privately.")
            if users.target()[0]!=pool:
                raise RuntimeError("Stack changed during setup.")
            users.run("create",name)
        print("All selected accounts checked.")
    else:
        print(len(missing),"missing · read-only check")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["check","users","coordinators","volunteers","brand"])
    action=p.parse_args().action
    pool,site=users.target()
    print("Website",site)
    for team in TEAMS:
        print(team["area"],team["username"],*team["shelters"],*team["volunteers"])
    if action=="brand":
        brand(pool)
    else:
        names={"coordinators":COORDINATORS,"volunteers":VOLUNTEERS}.get(action,COORDINATORS+VOLUNTEERS)
        accounts(pool,names,action!="check")

if __name__=="__main__":
    try:
        main()
    except (RuntimeError, OSError, EOFError, ValueError, KeyError, StopIteration, IndexError,
            KeyboardInterrupt, users.getpass.GetPassWarning) as exc:
        sys.exit("Stopped. "+(str(exc) or type(exc).__name__))
