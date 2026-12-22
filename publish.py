#!/usr/bin/env python3
"""Put this page on www.dungeon-claw.com.

    python3 publish.py --profile NAME       publish, asking before each change
    python3 publish.py --check              look at the public addresses, change nothing
    python3 publish.py --profile NAME --restore FOLDER    put a saved page back

www.dungeon-claw.com already points at a CloudFront address, so this finds the
site behind it, saves a copy of what is there, uploads the page, and gives the
address its own free certificate. Two edits at the domain's registrar are left
to you; the script prints them and waits. Run it again at any time: it skips
whatever is already done.

It needs the AWS command line tool, signed in. It deletes nothing.
"""
import argparse, json, mimetypes, os, re, shutil, subprocess, sys, tempfile, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
BARE, WWW = "dungeon-claw.com", "www.dungeon-claw.com"
TITLE = "Dungeon Claw"
CERT_REGION = "us-east-1"          # CloudFront only reads certificates from here
MARK = 'id="promise"'              # in this page and not in the one it replaces
WAIT = float(os.environ.get("PUBLISH_WAIT", 15))
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/webp", ".webp")


class Stop(Exception):
    pass


def say(text=""):
    print(text, flush=True)


def ask(question):
    try:
        return input(f"\n{question} Type yes to go on: ").strip().lower() in ("yes", "y")
    except EOFError:
        return False


def run(*cmd):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


# ---------- looking from outside ----------
def dns(name, kind="CNAME"):
    r = run("curl", "-sS", "-m", "15", f"https://dns.google/resolve?name={name}&type={kind}")
    try:
        return [a["data"].rstrip(".").lower() for a in json.loads(r.stdout).get("Answer", [])]
    except ValueError:
        raise Stop(f"Couldn't look up {name}. Is this computer online?")


def fetch(url, follow=False):
    """(status, final address, body). Status 0 means no secure connection."""
    with tempfile.NamedTemporaryFile() as f:
        r = run("curl", "-sS", "-m", "30", *(["-L"] if follow else []), "-o", f.name,
                "-w", "%{http_code} %{url_effective}", url)
        code, _, final = r.stdout.partition(" ")
        return int(code or 0) if r.returncode == 0 else 0, final, Path(f.name).read_bytes()


def is_page(result):
    return result[0] == 200 and MARK.encode() in result[2]


def report():
    www = is_page(fetch(f"https://{WWW}/"))
    status, final, body = fetch(f"https://{BARE}/", follow=True)
    bare = is_page((status, final, body))
    say(f"  https://{WWW}   {'the new page' if www else 'not yet'}")
    say(f"  https://{BARE}       {'the new page' if bare else 'not yet'}")
    return www, bare


# ---------- AWS ----------
class Aws:
    def __init__(self, profile):
        if not shutil.which("aws"):
            raise Stop("The AWS command line tool isn't installed here, so nothing was changed.")
        self.base = ["aws", "--profile", profile] if profile else ["aws"]

    def __call__(self, *args):
        r = run(*self.base, *args, "--output", "json")
        if r.returncode:
            raise Stop(f"AWS refused: {' '.join(map(str, args[:2]))}\n  {r.stderr.strip()}")
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def copy(self, src, dst, *extra):
        r = run(*self.base, "s3", "cp", src, dst, "--only-show-errors", *extra)
        if r.returncode:
            raise Stop(f"Couldn't copy {src}\n  {r.stderr.strip()}")


def items(box):
    return (box or {}).get("Items") or []


def find_site(aws):
    target = next((n for n in dns(WWW) if n.endswith(".cloudfront.net")), None)
    if not target:
        raise Stop(f"{WWW} doesn't point at CloudFront any more, so I can't tell which site to update.")
    every = items(aws("cloudfront", "list-distributions").get("DistributionList"))
    site = next((d for d in every if d["DomainName"].lower() == target), None)
    if not site:
        raise Stop(f"This AWS account doesn't hold {target}. Try another --profile.")
    others = [a for a in items(site.get("Aliases")) if a not in (WWW, BARE)]
    if others:
        raise Stop(f"That site also answers for {', '.join(others)}, so I've left it alone.")

    origins = items(site["Origins"])
    main = next((o for o in origins if o["Id"] == site["DefaultCacheBehavior"]["TargetOriginId"]), {})
    m = re.match(r"(.+?)\.s3(?:-website)?(?:[.-]([a-z0-9-]+))?\.amazonaws\.com$", main.get("DomainName", ""))
    if not m:
        raise Stop(f"The page isn't kept in S3 ({main.get('DomainName')}), so I've left it alone.")
    where = (main["DomainName"], main.get("OriginPath", ""))
    shared = [d["DomainName"] for d in every if d is not site
              for o in items(d["Origins"]) if (o["DomainName"], o.get("OriginPath", "")) == where]
    if shared:
        raise Stop(f"The same folder also feeds {', '.join(shared)}, so I've left it alone.")
    return {"id": site["Id"], "domain": target, "bucket": m[1],
            "region": ["--region", m[2]] if m[2] else [], "prefix": where[1].strip("/")}


