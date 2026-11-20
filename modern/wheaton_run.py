"""Wheaton run: 1 of the 5805, modern tools only (cf to-markdown + Jev + code).

No OpenAI, no Cohere, no GPT. No embeddings: every page chunk gets a bundled
Jev screen, detail questions run on hits only. All guards from prior learnings:
- only real model outputs are reported (no invented values anywhere)
- no-candidate questions log without spend
- acre/year/comma/decimal candidate filters
- code + full name in district labels
- unique log filenames per (question, scope)
- per-question report, no headline ratio

Usage: python3 wheaton_run.py [--screen-only|--detail-only] [--live]
Default is dry-run (no API calls). --live spends; cap keeps it under $1.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
TOWN = "wheaton"
YEAR_MIN, YEAR_MAX = 1900, 2100
SQFT_PER_ACRE = 43560
TOKEN_CAP = 2_000_000  # safety stop, ~$0.08 at Jev prices

HERE = Path(__file__).parent
REPO = HERE.parent
MD_DIR = Path("/tmp/wheaton")
LOG_DIR = HERE / "logs"
RAW = REPO / "raw data"

# Article id -> district code for the residential district articles.
DISTRICT_ARTICLES = {
    1092: "R-1", 1093: "R-2", 1094: "R-3", 1095: "R-4",
    1096: "R-5", 1097: "R-6", 1098: "R-7",
}
DISTRICT_NAMES = {
    "R-1": "R-1 Residential", "R-2": "R-2 Residential", "R-3": "R-3 Residential",
    "R-4": "R-4 Residential", "R-5": "R-5 Residential", "R-6": "R-6 Residential",
    "R-7": "R-7 Residential",
}


def load_key() -> str:
    if os.environ.get("TYPESAFE_API_KEY"):
        return os.environ["TYPESAFE_API_KEY"]
    for line in (Path("/Users/amin/nza/.env")).read_text().splitlines():
        if line.startswith("TYPESAFE_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("TYPESAFE_API_KEY not set")


def call(body: dict, key: str) -> dict:
    req = urllib.request.Request(
        API, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def load_questions() -> list[dict]:
    df = pd.read_excel(RAW / "Questions.xlsx", dtype=str).fillna("")
    out = []
    for _, r in df.iterrows():
        qid = r["ID"].strip()
        bg = RAW / "question_backgrounds" / f"{qid}.txt"
        out.append({
            "qid": qid,
            "detail": r["Question Detail"].strip(),
            "rephrase": (r["Question Rephrase"] or r["Question Detail"]).strip(),
            "qtype": r["Question Type"].strip(),
            "background": bg.read_text()[:3000] if bg.exists() else "",
        })
    return out


def load_chunks() -> list[dict]:
    """One chunk per (article, page): split converted md on '### Page N'."""
    chunks = []
    for f in sorted(MD_DIR.glob("art_*.md")):
        art = int(f.stem.split("_")[1])
        text = f.read_text()
        # Drop the converter metadata block; keep from Contents on.
        m = re.search(r"## Contents", text)
        body = text[m.start():] if m else text
        pages = re.split(r"(?m)^### Page (\d+)\s*$", body)
        # pages[0] is pre-first-marker text; then (num, text) pairs.
        pre = pages[0].strip()
        if pre:
            chunks.append({"art": art, "page": 0, "text": pre[:6000]})
        for i in range(1, len(pages), 2):
            num = int(pages[i])
            t = pages[i + 1].strip() if i + 1 < len(pages) else ""
            if t:
                chunks.append({"art": art, "page": num, "text": t[:6000]})
    return chunks


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "q"


def screen_candidates(text: str) -> tuple[list[str], dict[str, str]]:
    """Small-int + area candidates with noise filters (years, commas, acres)."""
    t = re.sub(r"(?<=\d),(?=\d)", "", text)
    labels: dict[str, str] = {}
    for n in re.findall(r"\b\d+(?:\.\d+)?\b", t):
        if "." in n:
            continue  # section decimals (5.1), story counts (2.5): never answers
        if len(n) == 4 and YEAR_MIN <= int(n) <= YEAR_MAX:
            continue  # years (2003), not quantities
        if n not in labels:
            labels[n] = f"{n}"
    for m in re.finditer(r"\(?(\d+(?:\.\d+)?)\)?\s*acres?\b", t, re.I):
        sqft = float(m.group(1)) * SQFT_PER_ACRE
        v = str(int(sqft)) if sqft.is_integer() else str(sqft)
        labels.setdefault(v, f"{v} square feet (from '{m.group(0)}')")
    return sorted(labels, key=float), labels


SCREENS = {
    # qid: (instruction, true-criterion, false-criterion). One judgment each.
    "4": ("Does `pg` state that multi-family housing is allowed in any district?",
          "multi-family housing named as an allowed use", "no mention of multi-family housing"),
    "5": ("Does `pg` state that apartments above commercial uses or mixed-use buildings are allowed?",
          "residential use above or with commercial use allowed", "no mention of mixed use"),
    "6": ("Does `pg` state that conversion of a building to multi-family housing is allowed?",
          "conversion to multi-family named as allowed", "no mention of conversion"),
    "8": ("Does `pg` state that attached single-family houses or townhouses are allowed?",
          "townhouses or attached houses named as allowed", "no mention of attached housing"),
    "9": ("Does `pg` state provisions for age-restricted or senior housing?",
          "senior, elderly, or age-restricted housing rules", "no mention of age-restricted housing"),
    "11": ("Does `pg` state that accessory or in-law apartments are allowed?",
           "accessory apartments named as allowed", "no mention of accessory apartments"),
    "13": ("Does `pg` state provisions for cluster development, planned unit development, or flexible zoning?",
           "cluster, PUD, or flexible zoning provisions", "no mention of those tools"),
    "14": ("Does `pg` state provisions for cluster development, planned unit development, or flexible zoning?",
           "cluster, PUD, or flexible zoning provisions", "no mention of those tools"),
    "17": ("Does `pg` state mandates or incentives for affordable housing?",
           "affordable housing mandates or incentives", "no mention of affordable housing"),
    "20": ("Does `pg` state a cap on residential permits or require project phasing?",
           "permit caps or phasing rules", "no mention of caps or phasing"),
    "21": ("Does `pg` define lot area or explain how lot size is calculated?",
           "definition of lot area or lot-size calculation", "no mention of lot area"),
    "28": ("Does `pg` give minimum lot sizes in square feet or acres?",
           "lot size numbers for a district", "no lot size numbers"),
    "2": ("Does `pg` list the zoning districts of the municipality?",
          "a list of district names", "no district list"),
    "22": ("Does `pg` give frontage or lot-width minimums in feet?",
           "frontage or lot width numbers", "no frontage numbers"),
    "17w": ("Does `pg` require developers to include affordable housing in projects?",
            "a requirement to include affordable units", "no such requirement"),
    "30": ("Does `pg` describe steps in the approval process for a building project?",
           "approval steps for a project", "no approval steps"),
    "31": ("Does `pg` name boards or agencies that must approve a building project?",
           "reviewing boards or agencies", "no boards named"),
    "32": ("Does `pg` require public hearings for multi-family residential projects?",
           "hearing requirements for multi-family projects", "no hearing requirements"),
    "34": ("Does `pg` give a waiting time or deadline in days for government review?",
           "review time stated in days", "no review times"),
}


def screen_pass(chunks: list[dict], questions: list[dict], key: str,
                live: bool) -> tuple[dict[str, list[dict]], int]:
    """Batches of 5 pages per request, one Noul per (question, page).

    Each question names its own page key, so answers stay separate.
    Returns hits per qid; no-hits questions skip the detail pass.
    """
    BATCH = 5
    hits: dict[str, list[dict]] = {q["qid"]: [] for q in questions}
    spent = 0
    for bi in range(0, len(chunks), BATCH):
        batch = chunks[bi:bi + BATCH]
        state = {"town": TOWN}
        qs = {}
        for i, ch in enumerate(batch):
            state[f"pg{i}"] = f"[article {ch['art']} page {ch['page']}] " + ch["text"]
            for q in questions:
                instr, t, f_ = SCREENS[q["qid"]]
                qs[f"s_{q['qid']}_p{i}"] = {
                    "type": "noul",
                    "instructions": instr.replace("`pg`", f"`pg{i}`"),
                    "criteria": {"true": t, "false": f_}}
        logf = LOG_DIR / f"{TOWN}_screen_b{bi // BATCH}.json"
        if not live:
            continue
        try:
            resp = call({"model": MODEL, "state": state, "questions": qs}, key)
        except Exception as e:  # log the miss, keep going, no retry spend
            LOG_DIR.mkdir(exist_ok=True)
            logf.write_text(json.dumps({"status": "http-error",
                                        "error": str(e)[:200]}, indent=2))
            continue
        u = resp.get("usage", {})
        spent += u.get("input_tokens", 0) + u.get("output_tokens", 0)
        ans = resp.get("answers", {})
        probs: dict[str, float | None] = {}
        for q in questions:
            for i, ch in enumerate(batch):
                p = ans.get(f"s_{q['qid']}_p{i}", {}).get("noul")
                probs[f"{q['qid']}@art{ch['art']}p{ch['page']}"] = p
                if p is not None and p >= 0.5:
                    hits[q["qid"]].append({"art": ch["art"], "page": ch["page"],
                                           "prob": round(p, 3)})
        LOG_DIR.mkdir(exist_ok=True)
        logf.write_text(json.dumps({"status": "ok",
                                    "batch": [f"art{c['art']}p{c['page']}" for c in batch],
                                    "probs": probs, "usage": u}, indent=2))
        if spent > TOKEN_CAP:
            print("token cap reached in screen pass, stopping")
            break
    for qid in hits:
        hits[qid].sort(key=lambda h: h["prob"], reverse=True)
    return hits, spent


def detail_binary(q: dict, chunks: list[dict], key: str, live: bool) -> tuple[dict, int]:
    state = {"town": TOWN, "question": q["detail"],
             "background": q["background"]}
    for i, h in enumerate(chunks[:6]):
        f = MD_DIR / f"art_{h['art']}.md"
        state[f"hit_{i}_art{h['art']}_p{h['page']}"] = excerpt(f, h)
    nq = f"Is the answer yes: {q['detail'][:400]}"
    body = {"model": MODEL, "state": state, "questions": {
        "answer": {"type": "noul", "instructions": nq,
                   "criteria": {"true": "the excerpts state the use or rule is allowed or required",
                                "false": "the excerpts are silent or state it is not allowed"}}}}
    logf = LOG_DIR / f"{TOWN}_q{q['qid']}_binary.json"
    if not live:
        return {"status": "dry-run", "logged_to": str(logf)}, 0
    resp = call(body, key)
    u = resp.get("usage", {})
    spent = u.get("input_tokens", 0) + u.get("output_tokens", 0)
    out = {"status": "ok", "qid": q["qid"], "question": q["detail"][:120],
           "scope": [f"art{h['art']}_p{h['page']}" for h in chunks[:6]],
           "prob_yes": resp["answers"]["answer"]["noul"],
           "request": body, "response": resp}
    LOG_DIR.mkdir(exist_ok=True)
    logf.write_text(json.dumps(out, indent=2))
    return out, spent


def excerpt(f: Path, h: dict) -> str:
    text = f.read_text()
    m = re.search(rf"(?m)^### Page {h['page']}\s*$", text)
    if not m:
        return text[:4000]
    return text[m.end():m.end() + 4000]


def detail_lotsize(key: str, live: bool) -> tuple[list[dict], int]:
    """Q28: per-district Choice, section-scoped to that district's article."""
    results, spent = [], 0
    for art, abb in DISTRICT_ARTICLES.items():
        label = f"{abb} ({DISTRICT_NAMES[abb]})"
        text = (MD_DIR / f"art_{art}.md").read_text()
        bulk = text[text.find("Bulk Regulations"):] if "Bulk Regulations" in text else text
        cands, labels = screen_candidates(bulk[:8000])
        cands = [c for c in cands if float(c) >= 1000]  # lot areas only
        logf = LOG_DIR / f"{TOWN}_q28_{abb}.json"
        if not cands:
            out = {"status": "no-candidates", "district": label, "scope": f"art{art}"}
            LOG_DIR.mkdir(exist_ok=True)
            logf.write_text(json.dumps(out, indent=2))
            results.append(out)
            continue
        body = {"model": MODEL, "state": {
            "town": TOWN, "district": label, "bulk_text": bulk[:6000],
            "candidates": cands}, "questions": {
            "row_present": {"type": "noul", "instructions":
                f"Does `bulk_text` give a minimum lot size for {label}?"},
            "min_lot": {"type": "choice", "instructions":
                f"Which candidate is the minimum lot size in square feet for single-family dwellings in {label}? Read `bulk_text`; acre phrases convert at 43560.",
                "criteria": {f"v{c}": labels[c] for c in cands}}}}
        if not live:
            results.append({"status": "dry-run", "district": label})
            continue
        resp = call(body, key)
        u = resp.get("usage", {})
        spent += u.get("input_tokens", 0) + u.get("output_tokens", 0)
        a = resp.get("answers", {})
        val = a["min_lot"]["choice"][1:]
        out = {"status": "ok", "district": label, "scope": f"art{art}",
               "row_present": a["row_present"]["noul"], "choice": val,
               "probs": a["min_lot"]["probabilities"],
               "confidence": a["min_lot"]["confidence"],
               "request": body, "response": resp}
        LOG_DIR.mkdir(exist_ok=True)
        logf.write_text(json.dumps(out, indent=2))
        results.append({k: out[k] for k in
                        ("status", "district", "row_present", "choice", "confidence")})
    return results, spent


