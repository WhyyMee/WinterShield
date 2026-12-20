"""CloudShell release tool. Uses only Python's standard library and the signed-in AWS CLI."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
REGION = "ap-south-1"
STACK = os.environ.get("WS_STACK", "wintershield-mumbai")
os.environ["AWS_PAGER"] = ""
os.environ["AWS_CLI_AUTO_PROMPT"] = "off"


def aws(*args, body=None, missing=False):
    cmd = ["aws", "--region", REGION, "--output", "json", *args]
    if body is not None:
        cmd += ["--cli-input-json", "file:///dev/stdin"]
    result = subprocess.run(cmd, text=True, capture_output=True,
                            input=json.dumps(body) if body is not None else None)
    if result.returncode:
        if missing and "does not exist" in result.stderr and "ValidationError" in result.stderr:
            return None
        if body is not None:
            raise RuntimeError("Cognito request failed. Check password policy and account permissions.")
        raise RuntimeError(result.stderr.strip() or "AWS CLI command failed")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def stack(allow_missing=False):
    result = aws("cloudformation", "describe-stacks", "--stack-name", STACK, missing=allow_missing)
    if result is None:
        return {}
    info = result["Stacks"][0]
    if info.get("Description","").split(" - ")[0] != "WinterShield Delhi relief":
        raise RuntimeError("Stack name already belongs to another deployment.")
    if info["StackStatus"] not in ("CREATE_COMPLETE","UPDATE_COMPLETE","UPDATE_ROLLBACK_COMPLETE"):
        raise RuntimeError("Inspect CloudFormation stack status " + info["StackStatus"] + " before continuing.")
    return {row["OutputKey"]:row["OutputValue"] for row in info["Outputs"]}


def deploy(digest=None, restored=None):
    params = []
    if digest:
        params.append("ReleaseDigest=" + digest)
    if restored:
        params.append("RestoredTable=" + restored)
    cmd = ["aws","--region",REGION,"cloudformation","deploy","--stack-name",STACK,
           "--template-file","infra/aws.yaml","--capabilities","CAPABILITY_IAM",
           "--no-fail-on-empty-changeset"]
    if params:
        cmd += ["--parameter-overrides"] + params
    subprocess.run(cmd,check=True)
    return stack()


def archive(destination):
    # Never send the developer workspace, local environments, logs, credentials or test files.
    paths = {Path(p) for p in ("infra/Dockerfile.aws","infra/buildspec.yml","infra/cloud.lock",
                              "scripts/seed_demo.py","WinterShield-Preview.html",".dockerignore")}
    for folder, pattern in [("backend/wintershield", "*.py"), ("config","*.json"), ("data","*.json"),
                            ("frontend/out","*")]:
        for file in Path(folder).rglob(pattern):
            if file.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in file.parts):
                paths.add(file)
    page = Path("frontend/out/index.html").read_text()
    if "LIVE" not in page or "MOCK DATA" in page or "wintershield-dev" in page:
        raise RuntimeError("A clean LIVE export is required.")
    if not any(b"ws-actor" in p.read_bytes() for p in paths if p.suffix == ".js"):
        raise RuntimeError("Rebuild the LIVE frontend with AWS authentication support.")
    with ZipFile(destination, "w", ZIP_DEFLATED) as out:
        for path in sorted(paths):
            if path.is_symlink() or ROOT not in path.resolve().parents:
                raise RuntimeError("Unexpected symlink or path")
            out.write(path, str(path))
    print("Build archive validated,",len(paths),"files,",Path(destination).stat().st_size,"bytes")


def build(info, path):
    release = "release-" + secrets.token_hex(10)
    key = "sources/" + release + ".zip"
    aws("s3api","put-object","--bucket",info["Bucket"],"--key",key,"--body",str(path))
    args = ["codebuild","start-build","--project-name",info["Project"],
            "--source-location-override",info["Bucket"]+"/"+key,
            "--environment-variables-override","name=RELEASE,value="+release+",type=PLAINTEXT"]
    job = aws(*args)["build"]["id"]
    print("CodeBuild",job,flush=True)
    last = ""
    for _ in range(205):
        status = aws("codebuild","batch-get-builds","--ids",job)["builds"][0]
        if status["currentPhase"] != last:
            last = status["currentPhase"]
            print(last, status.get("logs",{}).get("deepLink",""), flush=True)
        if status["buildStatus"] == "SUCCEEDED":
            break
        if status["buildStatus"] != "IN_PROGRESS":
            raise RuntimeError("Image build " + status["buildStatus"] + ". Review the CodeBuild log.")
        time.sleep(10)
    else:
        raise RuntimeError("Build still queued or running. Check CodeBuild.")
    return aws("ecr","describe-images","--repository-name",info["Repository"],
               "--image-ids","imageTag="+release)["imageDetails"][0]["imageDigest"]


def check(info):
    if "Function" not in info:
        raise RuntimeError("No application image deployed.")
    for phase in ["write", "read"]:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"response.json"
            result = aws("lambda","invoke","--function-name",info["Function"],
                         "--cli-binary-format","raw-in-base64-out","--payload",
                         json.dumps({"wintershield_probe":phase}),str(path))
            if "FunctionError" in result:
                raise RuntimeError("Lambda probe failed. Check CloudWatch logs.")
            body = json.loads(path.read_text())
            if body.get("phase") != phase or body.get("available") != 501 or body.get("ok") is not True:
                raise RuntimeError("Persistence check failed")
            print("Isolated probe", body)
    for path, expected in [("/health",200),("/v1/board",401),("/",200)]:
        for attempt in range(10):
            try:
                with urlopen(info["Website"]+path, timeout=30) as r:
                    status, data = r.status, r.read()
            except HTTPError as e:
                status, data = e.code, b""
            except URLError:
                status, data = 0, b""
            if status == expected:
                break
            time.sleep(3)
        if status != expected or (path == "/health" and json.loads(data).get("storage") != "dynamodb") or (
                path == "/" and b"/auth/login" not in data):
            raise RuntimeError(f"HTTP probe {path} failed ({status})")
        print("Anonymous HTTPS",path,status)
    table = info["TableName"]
    for _ in range(30):
        recovery = aws("dynamodb","describe-continuous-backups","--table-name",table)
        point = recovery["ContinuousBackupsDescription"]["PointInTimeRecoveryDescription"]
        if point["PointInTimeRecoveryStatus"] == "ENABLED":
            break
        time.sleep(5)
    else:
        raise RuntimeError("Confirm point-in-time recovery before use.")
    ttl = aws("dynamodb","describe-time-to-live","--table-name",table)["TimeToLiveDescription"]
    if ttl.get("AttributeName") != "expires_at" or ttl.get("TimeToLiveStatus") not in ("ENABLING","ENABLED"):
        raise RuntimeError("Verify idempotency TTL before use.")
    print("Recovery enabled. TTL",ttl["TimeToLiveStatus"])
    print("Website", info["Website"], "\nDynamoDB",table,"\nActive image",info["ActiveDigest"])


def enroll(info, name):
    if "Function" not in info:
        raise RuntimeError("Finish the deployment before creating users.")
    if not name or not re.fullmatch(r"coordinator(?:-[a-z0-9]{1,16})?|V(?:0[1-9]|1[0-5])", name):
        raise RuntimeError("Use coordinator, coordinator-<suffix> or V01 to V15.")
    group = "coordinator" if name.startswith("coordinator") else "volunteer"
    if not sys.stdin.isatty():
        raise RuntimeError("Create accounts only at an interactive terminal.")
    password = getpass.getpass("New password (14+ characters, uppercase, lowercase, number and symbol): ")
    if len(password) < 14 or len(password) > 128 or any(ch.isspace() for ch in password) or not all(
            re.search(pattern,password) for pattern in [r"[A-Z]",r"[a-z]",r"[0-9]",r"[^a-zA-Z0-9]"]):
        raise RuntimeError("Password does not meet the pool policy.")
    if password != getpass.getpass("Repeat new password: "):
        raise RuntimeError("Passwords differ.")
    pool = info["UserPool"]
    common = ["--user-pool-id",pool,"--username",name]
    # Never adopt an existing username, change its password or change its privileges.
    aws("cognito-idp","admin-create-user",*common,"--message-action","SUPPRESS")
    try:
        aws("cognito-idp","admin-set-user-password",body={
            "UserPoolId":pool,"Username":name,"Password":password,"Permanent":True})
        aws("cognito-idp","admin-add-user-to-group",*common,"--group-name",group)
    except RuntimeError:
        print("Account creation incomplete. Inspect this new user in Cognito before retrying.",file=sys.stderr)
        raise
    print("Created",name,"in",group,"·",info["Website"])


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["package","deploy","check","user","rollback","status"])
    parser.add_argument("value",nargs="?")
    args = parser.parse_args()
    if not re.fullmatch("[a-z][a-z0-9-]{2,40}",STACK):
        raise RuntimeError("Select a short lowercase WS_STACK name.")
    if args.action=="package":
        with tempfile.TemporaryDirectory() as temp:
            archive(Path(temp)/"source.zip")
        return
    if not shutil.which("aws"):
        raise RuntimeError("Open AWS CloudShell with an authorized AWS session.")
    account = aws("sts","get-caller-identity")["Account"]
    print("Account",account,"·",REGION,"·",STACK)
    info = stack(allow_missing=args.action=="deploy")
    if args.action=="user":
        enroll(info,args.value)
    elif args.action=="check":
        check(info)
    elif args.action=="status":
        print(json.dumps(info,indent=2))
    else:
        print("Billable AWS resources. The ledger, users, bucket and image repository are retained on stack deletion.")
        if input("Type the displayed AWS account ID to proceed: ").strip()!=account:
            raise RuntimeError("No changes made.")
        if args.action=="deploy":
            with tempfile.TemporaryDirectory() as temp:
                file = Path(temp)/"release.zip"
                archive(file)
                if not info:
                    info = deploy()
                digest = build(info,file)
        else:
            digest = args.value or ""
            if not re.fullmatch("sha256:[0-9a-f]{64}", digest):
                raise RuntimeError("Supply the previous image digest from this stack.")
            aws("ecr","describe-images","--repository-name",info["Repository"],"--image-ids","imageDigest="+digest)
        print("Previous image",info.get("ActiveDigest","none"),"· new image",digest,flush=True)
        check(deploy(digest))

if __name__=="__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        sys.exit("Stopped. " + str(exc))
