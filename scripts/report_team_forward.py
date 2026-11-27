#!/usr/bin/env python3
"""Forward confirmation of the team models v2 (docs/models_v2_plan.md,
section 5 and amendment V2-2): the first 300 games from 11. 10. 2026 with
both stored predictions, version 1 against version 2 with the same loss as
on 2025-26. The predictions were written once before each game; nothing is
refitted. Writes docs/team_forward_report.md.

Usage:
    python scripts/report_team_forward.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from report_team_v2 import SIMS, cz, gain_row, pct, sim_bands, sim_counts
from nhl_tool import team_model as tm
from nhl_tool import team_v2 as t2
from nhl_tool.config import load_config, resolve_db_path
from nhl_tool.db import connect

V1 = ROOT / "models" / "naive_team.json"
CAL = ROOT / "models" / "naive_team_tt_cal.json"
V2 = ROOT / "models" / "team_v2.json"
OUT = ROOT / "docs" / "team_forward_report.md"
START, N_GAMES = "2026-10-11", 300


def sample(conn) -> pd.DataFrame:
    df = pd.read_sql_query(
        """SELECT game_id, team_id, market, game_date, mu, mu_v2, actual_60 FROM team_predictions
           WHERE game_date >= ? AND mu_v2 IS NOT NULL AND actual_60 IS NOT NULL""", conn, params=(START,))
    full = df.groupby("game_id").size()
    games = (df[df["game_id"].isin(full[full == 4].index)][["game_id", "game_date"]].drop_duplicates()
             .sort_values(["game_date", "game_id"]).head(N_GAMES))
    assert len(games) == N_GAMES, f"only {len(games)} complete games"
    return df[df["game_id"].isin(games["game_id"])].sort_values(["game_date", "game_id", "team_id"]).reset_index(drop=True)


def main():
    const = json.loads(V1.read_text())["families"]
    cal_v1 = t2.as_cal(json.loads(CAL.read_text())["lines"])
    v2 = json.loads(V2.read_text())
    cal_v2 = t2.as_cal(v2["penalties"]["cal"])
    conn = connect(resolve_db_path(load_config()))
    df = sample(conn)
    rng = np.random.default_rng(17)
    first, last = df["game_date"].min(), df["game_date"].max()

    s = df[df["market"] == "S-T"].reset_index(drop=True)
    y = s["actual_60"].to_numpy()
    mu1, mu2 = s["mu"].to_numpy(), s["mu_v2"].to_numpy()
    k1, k2 = const["shots"]["k_team"], v2["shots"]["k"]
    di, ct = tm.boot_counts(s["game_date"].to_numpy())
    l1, l2 = -tm.nb_logpmf(y, mu1, k1), -tm.nb_logpmf(y, mu2, k2)
    st = gain_row("S-T", l1 - l2, di, ct)
    st.update(loss1=float(l1.mean()), loss2=float(l2.mean()), n=len(y), days=ct.shape[1],
              m1=float(mu1.mean()), m2=float(mu2.mean()), obs=float(y.mean()),
              null=sim_counts(mu1, k1, mu2, k2, "a", di, ct, rng), power=sim_counts(mu1, k1, mu2, k2, "b", di, ct, rng))

    p = df[df["market"] == "T-T"].reset_index(drop=True)
    yp = p["actual_60"].to_numpy()
    lines = list(cal_v1)
    over = (yp[:, None] > np.array(lines)[None, :]).astype(float)
    p1, p2 = t2.tt_probs(p["mu"].to_numpy(), cal_v1), t2.tt_probs(p["mu_v2"].to_numpy(), cal_v2)
    di2, ct2 = tm.boot_counts(np.tile(p["game_date"].to_numpy(), len(lines)))
    b1, b2 = t2.bern_loss(p1, over), t2.bern_loss(p2, over)
    tt = gain_row("T-T", b1 - b2, di2, ct2)
    tt.update(loss1=float(b1.mean()), loss2=float(b2.mean()), n=len(yp), days=ct2.shape[1],
              m1=float(p1[:, 0].mean()), m2=float(p2[:, 0].mean()), obs=float(over[:, 0].mean()),
              null=sim_bands(p1, p2, "a", di2, ct2, rng), power=sim_bands(p1, p2, "b", di2, ct2, rng))

    def verdict(r):
        return "potvrzena" if r["lo"] > 0 else "horší" if r["hi"] < 0 else "nerozhodnuto"

    for r in (st, tt):
        print(f"{r['name']}: n={r['n']} dnu={r['days']} | ztrata v1 {r['loss1']:.4f} v2 {r['loss2']:.4f} | zisk {r['gain']:+.4f} "
              f"[{r['lo']:+.4f}, {r['hi']:+.4f}] | {verdict(r)} | falesny poplach {r['null']:.3f} | sila {r['power']:.3f} | "
              f"prumer v1 {r['m1']:.3f} v2 {r['m2']:.3f} skutecnost {r['obs']:.3f}")

    out = ["# Týmové modely v2 — potvrzení dopředu (sezóna 2026-27)\n",
           f"Plán `docs/models_v2_plan.md`, sekce 5 a dodatek V2-2. Prvních {N_GAMES} zápasů od 11. 10. 2026 "
           f"({first} až {last}) s uloženou predikcí verze 1 i 2; obě se zapsaly jednou před zápasem a žádná verze tyto "
           "zápasy předtím neviděla. Vygenerováno skriptem `scripts/report_team_forward.py`; ručně se needituje.\n",
           "## Verdikt\n",
           "Zisk = ztráta verze 1 − ztráta verze 2 (kladný = verze 2 je lepší); bootstrap 95 %, seed 17, 10 000, herní dny.\n",
           "| trh | řádků | herních dnů | ztráta v1 | ztráta v2 | zisk | 95% interval | verze 2 |",
           "|---|---|---|---|---|---|---|---|"]
    for r, label in ((st, "střely týmu (S-T)"), (tt, "tresty týmu (T-T)")):
        out.append(f"| {label} | {r['n']} | {r['days']} | {cz(r['loss1'])} | {cz(r['loss2'])} | {cz(r['gain'])} | "
                   f"{cz(r['lo'])} až {cz(r['hi'])} | **{verdict(r)}** |")
    out += ["\n## Síla testu a nulový efekt\n",
            f"{SIMS} simulovaných sérií na stejných zápasech. *Falešný poplach*: pravdou je verze 1. *Síla*: pravdou je verze 2.\n",
            "| trh | falešný poplach | síla |", "|---|---|---|",
            f"| S-T | {pct(st['null'])} | {pct(st['power'])} |", f"| T-T | {pct(tt['null'])} | {pct(tt['power'])} |",
            "\n## Úroveň (popis)\n",
            "| | verze 1 | verze 2 | skutečnost |", "|---|---|---|---|",
            f"| střely týmu, průměr | {cz(st['m1'], 2)} | {cz(st['m2'], 2)} | {cz(st['obs'], 2)} |",
            f"| tresty týmu, „více než 3,5“ | {pct(tt['m1'])} | {pct(tt['m2'])} | {pct(tt['obs'])} |"]
    OUT.write_text("\n".join(out) + "\n")
    print(f"zapsano {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
