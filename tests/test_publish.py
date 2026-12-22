"""publish.py against a pretend AWS, a pretend registrar and a pretend internet.

    python3 -m unittest discover tests
"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
CF = "dexample123.cloudfront.net"
FAKE = r'''
import json, os, shutil, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
W = Path(os.environ["WORLD"]); S = json.loads((W / "state.json").read_text()); B = W / "bucket"
a = sys.argv[1:]; tool = Path(sys.argv[0]).name
def save(): (W / "state.json").write_text(json.dumps(S))
def out(x): save(); print(json.dumps(x)); sys.exit()
def opt(n): return a[a.index(n) + 1] if n in a else None
if tool == "curl":
    u = urlparse(a[-1])
    if u.hostname == "dns.google":
        q = parse_qs(u.query)["name"][0]; out({"Answer": [{"data": S["www"] + "."}]} if q.startswith("www") and S["www"] else {})
    host, body, code, final = u.hostname, b"", 403, a[-1]
    if host == "dungeon-claw.com":
        if S["forwarded"] and "-L" in a: host, final = "www.dungeon-claw.com", "https://www.dungeon-claw.com/"
        else: body, code = b"parked", 200
    if host == "www.dungeon-claw.com" and "www.dungeon-claw.com" not in S["aliases"]: sys.exit(60)
    if host in ("www.dungeon-claw.com", S["www"]):
        f = B / S["prefix"] / (u.path.strip("/") or "index.html")
        if f.is_file(): body, code = f.read_bytes(), 200
    Path(opt("-o")).write_bytes(body); print(f"{code} {final}", end=""); sys.exit()
if a[:2] != ["--profile", "test"]: sys.exit("wrong profile")
a = a[2:]; S["calls"].append(" ".join(a)); cmd = a[1]
dist = {"Id": "E1", "DomainName": S["www"], "Aliases": {"Items": S["aliases"]} if S["aliases"] else {"Quantity": 0},
        "DefaultCacheBehavior": {"TargetOriginId": "o"}, "Origins": {"Items": [{"Id": "o", "DomainName": S["origin"], "OriginPath": "/" + S["prefix"] if S["prefix"] else ""}]}}
if cmd == "get-caller-identity": out({"Account": "1"})
if cmd == "list-distributions": out({"DistributionList": {"Items": ([] if S["elsewhere"] else [dist]) + S["other"]}})
if cmd == "get-distribution-config": out({"ETag": "T", "DistributionConfig": {**dist, "Comment": "keep me", "ViewerCertificate": S["viewer"]}})
if cmd == "list-objects-v2": out({"Contents": [{"Key": f.relative_to(B).as_posix(), "Size": f.stat().st_size} for f in B.rglob("*") if f.is_file()]})
if cmd == "cp":
    src, dst = a[2], a[3]
    if "--recursive" in a: shutil.copytree(B / src.split("/", 3)[3], dst, dirs_exist_ok=True)
    else:
        assert dst.startswith("s3://the-bucket/"); f = B / dst.split("/", 3)[3]; f.parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, f)
        S["types"][f.name] = opt("--content-type")
    save(); sys.exit()
if cmd == "create-invalidation": out({})
if cmd == "list-certificates": out({"CertificateSummaryList": [{"CertificateArn": "arn:c", "DomainName": "www.dungeon-claw.com"}] if S["cert"] else []})
if cmd == "request-certificate": S["cert"] = "PENDING_VALIDATION"; out({"CertificateArn": "arn:c"})
if cmd == "describe-certificate":
    assert opt("--region") == "us-east-1"
    S["looks"] += 1
    if S["looks"] > 3 and S["cert"] == "PENDING_VALIDATION" and S["owner_helps"]: S["cert"] = "ISSUED"; S["forwarded"] = True
    o = {"ResourceRecord": {"Name": "_abc.www.dungeon-claw.com.", "Type": "CNAME", "Value": "_def.acm-validations.aws."}} if S["looks"] > 1 else {}
    out({"Certificate": {"CertificateArn": "arn:c", "Status": S["cert"], "SubjectAlternativeNames": ["www.dungeon-claw.com"], "DomainValidationOptions": [o]}})
if cmd == "update-distribution":
    c = json.loads(Path(opt("--distribution-config")[7:]).read_text()); assert opt("--if-match") == "T" and c["Comment"] == "keep me"
    S["aliases"], S["viewer"] = c["Aliases"]["Items"], c["ViewerCertificate"]; out({})
sys.exit("unexpected: " + " ".join(a))
'''
CHANGES = ("cp ", "create-invalidation", "request-certificate", "update-distribution")


class World:
    def __init__(self, **over):
        self.dir = Path(tempfile.mkdtemp(prefix="publish-test-"))
        self.state = dict(www=CF, origin="the-bucket.s3.us-east-1.amazonaws.com", prefix="", aliases=[], other=[], viewer={},
                          cert=None, looks=0, forwarded=False, owner_helps=True, elsewhere=False, calls=[], types={})
        self.state.update(over)
        old = self.dir / "bucket" / self.state["prefix"]
        old.mkdir(parents=True)
        (old / "index.html").write_text(over.get("old", "<title>Dungeon Claw</title> old teaser"))
        (self.dir / "state.json").write_text(json.dumps(self.state))
        for tool in ("aws", "curl"):
            f = self.dir / tool
            f.write_text(f"#!{sys.executable}\n{FAKE}")
            f.chmod(0o755)

    def run(self, *args, answers="yes\n" * 5):
        env = {**os.environ, "PATH": str(self.dir), "HOME": str(self.dir), "WORLD": str(self.dir), "PUBLISH_WAIT": "0"}
        r = subprocess.run([sys.executable, SITE / "publish.py", *(args or ("--profile", "test"))],
                           input=answers, capture_output=True, text=True, env=env, timeout=60)
        self.now = json.loads((self.dir / "state.json").read_text())
        return r.returncode, r.stdout + r.stderr

    def changes(self):
        return [c for c in self.now["calls"] if any(x in c for x in CHANGES)]

    def page(self):
        return (self.dir / "bucket" / self.state["prefix"] / "index.html").read_text()


class Publish(unittest.TestCase):
    def test_the_whole_way_then_again_then_back(self):
        for prefix in ("", "teaser"):
            w = World(prefix=prefix)
            code, text = w.run()
            self.assertEqual(code, 0, text)
            self.assertIn("\nLive.", text)
            self.assertRegex(text, r"Name:   _abc\.www\n +Value:  _def\.acm-validations\.aws\n")
            self.assertEqual(w.page(), (SITE / "index.html").read_text())
            self.assertEqual(w.now["aliases"], ["www.dungeon-claw.com"])
            self.assertEqual(w.now["viewer"]["SSLSupportMethod"], "sni-only")   # the other kind costs money
            self.assertEqual(w.now["types"]["index.html"], "text/html; charset=utf-8")
            self.assertEqual(w.now["types"]["hall.webp"], "image/webp")
            uploads = [c for c in w.now["calls"] if " cp " in f" {c}" and "--recursive" not in c]
            self.assertIn("index.html", uploads[-1])
            before = len(w.changes())
            code, text = w.run(answers="")
            self.assertEqual((code, len(w.changes())), (0, before), text)       # nothing left to do, nothing asked
            saved = next(w.dir.glob("dungeon-claw-before-*"))
            self.assertIn("old teaser", (saved / "site/index.html").read_text())
            code, text = w.run("--profile", "test", "--restore", str(saved))
            self.assertIn("old teaser", w.page(), text)

    def test_no_means_no(self):
        w = World()
        code, text = w.run(answers="no\n")
        self.assertEqual((code, w.changes()), (1, []), text)
        self.assertIn("Nothing was changed", text)

    def test_leaves_these_alone(self):
        same = {"Id": "E2", "DomainName": "other.cloudfront.net", "Origins": {"Items": [{"Id": "x", "DomainName": "the-bucket.s3.us-east-1.amazonaws.com", "OriginPath": ""}]}}
        for why, over in {"also answers for kuon.ai": dict(aliases=["kuon.ai"]), "also feeds other": dict(other=[same]),
                          "isn't kept in S3": dict(origin="example.com"), "isn't a Dungeon Claw page": dict(old="<title>A shop</title>"),
                          "doesn't hold": dict(elsewhere=True), "doesn't point at CloudFront": dict(www="")}.items():
            w = World(**over)
            code, text = w.run()
            self.assertEqual((code, w.changes()), (1, []), f"{why}: {text}")
            self.assertIn(why, text)

    def test_carries_on_when_the_owner_comes_back_later(self):
        w = World(owner_helps=False)
        code, text = w.run()
        self.assertEqual(code, 1, text)
        s = json.loads((w.dir / "state.json").read_text())
        s["owner_helps"] = True
        (w.dir / "state.json").write_text(json.dumps(s))
        code, text = w.run()
        self.assertEqual(code, 0, text)
        self.assertEqual(sum("request-certificate" in c for c in w.now["calls"]), 1)

    def test_check_changes_nothing_and_needs_no_sign_in(self):
        w = World()
        code, text = w.run("--check")
        self.assertEqual((code, w.now["calls"]), (1, []), text)
        self.assertIn("not yet", text)


if __name__ == "__main__":
    unittest.main()