def detail_numeric(q: dict, hits: list[dict], key: str, live: bool) -> tuple[dict, int]:
    state = {"town": TOWN, "question": q["detail"], "background": q["background"]}
    pool = ""
    for i, h in enumerate(hits[:6]):
        pool += excerpt(MD_DIR / f"art_{h['art']}.md", h)[:2500] + "\n"
    cands, labels = screen_candidates(pool)
    cands = [c for c in cands if float(c) < 1000]  # counts/days, not areas
    logf = LOG_DIR / f"{TOWN}_q{q['qid']}_numeric.json"
    if not cands:
        out = {"status": "no-candidates", "qid": q["qid"]}
        LOG_DIR.mkdir(exist_ok=True)
        logf.write_text(json.dumps(out, indent=2))
        return out, 0
    state["evidence"] = pool[:8000]
    body = {"model": MODEL, "state": state, "questions": {
        "answer": {"type": "choice", "instructions":
                   f"Which candidate answers this: {q['detail'][:400]} Read `evidence`.",
                   "criteria": {f"v{c}": labels[c] for c in cands[:20]}}}}
    if not live:
        return {"status": "dry-run", "qid": q["qid"], "candidates": cands[:20]}, 0
    resp = call(body, key)
    u = resp.get("usage", {})
    spent = u.get("input_tokens", 0) + u.get("output_tokens", 0)
    a = resp["answers"]["answer"]
    out = {"status": "ok", "qid": q["qid"], "question": q["detail"][:120],
           "scope": [f"art{h['art']}_p{h['page']}" for h in hits[:6]],
           "choice": a["choice"][1:], "probs": a["probabilities"],
           "confidence": a["confidence"], "request": body, "response": resp}
    LOG_DIR.mkdir(exist_ok=True)
    logf.write_text(json.dumps(out, indent=2))
    return {k: out[k] for k in ("status", "qid", "choice", "confidence")}, spent


