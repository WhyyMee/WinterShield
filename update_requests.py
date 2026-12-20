#!/usr/bin/env python3
"""Deploy the WinterShield NGO request update to the existing Mumbai stack via local Docker.
Run python3 update_requests.py --check first. The default action requires confirmation.
"""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile
from urllib.error import HTTPError
from urllib.request import urlopen

STACK = "wintershield-mumbai"
REGION = "ap-south-1"
SMOKE = """from ortools import __version__
from ortools.sat.python import cp_model as cp
model = cp.CpModel()
x = model.new_int_var(0, 5, 'x')
model.add(2 * x <= 7)
model.maximize(x)
s = cp.CpSolver()
s.parameters.num_workers = 1
if s.solve(model) != cp.OPTIMAL or s.value(x) != 3:
    raise RuntimeError('OR-Tools smoke test failed')
print('OR-Tools', __version__, 'OPTIMAL', s.value(x))
"""


def load_release():
    candidates = [ Path(__file__).resolve().parent]
    for root in candidates:
        if (root/"scripts/aws_release.py").is_file():
            break
    else:
        raise RuntimeError("Run from the extracted WinterShield-Areas directory.")
    os.chdir(root)
    for file, expected in {
        "scripts/aws_release.py":"e3f88e1046f0639c30921a387e866f569dbbdfcae3a6e262e1a17cfe73ff06e1",
        "infra/aws.yaml":"7a196e3f2b8d78b7d5dd651e8d859865cf265ab110d690dfa939c8348e466fa8",
    }.items():
        if hashlib.sha256(Path(file).read_bytes()).hexdigest() != expected:
            raise RuntimeError(file+" differs from the original AWS ZIP. Review the change before updating the stack.")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("ws_release", root/"scripts/aws_release.py")
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    if (release.STACK, release.REGION) != (STACK, REGION):
        raise RuntimeError("Expected wintershield-mumbai in ap-south-1. Check WS_STACK.")
    return release


def docker_ready():
    if not shutil.which("docker"):
        return False
    try:
        return all(subprocess.run(["docker",*cmd],capture_output=True,timeout=12).returncode == 0
                   for cmd in [("info",),("buildx","version")])
    except (OSError,subprocess.TimeoutExpired):
        return False


def local(info, account, archive, tag):
    registry = account+".dkr.ecr."+REGION+".amazonaws.com"
    image = registry+"/"+info["Repository"]+":"+tag
    directory = archive.parent/"build"
    with ZipFile(archive) as z:
        z.extractall(directory)
    subprocess.run(["docker","buildx","build","--platform","linux/amd64","--provenance=false",
                    "--load","-f","infra/Dockerfile.aws","-t",image,"."],cwd=directory,check=True)
    subprocess.run(["docker","run","--rm","--platform","linux/amd64","--entrypoint","python",
                    image,"-c",SMOKE],check=True)
    # Keep the short-lived registry login out of command arguments and the user's Docker config.
    auth = archive.parent/"auth"
    auth.mkdir(mode=0o700)
    password = subprocess.run(["aws","ecr","get-login-password","--region",REGION],
                              stdout=subprocess.PIPE,check=True).stdout
    docker = ["docker","--config",str(auth)]
    subprocess.run(docker+["login","--username","AWS","--password-stdin",registry],
                   input=password,check=True)
    subprocess.run(docker+["push",image],check=True)


def verify_inbox(website):
    # Read-only. Never submit a fake request to a live coordinator.
    with urlopen(website.rstrip("/") + "/request", timeout=30) as response:
        if response.status != 200 or b"NGO request" not in response.read():
            raise RuntimeError("The public NGO form was not found after the update.")
    print("Anonymous HTTPS /request 200")
    try:
        with urlopen(website.rstrip("/") + "/v1/notifications", timeout=30):
            raise RuntimeError("Anonymous inbox access should be denied. Check authentication immediately.")
    except HTTPError as exc:
        if exc.code != 401:
            raise RuntimeError("Unexpected inbox response " + str(exc.code)) from exc
    print("Anonymous HTTPS /v1/notifications 401")
    print("NGO form", website.rstrip("/") + "/request")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Check prerequisites without writing to AWS.")
    args=parser.parse_args()
    r=load_release()
    if not shutil.which("aws"):
        raise RuntimeError("AWS CLI v2 is required.")
    account=r.aws("sts","get-caller-identity")["Account"]
    info=r.stack()
    print("Account",account,"·",REGION,"·",STACK)
    if not all(info.get(k) for k in ("Function","Repository","TableName","Website","UserPool")):
        raise RuntimeError("Expected an existing, fully deployed WinterShield stack.")
    current=info.get("ActiveDigest","")
    if not re.fullmatch("sha256:[0-9a-f]{64}",current):
        raise RuntimeError("Cannot establish the active image.")
    print("Website",info["Website"])
    print("Previous image",current)
    print("Save this rollback command: python3 scripts/aws_release.py rollback",current)
    if not docker_ready():
        raise RuntimeError("Check docker info and docker buildx version in the current shell.")
    with tempfile.TemporaryDirectory() as tmp:
        archive=Path(tmp)/"release.zip"
        r.archive(archive)
        with ZipFile(archive) as packed:
            if not {"config/teams.json","backend/wintershield/teams.py","backend/wintershield/intake.py"}.issubset(packed.namelist()) or (
                b"NGO request" not in packed.read("frontend/out/request.html")) or not any(
                b"/v1/notifications/duty" in packed.read(k) and b"/v1/plans/scenario" in packed.read(k)
                for k in packed.namelist() if k.endswith(".js")):
                raise RuntimeError("Incomplete release. Re-extract the WinterShield-Areas ZIP.")
        if args.check:
            print("Read-only preflight passed. No resources changed.")
            return
        print("Build locally and update the application image on this existing stack.")
        print("Includes area routing, NGO requests and interactive planning. Any separately deployed app customizations will be replaced.")
        print("AWS charges may apply. No user enrollment, data migration or reset.")
        if input("Type the displayed AWS account ID to proceed: ").strip()!=account:
            raise RuntimeError("Cancelled before making changes.")
        tag="areas-"+secrets.token_hex(10)
        print("ECR image tag",tag,flush=True)
        local(info,account,archive,tag)
        digest=r.aws("ecr","describe-images","--repository-name",info["Repository"],
                     "--image-ids","imageTag="+tag)["imageDetails"][0]["imageDigest"]
    if not re.fullmatch("sha256:[0-9a-f]{64}",digest):
        raise RuntimeError("ECR did not return a valid digest.")
    print("Published image",digest,flush=True)
    if r.stack()!=info or r.aws("sts","get-caller-identity")["Account"]!=account:
        raise RuntimeError("Stack or account changed during the build. Inspect the stack before deploying.")
    updated=r.deploy(digest)
    if updated.get("ActiveDigest")!=digest or updated.get("TableName")!=info["TableName"]:
        raise RuntimeError("Unexpected deployed image or table. Inspect CloudFormation.")
    if any(updated.get(k)!=info[k] for k in ("UserPool","Website","Function","Repository")):
        raise RuntimeError("Unexpected stack output change. Inspect CloudFormation.")
    r.check(updated)
    verify_inbox(updated["Website"])


if __name__=="__main__":
    try:
        main()
    except (RuntimeError, EOFError, OSError, ValueError, KeyError, IndexError,
            subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        sys.exit("Stopped. "+str(exc))
