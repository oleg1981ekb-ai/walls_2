"""Запуск этапов по номерам. Примеры:
  python run_all.py 1-3          модель стен, сверка размеров, флаги
  python run_all.py 4 --freeze   применить решения и зафиксировать стены v1.0
  python run_all.py 6-8          проёмы, контуры, типы
  python run_all.py 9-11         решения по помещениям, выдача, проверка по эталону
  python run_all.py 1-7          авто: этап 4 идёт с auto-freeze (forced), если
                                 диапазон включает 4 и этап ≥6, а --freeze не задан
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
from walls_2.common import OUT

AUTO_FREEZE_COMMENT = "run_all auto-freeze (TASK 10): step 6+ requested, forced dry-run freeze"


def _argv_comment():
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--comment" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--comment="):
            return a.partition("=")[2]
    return None


def _step4(auto_freeze=False):
    freeze = auto_freeze or "--freeze" in sys.argv
    force = auto_freeze or "--force" in sys.argv
    comment = _argv_comment()
    if auto_freeze and not comment:
        comment = AUTO_FREEZE_COMMENT
    return s4_apply.run(freeze=freeze, force=force, comment=comment)


STEPS = {"1": s1_walls.run, "2": s2_dimcheck.run, "3": s3_flags.run,
         "4": lambda: _step4(False),
         "6": s6_openings.run, "7": s7_contours.run, "8": lambda: (s8_classify.run(), s8b_type_review.run()),
         "9": s9_apply.run, "10": s10_export.run, "11": s11_validate.run}

if __name__ == "__main__":
    arg = next((a for a in sys.argv[1:] if not a.startswith("--")), "1-3")
    lo, _, hi = arg.partition("-")
    steps = [n for n in range(int(lo), int(hi or lo) + 1) if str(n) in STEPS]
    auto_freeze = 4 in steps and any(s >= 6 for s in steps) and "--freeze" not in sys.argv
    if auto_freeze:
        print("auto-freeze: этап 4 будет выполнен с --freeze --force "
              "(диапазон включает этап ≥6; ручных решений может не быть — LOCK forced=true)")
    for n in steps:
        if n >= 6 and not (OUT / "walls_v1.0.json").is_file():
            print(f"ОШИБКА: этап {n} требует out/walls_v1.0.json — запустите диапазон, "
                  "включающий этап 4 (сработает auto-freeze), или отдельно: "
                  "python3 -m walls_2.s4_apply --freeze --force --comment \"...\"")
            sys.exit(1)
        print(f"--- этап {n}")
        if n == 4:
            _step4(auto_freeze)
        else:
            STEPS[str(n)]()
