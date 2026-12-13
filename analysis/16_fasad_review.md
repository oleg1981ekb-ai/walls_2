# 77 стен c3 (фасад) — HTML review (100% manual)

Скрипт: scripts/16_fasad_review.py. Производственный код (src/) не менялся — инъекция клавиатуры (j/k/1/2/a) сделана пост-обработкой HTML внутри скрипта 16 (в шаблоне review.PAGE клавиатуры не было).

## Counts
- total: 77
- by_mm: 120:3, 180:18, 200:11, 360:29, 400:16
- by_orient: v=14, h=63
- avg_angle: 30.7, avg_std: 19.2, avg_density: 6.36e-05, avg_lw: 0.30
- HTML: out/fasad_review.html, crops: 77 (out/crop_*.png)

## Как пройти
1. Открыть out/fasad_review.html.
2. j / k — следующая/предыдущая карточка; 1 — выбрать «фасад» для текущей; 2 — «не фасад»; a — все карточки «фасад».
3. «Скачать решения» → fasad_review_decisions.json; положить input/reviews/fasad_decisions.json; прислать готово.

## Что смотреть
- периметр = фасад; внутри = не фасад; сомневаешься → не фасад.

## После
- TASK 17 apply only фасад; не-фасад вернуть в пул TASK 18.

## Gates
- pytest 51 passed, skipped 0, ruff check . clean, make ai-smoke OK, verify_journal out/stage_1 PASS, verify_release R1-R8 PASS, rooms_final.json 76 комнат.