def key(site, name):
    return f"{site['prefix']}/{name}" if site["prefix"] else name


def page_files():
    """Assets first and the page last, so the page never asks for something that isn't there."""
    return sorted(p for p in (HERE / "assets").iterdir() if p.is_file() and p.name[0] != ".") + [HERE / "index.html"]


def save_copy(aws, site):
    folder = Path.home() / f"dungeon-claw-before-{datetime.now():%Y%m%d-%H%M%S}"
    (folder / "site").mkdir(parents=True)
    config = aws("cloudfront", "get-distribution-config", "--id", site["id"])
    (folder / "cloudfront.json").write_text(json.dumps(config, indent=1))
    aws.copy(f"s3://{site['bucket']}/{key(site, '')}", folder / "site", "--recursive", *site["region"])
    return folder


def upload(aws, site, files, root):
    for f in files:
        name = f.relative_to(root).as_posix()
        kind = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        aws.copy(f, f"s3://{site['bucket']}/{key(site, name)}", *site["region"], "--content-type",
                 kind + ("; charset=utf-8" if kind == "text/html" else ""), "--cache-control",
                 "no-cache" if f.suffix == ".html" else "public, max-age=3600")
    aws("cloudfront", "create-invalidation", "--distribution-id", site["id"], "--paths", "/*")


def not_there(site, files):
    return [f.name for f in files
            if fetch(f"https://{site['domain']}/{f.relative_to(HERE).as_posix()}")[2] != f.read_bytes()]


def put_page(aws, site):
    files = page_files()
    now = fetch(f"https://{site['domain']}/")
    if is_page(now) and not not_there(site, files):
        return say("1. The page is already up.")
    listing = aws("s3api", "list-objects-v2", "--bucket", site["bucket"], "--prefix", key(site, ""), *site["region"])
    there = {o["Key"]: o["Size"] for o in listing.get("Contents") or []}
    hit = [f.relative_to(HERE).as_posix() for f in files if key(site, f.relative_to(HERE).as_posix()) in there]
    if now[0] == 200 and TITLE.encode() not in now[2]:
        raise Stop("What's there now isn't a Dungeon Claw page, so I've left it alone.")
    say("1. The page")
    say(f"   Goes to:   https://{site['domain']}, the address {WWW} already points at")
    say(f"   Uploads:   {len(files)} files, {sum(f.stat().st_size for f in files) / 1e6:.1f} MB")
    say(f"   Replaces:  {', '.join(hit) or 'nothing'}")
    say(f"   Saved first: a copy of the {len(there)} file(s) there now, in your home folder")
    if sum(there.values()) > 500e6:
        raise Stop("There's more than 500 MB there now, which isn't what I expected, so I've left it alone.")
    if not ask("Put the new page up?"):
        raise Stop("Nothing was changed.")
    folder = save_copy(aws, site)
    say(f"   Saved the old page in {folder}")
    upload(aws, site, files, HERE)
    for _ in range(20):
        missing = not_there(site, files)
        if not missing:
            return say(f"   Done. See it now: https://{site['domain']}")
        time.sleep(WAIT)
    raise Stop(f"Uploaded, but these don't load from outside yet: {', '.join(missing)}\n"
               f"To put the old page back, add:  --restore {folder}")


def certificate(aws):
    """The certificate for www: one that exists, or a new request. Public ones are free."""
    r = ["--region", CERT_REGION]
    found = [c["CertificateArn"] for c in aws("acm", "list-certificates", *r).get("CertificateSummaryList", [])
             if c["DomainName"] in (WWW, BARE, f"*.{BARE}")]
    details = [aws("acm", "describe-certificate", "--certificate-arn", a, *r)["Certificate"] for a in found]
    fits = [c for c in details if {WWW, f"*.{BARE}"} & set(c.get("SubjectAlternativeNames", []))]
    for state in ("ISSUED", "PENDING_VALIDATION"):
        for c in fits:
            if c["Status"] == state:
                return c["CertificateArn"], state
    say("\n2. The certificate")
    say(f"   {WWW} has none, so browsers refuse it. Amazon's are free and renew themselves.")
    if not ask("Request one?"):
        raise Stop("The page is up, but the certificate wasn't requested.")
    arn = aws("acm", "request-certificate", "--domain-name", WWW, "--validation-method", "DNS", *r)["CertificateArn"]
    return arn, "PENDING_VALIDATION"


