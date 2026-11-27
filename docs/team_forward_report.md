# Týmové modely v2 — potvrzení dopředu (sezóna 2026-27)

Plán `docs/models_v2_plan.md`, sekce 5 a dodatek V2-2. Prvních 300 zápasů od 11. 10. 2026 (2026-10-11 až 2026-11-25) s uloženou predikcí verze 1 i 2; obě se zapsaly jednou před zápasem a žádná verze tyto zápasy předtím neviděla. Vygenerováno skriptem `scripts/report_team_forward.py`; ručně se needituje.

## Verdikt

Zisk = ztráta verze 1 − ztráta verze 2 (kladný = verze 2 je lepší); bootstrap 95 %, seed 17, 10 000, herní dny.

| trh | řádků | herních dnů | ztráta v1 | ztráta v2 | zisk | 95% interval | verze 2 |
|---|---|---|---|---|---|---|---|
| střely týmu (S-T) | 600 | 45 | 3,1346 | 3,1352 | -0,0006 | -0,0095 až 0,0085 | **nerozhodnuto** |
| tresty týmu (T-T) | 600 | 45 | 0,5926 | 0,5933 | -0,0007 | -0,0048 až 0,0033 | **nerozhodnuto** |

## Síla testu a nulový efekt

500 simulovaných sérií na stejných zápasech. *Falešný poplach*: pravdou je verze 1. *Síla*: pravdou je verze 2.

| trh | falešný poplach | síla |
|---|---|---|
| S-T | 0,2 % | 27,8 % |
| T-T | 0,4 % | 13,0 % |

## Úroveň (popis)

| | verze 1 | verze 2 | skutečnost |
|---|---|---|---|
| střely týmu, průměr | 26,86 | 26,62 | 27,09 |
| tresty týmu, „více než 3,5“ | 42,9 % | 42,4 % | 43,3 % |
