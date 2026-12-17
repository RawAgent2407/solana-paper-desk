"""Writes summary.json for the dashboard: the paper desk replayed over every recording. Free, offline, PAPER ONLY."""
import glob
import json
import os
import sys
import time
from .config import Config
from .analyze import load_recording, mistakes, counterfactual
from .report import stats


def main(rec_dir="recordings", out="summary.json"):
    cfg = Config()
    files = glob.glob(os.path.join(rec_dir, "*.jsonl"))
    events, runs = [], []
    for f in files:
        ev = load_recording(f)
        events += ev
        runs.append({"file": os.path.basename(f), "tokens": len(ev),
                     "start": min((e.snapshot.received_at for e in ev), default=None)})
    events.sort(key=lambda e: e.snapshot.received_at)
    runs = sorted([r for r in runs if r["start"]], key=lambda r: r["start"])
    dec, port, by_id, mist = mistakes(events, cfg)
    s = stats(port, cfg)
    labels = {}
    for k, v in mist.items():
        for p in v:
            labels.setdefault(round(p, 6), k)
    trades = [{"symbol": t.symbol, "entry_t": t.entry_t, "exit_t": t.exit_t, "size": round(t.size, 2),
               "exit_reason": t.exit_reason, "ret_pct": round(t.ret_pct, 2), "net_pnl": round(t.net_pnl, 4),
               "fees": round(t.fees, 4), "why": labels.get(round(t.net_pnl, 6), "")}
              for t in sorted(port.closed, key=lambda t: t.exit_t)]
    # per recording run: trades that entered during that run's window
    for i, r in enumerate(runs):
        lo = r["start"] or 0
        hi = runs[i + 1]["start"] if i + 1 < len(runs) and runs[i + 1]["start"] else 10**12
        tr = [t for t in trades if lo <= t["entry_t"] < hi]
        r.update(trades=len(tr), net_pnl=round(sum(t["net_pnl"] for t in tr), 4))
    stages = {}
    for d in dec:
        stages[d.stage] = stages.get(d.stage, 0) + 1
    cf = counterfactual(dec, by_id, cfg)
    filt = [{"reason": k, "n": len(v), "avg_ret_pct": round(sum(v) / len(v), 2),
             "win_pct": round(sum(1 for x in v if x > 0) / len(v) * 100, 1)} for k, v in cf.items() if v]
    out_d = {"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "paper_only": True,
             "recordings": len(files), "tokens": len(events), "start_balance": cfg.start_balance,
             "stats": {k: round(v, 4) if isinstance(v, float) else v for k, v in s.items()},
             "decisions_by_stage": stages, "runs": runs, "trades": trades,
             "filter_counterfactual": sorted(filt, key=lambda x: -x["n"])}
    with open(out, "w") as f:
        json.dump(out_d, f, indent=1)
    print(f"summary: {len(files)} recordings, {len(events)} tokens, {s['trades']} trades, net ${s['net_pnl']:.2f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
