"""Запуск этапов по номерам. Примеры:
  python run_all.py 1-3          модель стен, сверка размеров, флаги
  python run_all.py 4 --freeze   применить решения и зафиксировать стены v1.0
  python run_all.py 6-8          проёмы, контуры, типы
  python run_all.py 9-11         решения по помещениям, выдача, проверка по эталону
Папка проекта: переменная ROOMS_PROJECT (по умолчанию папка скриптов)."""
import sys

from walls_2 import (
    s1_walls,
    s2_dimcheck,
    s3_flags,
    s4_apply,
    s6_openings,
    s7_contours,
    s8_classify,
    s8b_type_review,
    s9_apply,
    s10_export,
    s11_validate,
)

STEPS = {"1": s1_walls.run, "2": s2_dimcheck.run, "3": s3_flags.run,
         "4": lambda: s4_apply.run(freeze="--freeze" in sys.argv, force="--force" in sys.argv),
         "6": s6_openings.run, "7": s7_contours.run, "8": lambda: (s8_classify.run(), s8b_type_review.run()),
         "9": s9_apply.run, "10": s10_export.run, "11": s11_validate.run}

if __name__ == "__main__":
    arg = next((a for a in sys.argv[1:] if not a.startswith("--")), "1-3")
    lo, _, hi = arg.partition("-")
    for n in range(int(lo), int(hi or lo) + 1):
        if str(n) in STEPS:
            print(f"--- этап {n}")
            STEPS[str(n)]()
