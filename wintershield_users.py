#!/usr/bin/env python3
"""Inspect or finish an interrupted WinterShield Cognito enrollment in Mumbai.
Uses the current AWS CLI session. No redeployment or application data changes.
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import warnings

REGION = "ap-south-1"
STACK = "wintershield-mumbai"


class Failure(RuntimeError):
    def __init__(self, operation, code):
        self.code = code
        hint = {
            "AccessDeniedException": "Check the deploying identity's permission for this operation on the stack user pool.",
            "AccessDenied": "Check the deploying identity's permission for this operation.",
            "InvalidPasswordException": "Choose a new password that meets the pool policy.",
            "ExpiredTokenException": "Renew your AWS CLI login.",
            "UsernameExistsException": "Run check on this username before taking further action.",
            "FileInputError": "The AWS CLI could not read its private input file. Check the AWS CLI installation.",
            "CLIError": "Check aws --version and your CLI sign-in. Raw output suppressed for privacy.",
        }.get(code, "Inspect this operation in AWS. No account was deleted.")
        super().__init__(f"{operation} failed ({code}). {hint}")


def aws(service, operation, *args):
    cmd = ["aws", "--region", REGION, "--output", "json", service, operation, *args]
    env = dict(os.environ, AWS_PAGER="", AWS_CLI_AUTO_PROMPT="off")
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode:
        match = re.search(r"\(([A-Za-z0-9_.-]+)\) when calling", result.stderr)
        code = match[1] if match else "CLIError"
        if not match and ("paramfile" in result.stderr or "file://" in result.stderr):
            code = "FileInputError"
        raise Failure(operation, code)
    return json.loads(result.stdout or "{}")


def target():
    row = aws("cloudformation", "describe-stacks", "--stack-name", STACK)["Stacks"][0]
    if (not row.get("Description", "").startswith("WinterShield Delhi relief - ")
            or row["StackStatus"] not in ("CREATE_COMPLETE", "UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE")):
        raise RuntimeError("Verify the WinterShield stack and its status first.")
    outputs = {x["OutputKey"]: x["OutputValue"] for x in row["Outputs"]}
    pool = outputs["UserPool"]
    if not pool.startswith(REGION + "_") or not outputs.get("Function"):
        raise RuntimeError("Expected the deployed WinterShield Mumbai user pool.")
    print("Stack", STACK, "account ending", row["StackId"].split(":")[4][-4:], "pool", pool)
    return pool, outputs["Website"]


def inspect(pool, name):
    args = ("--user-pool-id", pool, "--username", name)
    try:
        user = aws("cognito-idp", "admin-get-user", *args)
    except Failure as exc:
        if exc.code == "UserNotFoundException":
            return None
        raise
    if user["Username"] != name or not user["Enabled"]:
        raise RuntimeError("Username mismatch or disabled account. Inspect Cognito manually.")
    sub = next(x["Value"] for x in user["UserAttributes"] if x["Name"] == "sub")
    groups = aws("cognito-idp", "admin-list-groups-for-user", *args)["Groups"]
    return sub, user["UserStatus"], sorted(x["GroupName"] for x in groups), user["UserCreateDate"]


def password():
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        secret = getpass.getpass("New private password (hidden): ")
        if not (14 <= len(secret) <= 128 and secret.isascii() and secret.isprintable()
                and " " not in secret and all(re.search(p, secret) for p in
                ("[A-Z]", "[a-z]", "[0-9]", "[^a-zA-Z0-9]"))):
            raise RuntimeError("Use 14–128 printable ASCII characters with uppercase, lowercase, digit and symbol. No spaces.")
        if secret != getpass.getpass("Repeat password: "):
            raise RuntimeError("Passwords differ.")
    return secret


def set_password(args, secret):
    # Do not put secrets in command arguments, logs or shell history. Use a
    # private regular file because some CLI installations cannot read a piped /dev/stdin.
    ram = "/dev/shm" if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK) else None
    with tempfile.TemporaryDirectory(dir=ram) as directory:
        path = Path(directory) / "value"
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600), "w") as f:
            f.write(secret)
        aws("cognito-idp", "admin-set-user-password", *args, "--permanent", "--password", path.as_uri())


def verify(pool, name, sub, group_list):
    for delay in (0, 1, 2, 3):
        if delay:
            time.sleep(delay)
        current = inspect(pool, name)
        if current and current[0] != sub:
            raise RuntimeError("Account identity changed. Inspect Cognito.")
        if current and current[1:3] == ("CONFIRMED", group_list):
            return
    raise RuntimeError("Could not verify account status or groups. Run check before retrying.")


def run(action, name):
    if not re.fullmatch(r"coordinator(?:-[a-z0-9]{1,16})?|V(?:0[1-9]|1[0-5])", name):
        raise RuntimeError("Choose coordinator, coordinator-<suffix> or V01 to V15.")
    role = "coordinator" if name.startswith("coordinator") else "volunteer"
    pool, site = target()
    args = ("--user-pool-id", pool, "--username", name)
    old = inspect(pool, name)
    if old is None:
        print(name, "does not exist.")
    else:
        print(name, old[1], "groups", old[2], "created", old[3])
    if action == "check":
        return
    if old and old[1:3] == ("CONFIRMED", [role]):
        print("Already enrolled. No changes.", site)
        return
    if action == "create":
        if old:
            raise RuntimeError("User already exists. No changes. Inspect before using resume.")
    elif not old:
        raise RuntimeError("No user found. Use create for a new account.")
    elif old[2] or old[1] not in ("FORCE_CHANGE_PASSWORD", "CONFIRMED"):
        raise RuntimeError("Unexpected state or group. No changes. Inspect this account in Cognito.")
    if not sys.stdin.isatty():
        raise RuntimeError("Run interactively in a terminal.")
    needs_password = not old or old[1] == "FORCE_CHANGE_PASSWORD"
    if old:
        print("Continue only if this is the unfinished user you created. Check its creation time.")
    print("Will", "set a permanent password and" if needs_password else "keep the confirmed password and",
          "assign the", role, "group.")
    if input("Type the exact username to continue: ") != name:
        raise RuntimeError("Cancelled before changing Cognito.")
    secret = password() if needs_password else None
    if inspect(pool, name) != old:
        raise RuntimeError("Account changed. Run check again.")
    if not old:
        created = aws("cognito-idp", "admin-create-user", *args, "--message-action", "SUPPRESS")["User"]
        sub = next(x["Value"] for x in created["Attributes"] if x["Name"] == "sub")
        new = inspect(pool, name)
        if not new or new[:3] != (sub, "FORCE_CHANGE_PASSWORD", []):
            raise RuntimeError("Check the newly created account in Cognito before continuing.")
    else:
        sub = old[0]
    if needs_password:
        set_password(args, secret)
        del secret
    verify(pool, name, sub, [])
    aws("cognito-idp", "admin-add-user-to-group", *args, "--group-name", role)
    verify(pool, name, sub, [role])
    print("Verified", name, "CONFIRMED", "group", role)
    print("Sign in with Cognito at", site)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "resume", "create"])
    parser.add_argument("username")
    opts = parser.parse_args()
    try:
        run(opts.action, opts.username)
    except (RuntimeError, OSError, EOFError, ValueError, KeyError, StopIteration, IndexError,
            KeyboardInterrupt, getpass.GetPassWarning) as err:
        sys.exit("Stopped. " + (str(err) or type(err).__name__))
