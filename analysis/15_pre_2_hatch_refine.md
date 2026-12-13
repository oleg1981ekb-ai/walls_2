# TASK 15-pre-2 — Hatch refine (3 fix + legend matching)

VERDICT: ГРЯЗНАЯ → STOP окончательно (production v2.6.0 = финал, классификация в бэклог)
Формальный счётчик §8: кластеров 5 ∈ [4,6] PASS; по существу: matched 2/4, unknown 52% → FAIL.

## Fixes
1. Curve segments: 4685 fill=False кривых → сегменты pts[i]→pts[i+1];
   angle_mean/std циркулярно по сегментам, вес = длина. Всего 72438 сегментов (с lines).
2. Inset bbox: inset_normal=min(2.5pt, 0.35·толщина_pt), inset_length=2.5pt.
   Буквальные 2.5pt×2 инвертируют стены 100мм=2.84pt — поэтому cap (отклонение от буквы).
3. Spacing только при angle_std<15°: валиден у 239/641 паттерн-стен (было 80 пуст из 1268);
   у остальных None (mixed), хвоста 612мм больше нет (max avg по кластерам 155мм).
4. Legend matching: «Условные обозначения» найдена; эталоны из swatch-полос
   (tight-бокс x0−92..x0−10, ±5pt от центра строки — широкий бокс ловил размерные риски).
   Пороги: high d≤0.35, med d≤0.55, иначе unknown; KMeans — своя реализация на numpy
   (sklearn отсутствует), seed=42.

## Counts
- С паттерном: 641 (было 1234); none/dominant: 627. Inset+центр сегмента бьёт по тонким:
  100мм: 202/271 none; 120мм: 174/227 none; 400мм: 31/93 none.
- Elbow (patterned): K2=117.9 K3=87.3 K4=72.9 K5=67.5 K6=59.0 K7=48.7 — явного колена нет.
- KMeans K=4 (patterned) + 0=none → 5 кластеров: 0:627, 1:119, 2:216, 3:77, 4:229.
- Центроиды (avg angle/std/spacing/density/lw):
  c1: 93.6°/26.8/154.9/1.2e-4/0.754 · c2: 45.4°/5.5/44.6/3.5e-4/0.245
  c3: 30.7°/19.2/37.7/6.4e-5/0.298 · c4: 42.9°/29.5/62.5/2.9e-4/0.357

## Legend эталоны (tight box)
- fasad (n=35): angle=50.6 std=21.8 spacing=None density=3.4e-5 lw=0.37
- monolith (n=165): angle=34.3 std=27.1 spacing=None density=1.6e-4 lw=0.49
- gazobeton (n=84): angle=20.0 std=47.0 spacing=None density=8.3e-5 lw=0.68
- brick (n=23): angle=16.3 std=32.5 spacing=None density=2.3e-5 lw=0.69

## Matched
- cluster 3 → fasad (high, d=0.238, n=77); cluster 4 → monolith (high, d=0.261, n=229)
- cluster 1 → gazobeton (low, d=0.669) → unknown (n=119)
- cluster 2 → brick (low, d=1.204) → unknown (n=216), хотя сам кластер чистый (std=5.5°):
  эталон brick загрязнён рамкой полосы (n=23, длина-вес по горизонталям).
- unknown total: 335/641 = 52% паттерн-стен; confidence: high=933 (вкл. none), med=0, low=335.

## Gate V2d (жёсткий)
- 4 ≤ N_clusters ≤ 6: да (5) — формально PASS, но при фиксированном K это тавтология.
- matched 4 типа: нет (2/4) → по существу ГРЯЗНАЯ.
- VERDICT: ГРЯЗНАЯ → STOP окончательно. 15-pre-3 не будет (1 итерация по заданию).

## Почему STOP, а не TASK 15
- 52% паттерн-стен вне легенды + доминанта none раздута тонкими стенами
  (критерий «центр сегмента в inset-bbox» теряет штрихи тонких стен).
- След. шаг если возвращаться когда-нибудь: сегмент∩bbox вместо центра сегмента +
  эталоны без рамки swatch. Сейчас — бэклог.

## Визуальная проверка
50_all_clusters.png; 51_dominant.png; 52_cluster_1..4.png; 53_legend_match.png;
54_unknown.png; 55_confidence.png (high/med/low).

## Артефакты / Gates
out/walls_hybrid/: walls_1268_hatch_features_v2.csv, clusters_v2_summary.csv (gitignored).
ruff PASS; pytest 51 passed/0 skipped; ai-smoke PASS; verify V1-V6/R1-R8 PASS;
v1 rooms_final=76 цел; git diff src/ пуст; freshness — после коммита+fingerprint.