def detail_district_count(key: str, live: bool) -> tuple[dict, int]:
    """Q2: count from the Article III district list, Jev picks the total."""
    text = (MD_DIR / "art_1088.md").read_text()
    m = re.search(r"3\.1 Districts\.(.*?)(?=3\.2 Map\.)", text, re.S)
    listing = m.group(1).strip()[:4000] if m else text[:4000]
    opts = [str(n) for n in range(14, 27)]
    body = {"model": MODEL, "state": {"town": TOWN, "district_list": listing},
            "questions": {"count": {"type": "choice", "instructions":
                "How many zoning districts does `district_list` name, including overlays? Count each named district once.",
                "criteria": {f"v{n}": f"{n} districts" for n in opts}}}}
    logf = LOG_DIR / f"{TOWN}_q2_count.json"
    if not live:
        return {"status": "dry-run", "qid": "2"}, 0
    resp = call(body, key)
    u = resp.get("usage", {})
    spent = u.get("input_tokens", 0) + u.get("output_tokens", 0)
    a = resp["answers"]["count"]
    out = {"status": "ok", "qid": "2", "choice": a["choice"][1:],
           "probs": a["probabilities"], "confidence": a["confidence"],
           "request": body, "response": resp}
    LOG_DIR.mkdir(exist_ok=True)
    logf.write_text(json.dumps(out, indent=2))
    return {k: out[k] for k in ("status", "qid", "choice", "confidence")}, spent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--screen-only", action="store_true")
    ap.add_argument("--detail-only", action="store_true")
    args = ap.parse_args()
    key = load_key() if args.live else "dry-run"
    questions = load_questions()
    chunks = load_chunks()
    print(f"town={TOWN} questions={len(questions)} chunks={len(chunks)}")
    print(f"md tokens (converter count): 117971")
    report: dict = {"town": TOWN, "live": args.live, "binaries": [],
                    "lotsize": [], "numerics": [], "count": None}
    spent = 0
    if not args.detail_only:
        hits, s = screen_pass(chunks, questions, key, args.live)
        spent += s
        (LOG_DIR).mkdir(exist_ok=True)
        (LOG_DIR / f"{TOWN}_screen_hits.json").write_text(
            json.dumps(hits, indent=2))
        print(f"screen spent={s} hits=" +
              json.dumps({k: len(v) for k, v in hits.items()}))
    else:
        hfile = LOG_DIR / f"{TOWN}_screen_hits.json"
        hits = json.loads(hfile.read_text()) if hfile.exists() else {}
    if not args.screen_only:
        for q in questions:
            if q["qtype"] == "Lot Size":
                continue  # handled below (Q28), section-scoped
            if q["qid"] == "2":
                continue  # handled below (district count)
            hh = hits.get(q["qid"], [])
            if not hh:
                out = {"status": "no-hits", "qid": q["qid"]}
                (LOG_DIR / f"{TOWN}_q{q['qid']}_nohits.json").write_text(
                    json.dumps(out, indent=2))
                (report["binaries" if q["qtype"] == "Binary" else "numerics"]
                 .append(out))
                continue
            if q["qtype"] == "Binary":
                out, s = detail_binary(q, hh, key, args.live)
                report["binaries"].append(
                    {k: out.get(k) for k in ("status", "qid", "prob_yes", "scope")}
                    if isinstance(out, dict) else out)
            else:
                out, s = detail_numeric(q, hh, key, args.live)
                report["numerics"].append(out)
            spent += s
            if spent > TOKEN_CAP:
                print("token cap reached, stopping")
                break
        lots, s = detail_lotsize(key, args.live)
        spent += s
        report["lotsize"] = lots
        cnt, s = detail_district_count(key, args.live)
        spent += s
        report["count"] = cnt
    report["total_tokens"] = spent
    print(json.dumps(report, indent=2)[:4000])


if __name__ == "__main__":
    main()
