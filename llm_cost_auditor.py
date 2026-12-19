#!/usr/bin/env python3
"""Zero-dependency Python CLI for LLM API cost auditing, model price comparison, and endpoint latency benchmarking."""
import argparse, csv, http.client, json, os, statistics, sys, time, urllib.parse
from collections import defaultdict

# USD per 1M tokens: (input_usd, output_usd, cached_input_usd)
MODEL_PRICING = {
    "gpt-4o": (2.50, 10.00, 1.25),
    "gpt-4o-mini": (0.15, 0.60, 0.075),
    "gpt-4.1": (2.00, 8.00, 0.50),
    "gpt-4.1-mini": (0.40, 1.60, 0.10),
    "o3-mini": (1.10, 4.40, 0.55),
    "claude-3-7-sonnet": (3.00, 15.00, 0.30),
    "claude-3-5-haiku": (0.80, 4.00, 0.08),
    "claude-opus-4": (15.00, 75.00, 1.50),
    "gemini-2.5-pro": (1.25, 10.00, 0.31),
    "gemini-2.5-flash": (0.15, 0.60, 0.0375),
    "grok-3": (3.00, 15.00, 0.75),
    "grok-3-mini": (0.30, 0.50, 0.075),
    "deepseek-chat": (0.27, 1.10, 0.07),
    "deepseek-reasoner": (0.55, 2.19, 0.14),
}


def resolve_price(model: str):
    m = (model or "").strip().lower()
    if m in MODEL_PRICING:
        return MODEL_PRICING[m]
    for k, v in MODEL_PRICING.items():
        if k in m:
            return v
    return (2.00, 8.00, 0.50)


def calc_cost(model: str, in_tok: int, out_tok: int, cached_tok: int = 0) -> float:
    pin, pout, pcache = resolve_price(model)
    billable_in = max(0, in_tok - cached_tok)
    return (billable_in * pin + cached_tok * pcache + out_tok * pout) / 1_000_000.0


def load_records(path: str):
    records = []
    if path.endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                records.append({
                    "model": row.get("model", "unknown"),
                    "route": row.get("route") or row.get("endpoint") or "default",
                    "input_tokens": int(row.get("input_tokens") or row.get("prompt_tokens") or 0),
                    "output_tokens": int(row.get("output_tokens") or row.get("completion_tokens") or 0),
                    "cached_tokens": int(row.get("cached_tokens") or 0),
                })
    else:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                usage = obj.get("usage", obj)
                records.append({
                    "model": obj.get("model", "unknown"),
                    "route": obj.get("route") or obj.get("tag") or "default",
                    "input_tokens": int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0),
                    "output_tokens": int(usage.get("output_tokens") or usage.get("completion_tokens") or 0),
                    "cached_tokens": int(usage.get("cached_tokens") or 0),
                })
    return records


def audit_records(records):
    by_model = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0, "cached": 0, "cost": 0.0})
    by_route = defaultdict(lambda: {"calls": 0, "cost": 0.0})
    total_cost = 0.0
    for r in records:
        c = calc_cost(r["model"], r["input_tokens"], r["output_tokens"], r["cached_tokens"])
        total_cost += c
        bm = by_model[r["model"]]
        bm["calls"] += 1
        bm["in"] += r["input_tokens"]
        bm["out"] += r["output_tokens"]
        bm["cached"] += r["cached_tokens"]
        bm["cost"] += c
        br = by_route[r["route"]]
        br["calls"] += 1
        br["cost"] += c
    return {"total_calls": len(records), "total_cost_usd": round(total_cost, 6), "by_model": dict(by_model), "by_route": dict(by_route)}


def cmd_audit(args):
    recs = load_records(args.file)
    res = audit_records(recs)
    if args.json:
        print(json.dumps(res, indent=2))
        return
    print(f"Total calls: {res['total_calls']} | Total estimated spend: ${res['total_cost_usd']:.4f}")
    print("\nBy Model:")
    for m, d in sorted(res["by_model"].items(), key=lambda kv: -kv[1]["cost"]):
        print(f"  {m:22s} calls={d['calls']:5d}  in={d['in']:9d}  out={d['out']:8d}  cost=${d['cost']:.4f}")
    print("\nTop Routes:")
    for rt, d in sorted(res["by_route"].items(), key=lambda kv: -kv[1]["cost"])[:10]:
        pct = (d["cost"] / res["total_cost_usd"] * 100.0) if res["total_cost_usd"] else 0.0
        print(f"  {rt:22s} calls={d['calls']:5d}  cost=${d['cost']:.4f} ({pct:.1f}%)")


def cmd_compare(args):
    rows = []
    for m in MODEL_PRICING:
        per_call = calc_cost(m, args.input_tokens, args.output_tokens, args.cached_tokens)
        rows.append((m, per_call, per_call * args.calls))
    rows.sort(key=lambda x: x[2])
    print(f"Comparison for {args.calls:,} calls ({args.input_tokens} in / {args.output_tokens} out / {args.cached_tokens} cached):")
    for m, pc, tot in rows:
        print(f"  {m:22s} ${pc:.6f}/call   ${tot:10.2f} total")


def cmd_bench(args):
    parsed = urllib.parse.urlparse(args.url)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/v1/chat/completions"
    api_key = os.environ.get(args.api_key_env, "")
    payload = json.dumps({
        "model": args.model,
        "messages": [{"role": "user", "content": args.prompt}],
        "max_tokens": args.max_tokens,
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    conn = cls(host, port, timeout=args.timeout)
    latencies = []
    for i in range(args.runs):
        t0 = time.perf_counter()
        conn.request("POST", path, body=payload, headers=headers)
        resp = conn.getresponse()
        body = resp.read()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(dt_ms)
        print(f"  run {i+1}: HTTP {resp.status} in {dt_ms:.1f} ms ({len(body)} bytes)")
    conn.close()
    if latencies:
        print(f"Summary: min={min(latencies):.1f}ms  p50={statistics.median(latencies):.1f}ms  max={max(latencies):.1f}ms")


def main():
    ap = argparse.ArgumentParser(description="Zero-dependency LLM API cost auditor & latency benchmarker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("audit", help="Audit JSONL or CSV LLM usage logs")
    p1.add_argument("file", help="Path to .jsonl or .csv log file")
    p1.add_argument("--json", action="store_true")
    p1.set_defaults(func=cmd_audit)

    p2 = sub.add_parser("compare", help="Compare cost across 14+ major LLM models")
    p2.add_argument("--input-tokens", type=int, default=2000)
    p2.add_argument("--output-tokens", type=int, default=500)
    p2.add_argument("--cached-tokens", type=int, default=0)
    p2.add_argument("--calls", type=int, default=10000)
    p2.set_defaults(func=cmd_compare)

    p3 = sub.add_parser("bench", help="Benchmark an OpenAI-compatible endpoint with keep-alive")
    p3.add_argument("--url", required=True)
    p3.add_argument("--model", required=True)
    p3.add_argument("--api-key-env", default="OPENAI_API_KEY")
    p3.add_argument("--prompt", default="Reply with OK.")
    p3.add_argument("--max-tokens", type=int, default=16)
    p3.add_argument("--runs", type=int, default=3)
    p3.add_argument("--timeout", type=int, default=30)
    p3.set_defaults(func=cmd_bench)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
