#!/usr/bin/env python3
"""Check that AcoustID identifies recordings equally well by our fingerprints: acoustid.py [-n FILES] [FILE|FOLDER...]

Needs an application key in ACOUSTID_KEY, and from 2027 on a user key in ACOUSTID_USER_KEY.

AcoustID is run by volunteers and free for everyone, so this asks as little of it as possible: it looks up at most a few
files, those whose fingerprints differ most, and none whose fingerprints are the same anyway; waits three seconds between requests, where one third is
allowed; asks for nothing but IDs and scores; remembers all answers, so that running it again costs nothing; and gives up
at the first refusal. Do not run it in CI.
"""
import argparse, gzip, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from common import CORPUS, OFFICIAL, OURS, audio_files, differing_bits, parallel, run, short

URL = "https://api.acoustid.org/v2/lookup"
PAUSE = 3
ANSWERS = CORPUS / "acoustid.json"

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("-n", "--files", type=int, default=8, help="look up at most this many files, two requests each (default 8)")
parser.add_argument("--dry-run", action="store_true", help="only say what would be looked up")
parser.add_argument("paths", nargs="*")
options = parser.parse_args()
answers = json.loads(ANSWERS.read_text()) if ANSWERS.exists() else {}
sent = 0


def look_up(duration, fingerprint):
    global sent
    name = hashlib.sha256(f"{duration} {fingerprint}".encode()).hexdigest()
    if name not in answers:
        if sent > 0:
            time.sleep(PAUSE)
        sent += 1
        body = urllib.parse.urlencode({"format": "json", "duration": duration, "fingerprint": fingerprint})
        headers = {"Acoustid-App-Key": os.environ["ACOUSTID_KEY"], "Content-Encoding": "gzip", "User-Agent": "fpcalc-comparison/1.0",
                   "Content-Type": "application/x-www-form-urlencoded"}
        if os.environ.get("ACOUSTID_USER_KEY"):
            headers["Acoustid-User-Key"] = os.environ["ACOUSTID_USER_KEY"]
        try:
            with urllib.request.urlopen(urllib.request.Request(URL, gzip.compress(body.encode()), headers), timeout=30) as r:
                answer = json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit(f"AcoustID refused (HTTP {e.code}: {e.read(300).decode(errors='replace')}); not trying again.")
        except OSError as e:
            sys.exit(f"AcoustID cannot be reached ({e}); not trying again.")
        if answer.get("status") != "ok":
            sys.exit(f"AcoustID refused ({answer.get('error')}); not trying again.")
        answers[name] = {r["id"]: r["score"] for r in answer["results"]}
        ANSWERS.write_text(json.dumps(answers, indent=1))
    return answers[name]


def fingerprints(path):
    bits = differing_bits(run(OFFICIAL, "-raw", path).items, run(OURS, "-raw", path).items)[0]
    found = [bits]
    for binary in (OFFICIAL, OURS):
        r = run(binary, path)
        text = re.search(r"^FINGERPRINT=(.+)$", r.out, re.M)
        found.append((r.duration, text[1]) if r.code == 0 and text else None)
    return path, *found


different = []
same = 0
for path, bits, a, b in parallel(fingerprints, audio_files(options.paths)):
    if a and b:
        if a == b: same += 1
        else: different.append((bits, path, a, b))
print(f"{same} files have the same fingerprint, so nothing is left to ask about them; {len(different)} differ")
# The worst file of each recording, worst first.
worst = {}
for case in sorted(different, key=lambda c: -c[0]):
    worst.setdefault(case[1].stem, case)
chosen = list(worst.values())[:options.files]
if options.dry_run:
    print(*[f"would look up {short(path)} ({bits} bits differ)" for bits, path, _, _ in chosen], sep="\n")
    sys.exit()
if chosen and not os.environ.get("ACOUSTID_KEY"):
    sys.exit("Set ACOUSTID_KEY.")

bad = 0
for bits, path, a, b in chosen:
    theirs, ours = look_up(*a), look_up(*b)
    def best(r): return max(r.items(), key=lambda x: x[1]) if r else (None, 0.0)
    shift = max([abs(theirs.get(i, 0) - ours.get(i, 0)) for i in {*theirs, *ours}], default=0.0)
    agree = best(theirs)[0] == best(ours)[0] and theirs.keys() == ours.keys()
    bad += not agree
    print(f"{'same' if agree else 'DIFFERENT':9} {short(path)[:58]:58} {bits:3} bits, {len(theirs)}/{len(ours)} results,"
          f" best score {best(theirs)[1]:.4f}/{best(ours)[1]:.4f}, largest change {shift:.4f}")
print(f"{sent} requests sent")
sys.exit(bool(bad))