def registrar_steps(record):
    say("\n   Two edits at GoDaddy (My Products > dungeon-claw.com > DNS):\n")
    if record:
        say("   A. DNS Records > Add New Record. This proves the domain is yours.")
        say("        Type:   CNAME")
        say(f"        Name:   {record['Name'].rstrip('.')[:-len(BARE) - 1]}")
        say(f"        Value:  {record['Value'].rstrip('.')}\n")
    say(f"   {'B' if record else 'A'}. Forwarding > Domain > Add Forwarding. This replaces the parked page.")
    say(f"        Forward to:  https://{WWW}")
    say("        Type:        Permanent (301), forward only, no masking\n")
    say("   Leave every other record as it is.")


def prove(aws, arn):
    r = ["--region", CERT_REGION, "--certificate-arn", arn]
    record, told = None, False
    for _ in range(240):
        c = aws("acm", "describe-certificate", *r)["Certificate"]
        if c["Status"] == "ISSUED":
            return say("   The certificate is ready.")
        if c["Status"] != "PENDING_VALIDATION":
            raise Stop(f"Amazon turned the certificate down: {c['Status']} {c.get('FailureReason', '')}")
        record = next((o["ResourceRecord"] for o in c.get("DomainValidationOptions", []) if "ResourceRecord" in o), None)
        if record and not told:
            registrar_steps(record)
            say("\n   Waiting for the first one. It usually takes a few minutes. You can stop with")
            say("   Ctrl-C and run the same command later; it carries on from here.")
            told = True
        time.sleep(WAIT if told else min(WAIT, 3))
    raise Stop("The certificate still isn't ready. Check the record at GoDaddy, then run this again.")


def attach(aws, site, arn):
    box = aws("cloudfront", "get-distribution-config", "--id", site["id"])
    config, names = box["DistributionConfig"], items(box["DistributionConfig"].get("Aliases"))
    if WWW in names and config.get("ViewerCertificate", {}).get("ACMCertificateArn") == arn:
        return say("3. The address already uses it.")
    if [n for n in names if n != WWW]:
        raise Stop(f"The site already answers for {', '.join(names)}; adding a certificate could break that, so I've stopped.")
    say(f"\n3. The address\n   Lets the site answer as {WWW}, with the new certificate. No charge.")
    if not ask("Switch it on?"):
        raise Stop("The page is up, but the address wasn't switched on.")
    config["Aliases"] = {"Quantity": 1, "Items": [WWW]}
    config["ViewerCertificate"] = {"ACMCertificateArn": arn, "SSLSupportMethod": "sni-only",
                                   "MinimumProtocolVersion": "TLSv1.2_2021"}
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(config, f)
        f.flush()
        aws("cloudfront", "update-distribution", "--id", site["id"], "--if-match", box["ETag"],
            "--distribution-config", f"file://{f.name}")


def finish():
    say("\n   Waiting for it to reach the outside world. This can take ten minutes.")
    for _ in range(80):
        if is_page(fetch(f"https://{WWW}/")):
            break
        time.sleep(WAIT)
    www, bare = report()
    if www and bare:
        say("\nLive.")
    elif www:
        say(f"\nLive at https://{WWW}. The bare address still needs the forwarding edit at GoDaddy:")
        registrar_steps(None)
        say("\n   Check it afterwards with:  python3 publish.py --check")
    else:
        raise Stop("The address isn't answering yet. Give it a while, then run this again.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", help="which AWS sign-in to use")
    p.add_argument("--check", action="store_true", help="only look, change nothing")
    p.add_argument("--restore", metavar="FOLDER", help="put a saved page back")
    a = p.parse_args()
    if a.check:
        return 0 if all(report()) else 1
    aws = Aws(a.profile)
    aws("sts", "get-caller-identity")
    site = find_site(aws)
    if a.restore:
        root = Path(a.restore).expanduser() / "site"
        files = sorted((f for f in root.rglob("*") if f.is_file()), key=lambda f: f.suffix == ".html")
        if not files or not ask(f"Put back the {len(files)} saved file(s)?"):
            raise Stop("Nothing was changed.")
        upload(aws, site, files, root)
        return say("The old page is back.")
    put_page(aws, site)
    arn, state = certificate(aws)
    if state != "ISSUED":
        prove(aws, arn)
    else:
        say("2. The certificate is ready.")
    attach(aws, site, arn)
    finish()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as e:
        say(f"\n{e}")
        sys.exit(1)
    except KeyboardInterrupt:
        say("\nStopped. Run the same command to carry on.")
        sys.exit(130)
