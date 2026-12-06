"""Этап 10. Выдача: Excel по разделам, план с номерами, экспликация.
Номера ставятся в самую просторную точку каждого помещения (pole), поэтому центрируются автоматически.
Результат: out/rooms_count.xlsx и out/plan_numbered.png."""
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFont

from walls_2 import review
from walls_2.common import OUT, cfg, jload, journal

SECTIONS = [("Номера", ["Гостиничный номер"]), ("Санузлы и прихожие", ["Санузел", "Прихожая"]),
            ("Коридоры", ["Коридор"]), ("Лестничное ядро", ["Лестница", "Лифтовый холл"]),
            ("Шахты и вентканалы", ["Шахта", "Вентканал", "Техпомещение"]), ("Не определено", ["не определён"])]
COLORS = {"Гостиничный номер": (0, 90, 200), "Санузел": (210, 50, 0), "Прихожая": (0, 150, 60),
          "Коридор": (0, 150, 60), "Лестница": (120, 40, 160), "не определён": (90, 90, 90)}


def excel(rooms):
    wb = Workbook()
    sm = wb.active
    sm.title = "Итоги"
    hdr = ["№", "Тип", "Площадь, м2", "Уверенность", "Подтверждено", "Основание"]
    fnt, fill = Font(name="Arial", bold=True), PatternFill("solid", fgColor="D9E1F2")

    def sheet(title, items):
        ws = wb.create_sheet(title)
        ws.append(hdr)
        for cell in ws[1]:
            cell.font, cell.fill, cell.alignment = fnt, fill, Alignment(horizontal="center", wrap_text=True)
        for r in items:
            ws.append([r["no"], r["type"], r["area_m2"], r["confidence"], "да" if r["verified"] else "нет", "; ".join(r["why"])])
        for col, w in zip("ABCDEF", (6, 22, 12, 16, 14, 60)):
            ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"

    for title, types in SECTIONS:
        sheet(title, [r for r in rooms if r["type"] in types])
    sheet("Неподтверждённые", [r for r in rooms if not r["verified"]])
    sm.append(["Раздел", "Количество"])
    for cell in sm[1]:
        cell.font, cell.fill = fnt, fill
    for title, _ in SECTIONS:
        sm.append([title, f"=COUNTA('{title}'!A2:A1000)"])
    n = len(SECTIONS) + 1
    sm.append(["ВСЕГО", f"=SUM(B2:B{n})"])
    sm.append(["Из них не подтверждено человеком", "=COUNTA('Неподтверждённые'!A2:A1000)"])
    sm.column_dimensions["A"].width, sm.column_dimensions["B"].width = 36, 14
    wb.save(OUT / "rooms_count.xlsx")


def numbered_plan(rooms):
    png, sc = review.render_page(150)
    im = Image.open(png).convert("RGB")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    for r in rooms:
        x, y = r["pole"][0] * sc, r["pole"][1] * sc
        col = COLORS.get(r["type"], (60, 60, 60))
        d.ellipse((x - 16, y - 16, x + 16, y + 16), fill=(255, 255, 255), outline=col, width=3)
        t = str(r["no"])
        d.text((x - d.textlength(t, font=f) / 2, y - 13), t, fill=col, font=f)
    x0, y0, x1, y1 = cfg()["sheet"]["plan_area_pt"]
    im.crop(tuple(int(v * sc) for v in (x0, y0, x1, y1))).save(OUT / "plan_numbered.png")


def run():
    rooms = jload("rooms_final.json")
    excel(rooms)
    numbered_plan(rooms)
    cnt = Counter(r["type"] for r in rooms)
    journal("exported", stage=7, total=len(rooms), **cnt)
    print(f"Этап 10: помещений {len(rooms)}: {dict(cnt)}; out/rooms_count.xlsx, out/plan_numbered.png")


if __name__ == "__main__":
    run()
