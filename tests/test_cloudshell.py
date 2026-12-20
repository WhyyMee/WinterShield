"""Local validation of packaging and deployment safeguards, with no AWS credentials."""
from zipfile import ZipFile
import pytest
from scripts import aws_release as release


def test_payload_is_minimal_and_complete(tmp_path, monkeypatch):
    monkeypatch.chdir(release.ROOT)
    release.archive(tmp_path/"upload.zip")
    with ZipFile(tmp_path/"upload.zip") as z:
        assert z.testzip() is None
        names = set(z.namelist())
        assert {"backend/wintershield/cloud.py","backend/wintershield/cloud_auth.py",
                "backend/wintershield/probe.py","backend/wintershield/dynamo.py","scripts/seed_demo.py",
                "frontend/out/index.html", "frontend/out/winter-lake.webp",
                "frontend/out/places.webp","infra/buildspec.yml","infra/cloud.lock",
                "infra/Dockerfile.aws","WinterShield-Preview.html"} <= names
        assert not any(any(s in name for s in (".env","node_modules","__pycache__","scripts/web_demo","credentials","tests/")) for name in names)


def test_other_stack_cannot_be_adopted(monkeypatch):
    monkeypatch.setattr(release,"aws",lambda *a,**k:{"Stacks":[{"Description":"Another project"}]})
    with pytest.raises(RuntimeError, match="already belongs"):
        release.stack()


def test_reject_wrong_account_without_provisioning(monkeypatch):
    calls = []
    def fake(*args,**kwargs):
        calls.append(args[:2])
        return {"Account":"000000000000"} if args[0]=="sts" else None
    monkeypatch.setattr(release,"aws",fake)
    monkeypatch.setattr(release.shutil,"which",lambda _:"test")
    monkeypatch.setattr(release.sys,"argv",["aws_release.py","deploy"])
    monkeypatch.setattr("builtins.input",lambda _:"wrong")
    with pytest.raises(RuntimeError,match="No changes"):
        release.main()
    assert calls==[("sts","get-caller-identity"),("cloudformation","describe-stacks")]


@pytest.mark.parametrize("name",["V00","V16","admin","v01","V01;",""])
def test_no_unmapped_identities(name):
    with pytest.raises(RuntimeError,match="V01"):
        release.enroll({"Function":"test"},name)
