"""Do two builds of the same engine give the same next-token probabilities? Compared at identical token histories only.

Collect once per build, with the same model, KV format and context. Run the unpatched build twice: the second run shows
how much two runs of the same build differ on their own.

    python compare_builds.py collect --url http://127.0.0.1:8080 --prompts prompts.json --out control-a.json
    python compare_builds.py collect --url http://127.0.0.1:8080 --prompts prompts.json --out control-b.json
    python compare_builds.py collect --url http://127.0.0.1:8080 --prompts prompts.json --out patched.json
    python compare_builds.py compare control-a.json control-b.json patched.json

The first collect writes prompts.json, the others read it. Needs a server with /tokenize, /v1/chat/completions, logprobs
and about 125,000 tokens of context. Python standard library only.

Pass limits, fixed before the first measurement:
  - mean change of the reference's top token's log probability  <= control's + 0.03
  - reference's top token no longer on top where it led by >= 0.5 -> share <= control's + 1 percentage point
  - reference's top token missing from the top 20 at a clear position: none beyond the control's count
  - every log probability finite; every known answer found"""
import argparse, json, math, os, random, sys, urllib.request
URL = ""
SHORT = [200, 319, 320, 321, 322, 323, 352, 353, 1000, 3000]; LONG = [8193, 16385, 16417, 60000, 120000]; NEW = 32
W = " river stone lamp quiet engine paper winter signal garden copper window letter harbor timber cloud market bridge silver morning field".split()
Q = {"code": "Write a Python function that checks whether brackets in a string are balanced. Code first.",
     "prose": "Describe an old harbor town on a foggy morning in one paragraph.",
     "math": "A tank holds 840 litres and loses 7 litres a minute. When is it one third full? Show the steps."}
def http(path, body, timeout):
    r = urllib.request.Request(URL+path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f: return json.load(f)
def count(t): return len(http("/tokenize", dict(content=t), 60)["tokens"])
def make(n, tail, seed, over):
    """A user text whose whole prompt is n tokens: words from a fixed random stream in front of the question."""
    r = random.Random(seed); words = [r.choice(W) for _ in range(n+50)]; f = lambda k: " ".join(words[:k])+"\n\n"+tail
    k = max(1, n-over-count("\n\n"+tail))
    for _ in range(8):
        d = count(f(k))+over-n
        if d == 0: break
        k = max(1, k-d)
    return f(k)
def raw(text, n):
    r = http("/v1/chat/completions", dict(model="local", messages=[dict(role="user", content=text)], max_tokens=n, temperature=0, seed=42, logprobs=True, top_logprobs=20), 1500)
    c = r["choices"][0]; lp = c.get("logprobs") or {}; e = (lp.get("reasoning_content") or [])+(lp.get("content") or [])
    m = c["message"]; return dict(n=r["usage"]["prompt_tokens"], text=(m.get("reasoning_content") or "")+(m.get("content") or ""), lp=[[x["token"], x["logprob"], [[y["token"], y["logprob"]] for y in x["top_logprobs"]]] for x in e])
def answer(text):
    r = http("/v1/chat/completions", dict(model="local", messages=[dict(role="user", content=text)], max_tokens=2000, temperature=0), 1800)
    return r["choices"][0]["message"].get("content") or ""
def prompts():
    over = raw("Hello there", 1)["n"]-count("Hello there"); out = []
    for i, n in enumerate(SHORT):
        for j, (k, q) in enumerate(Q.items()): out.append((f"{k}-{n}", make(n, q, 100*i+j, over), None))
    for i, n in enumerate(LONG):
        key = f"{random.Random(n).randrange(10**8):08d}"; r = random.Random(7000+i)
        head = " ".join(r.choice(W) for _ in range(n//3)); tail = f"The archive code is {key}.\n\n"+" ".join(r.choice(W) for _ in range(n//3))+"\n\nWhat is the archive code stated above? Reply with the code only."
        out.append((f"key-{n}", make(n, head+"\n\n"+tail, 9000+i, over), key))
    return out
def collect(ps):
    r = {}
    for name, text, key in ps:
        x = raw(text, NEW)
        if key: x["ok"] = key in answer(text)
        r[name] = x
    return r
def compare(a, z):
    d = []; clear = flips = lost = bad = pos = 0
    for k in a:
        for (t, l, top), (t2, l2, top2) in zip(a[k]["lp"], z[k]["lp"]):
            pos += 1; bad += not all(math.isfinite(v) for v in [l, l2, *[v for _, v in top], *[v for _, v in top2]])
            best, lead = top[0][0], top[0][1]-top[1][1]; m = dict(reversed(top2)); s = lead >= .5; clear += s
            if best in m: d.append(abs(m[best]-top[0][1]))
            elif s: lost += 1
            flips += s and top2[0][0] != best
            if t != t2: break      # beyond this point the histories differ
    return dict(positions=pos, mean=round(sum(d)/max(len(d), 1), 4), worst=round(max(d, default=0), 3), clear=clear, flips=flips, flip_pct=round(100*flips/max(clear, 1), 2), lost=lost, bad=bad)
def verdict(r):
    c, p = compare(r["control-a"], r["control-b"]), compare(r["control-a"], r["patched"]); why = []
    if p["positions"] < 200 or c["positions"] < 200: why.append("too few positions to compare")
    if p["mean"] > c["mean"]+.03: why.append("probabilities moved")
    if p["flip_pct"] > c["flip_pct"]+1: why.append("clear choices changed")
    if p["lost"] > c["lost"]: why.append("a clear choice vanished")
    if p["bad"]: why.append("a value that is not finite")
    if any(x.get("ok") is False for x in r["patched"].values()): why.append("a known answer was lost")
    return dict(ok=not why, why=why, control=c, patched=p, lengths={k: v["n"] for k, v in r["patched"].items()}, control_keys=[x["ok"] for x in r["control-a"].values() if "ok" in x], patched_keys=[x["ok"] for x in r["patched"].values() if "ok" in x])
def main():
    global URL
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("collect"); c.add_argument("--url", required=True); c.add_argument("--prompts", required=True); c.add_argument("--out", required=True)
    d = s.add_parser("compare"); [d.add_argument(x) for x in ("control_a", "control_b", "patched")]; a = p.parse_args()
    if a.cmd == "collect":
        URL = a.url.rstrip("/")
        if not os.path.exists(a.prompts):
            with open(a.prompts, "w") as f: json.dump(prompts(), f)
        with open(a.prompts) as f: ps = json.load(f)
        with open(a.out, "w") as f: json.dump(collect(ps), f)
    else:
        r = {}
        for n, x in (("control-a", a.control_a), ("control-b", a.control_b), ("patched", a.patched)):
            with open(x) as f: r[n] = json.load(f)
        v = verdict(r); print(json.dumps(v, indent=1)); sys.exit(0 if v["ok"] else 1)
if __name__ == "__main__": main()
