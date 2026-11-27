#!/usr/bin/env python3
"""The candidate of the edge ladder, look after 300 tips
(docs/edge_ladder_plan.md, section 7): the first 300 settled tips of
"edge >= 10 %, 1 per game" from 6. 11. 2026 on, ROI at the simulated
Tipsport price with its 95 % interval, and the plan's rule - stop when the
whole interval is below zero, otherwise continue. Writes
docs/edge_arm_look300.md once.

Usage:
    python scripts/report_edge_arm.py --check     # only how many tips so far, no result
    python scripts/report_edge_arm.py             # the look (refuses before 300 tips)
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nhl_tool import edge_ladder as el
from nhl_tool.config import load_config, resolve_db_path
from nhl_tool.db import connect
from nhl_tool.stats import N_BOOT, SEED, roi_ci
from nhl_tool.team_model import boot_counts

OUT = ROOT / "docs" / "edge_arm_look300.md"
SIMS = 2000


def cz(x, d=1):
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def stop_share(s, truth: str) -> float:
    """Share of simulated series of these tips in which the rule would stop
    (whole interval below zero): outcomes from the market or the model."""
    p = s["p_consensus" if truth == "market" else "p_model"].to_numpy(float)
    gain = s["sim_tipsport_price"].to_numpy(float) - 1.0
    day_idx, counts = boot_counts(s["game_date"].to_numpy(), n_boot=N_BOOT, seed=SEED)
    n_day = np.bincount(day_idx, minlength=counts.shape[1]).astype(float)
    rng = np.random.default_rng(SEED)
    hits = 0
    for _ in range(SIMS):
        y = np.where(rng.random(len(p)) < p, gain, -1.0)
        boots = (counts @ np.bincount(day_idx, weights=y, minlength=counts.shape[1])) / (counts @ n_day)
        hits += np.percentile(boots, 97.5) < 0
    return hits / SIMS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="print the count only")
    args = ap.parse_args()
    conn = connect(resolve_db_path(load_config()))
    picks = el.arm(el.load_tips(conn))
    settled = picks[picks["settled"]].sort_values(["game_date", "game_id"]).reset_index(drop=True)
    if args.check:
        print(f"kandidat: vyhodnocenych tipu {len(settled)} z {el.ARM_LOOK} | cekaji {len(picks) - len(settled)} | "
              f"pohled {'HOTOV' if OUT.exists() else ('NA RADE' if len(settled) >= el.ARM_LOOK else 'jeste ne')}")
        return
    if OUT.exists():
        print(f"{OUT.relative_to(ROOT)} uz existuje - pohled po 300 tipech se dela jen jednou.")
        sys.exit(1)
    if len(settled) < el.ARM_LOOK:
        print(f"jen {len(settled)} vyhodnocenych tipu z {el.ARM_LOOK} - na pohled je brzy.")
        sys.exit(1)
    s = settled.head(el.ARM_LOOK)
    roi, lo, hi = roi_ci(s)
    stop = hi < 0
    st_market, st_model = stop_share(s, "market"), stop_share(s, "model")
    first, last = s["game_date"].min(), s["game_date"].max()
    print(f"kandidat: {len(s)} tipu ({first} az {last}, {s['game_date'].nunique()} dnu) | ROI {roi * 100:+.1f} % "
          f"[{lo * 100:+.1f}, {hi * 100:+.1f}] | vyhry {(s['outcome'] == 'win').mean() * 100:.1f} % | slib "
          f"{s['ev'].mean() * 100:+.1f} % | {'KONEC' if stop else 'pokracovat'} | zastavilo by: pravdou trh "
          f"{st_market:.3f}, pravdou model {st_model:.3f}")
    out = ["# Kandidát „≥ 10 %, 1 na zápas“ — pohled po 300 tipech\n",
           f"Plán `docs/edge_ladder_plan.md`, sekce 7. Prvních {len(s)} vyhodnocených tipů kandidáta od 6. 11. 2026 "
           f"({first} až {last}, {s['game_date'].nunique()} herních dnů), vyhodnocení za 60 minut, výnos za "
           "simulovaný kurz Tipsportu. Vygenerováno skriptem `scripts/report_edge_arm.py`; ručně se needituje.\n",
           f"## Výsledek: {'konec — celý interval je pod nulou' if stop else 'pokračovat — interval není celý pod nulou'}\n",
           "| tipů | výhry | model sliboval | trh čekal | průměrný slib | ROI | 95% interval |",
           "|---|---|---|---|---|---|---|",
           f"| {len(s)} | {cz((s['outcome'] == 'win').mean() * 100)} % | {cz(s['p_model'].mean() * 100)} % | "
           f"{cz(s['p_consensus'].mean() * 100)} % | {cz(s['ev'].mean() * 100)} % | **{cz(roi * 100)} %** | "
           f"{cz(lo * 100)} až {cz(hi * 100)} % |",
           f"\nBootstrap 95 %, seed 17, 10 000, převzorkují se herní dny. Simulace ({SIMS} sérií stejných tipů a kurzů): "
           f"pravidlo by test zastavilo v {cz(st_market * 100)} % sérií, když má pravdu trh, a v {cz(st_model * 100)} %, "
           "když má pravdu model.\n",
           "Pohled o ničem dalším nerozhoduje: verdikt přijde až po posledním dni základní části a i „podpořeno“ "
           "by znamenalo jen test za skutečné kurzy Tipsportu, ne sázení."]
    OUT.write_text("\n".join(out) + "\n")
    print(f"zapsano {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
