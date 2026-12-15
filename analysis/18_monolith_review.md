# TASK 18 — 234 стен (монолит c4 229 + 5 pool) → HTML review

Status: DONE (production не тронут; PR открыт, не мержен)
Дата: 2026-12-15

## Counts (из файлов, не по памяти)
- c4: 229 (cluster_k5==4, type=monolith в hatch CSV — все 229)
- pool: 5 (V0079, V0263, V0265, V0298, V0695; cluster 3, walls_v1.0 type=null)
- total: 234 unique (dedup verified, пересечений c4∩pool нет)
- by_mm (234): 100×34, 120×29, 180×36, 200×99, 360×21, 400×15
- by_orient (234): v=126, h=108
- avg (234): angle=43.0°, std=29.3°, density=2.84e-04, lw=0.35

## Как пройти (архитектор, ~12 мин)
1. open out/monolith_review.html (двойной клик; статика, интернет не нужен)
2. 234 карточки: radio «монолит» / «не монолит» (name = wall id, Vxxxx/Hxxxx)
3. «Показать JSON» → скопировать → input/reviews/monolith_review_decisions.json
4. Прислать «готово» + total + by action (сколько монолит / не монолит)

## Что смотреть
- монолит = диагональная штриховка (30–45°), толстая стена; периметр или внутренняя несущая
- не монолит = другая штриховка (кирпич/газобетон/фасад) или пусто

## Артефакты
- out/monolith_review.html — 234 карточки (статика Python, JS только showJSON; 0 localStorage/keydown; img loading=lazy)
- out/monolith_crops/crop_{id}.png ×234 — окно 150×150pt, красная bbox стены, серые соседи
- out/walls_hybrid/monolith_234_walls.csv — id,source,mm,orient,c,a,b,angle_mean,angle_std,density,lw_mean (234)
- out/walls_hybrid/monolith_234_summary.csv — c4/pool/total, by_mm, by_orient, avg

## Гейт (для TASK 19)
- ≥80% (187+) монолит → TASK 19 (apply type="монолит")
- <80% → STOP (c4 не монолит, REFINE)

## Deviations
- walls_1268_hatch_features_v2.csv отсутствовал (out/ заменён в TASK 17-fix, walls_hybrid gitignored):
  перегенерирован scripts/15_pre_2_hatch_refine.py (seed=42) — кластеры совпали точно
  {0:627, 1:119, 2:216, 3:77, 4:229}, c3×fasad=77 сверено с TASK 16.
- .gitignore: +out/monolith_crops/, +out/monolith_review.html.
- Production не изменён: walls_v1.0 (1268, 72 фасад), rooms_final=92, MANIFEST — только чтение.
