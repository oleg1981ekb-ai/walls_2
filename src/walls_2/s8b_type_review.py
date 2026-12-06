"""Этап 8б. Проверка по типам: по одной странице на каждый тип помещений (мозаика карточек).
Человек подтверждает правило целиком, отмечая «верно» у каждого помещения, и отмечает исключения.
Результат: out/types_<тип>.html; решения скачиваются файлом types_<тип>_decisions.json."""
from walls_2 import review
from walls_2.common import cfg, jload, journal


def run():
    rooms = [r for r in jload("rooms_typed.json") if r["type"] != "обломок"]
    png, sc = review.render_page(200)
    half = cfg()["flags"]["crop_half_pt"]
    types = sorted({r["type"] for r in rooms})
    for t in types:
        items = []
        for r in [r for r in rooms if r["type"] == t]:
            fn = f"room_{r['id']}.png"
            review.crop(png, sc, r["pole"][0], r["pole"][1], max(half, 40), fn, outline=r["polygon"])
            items.append({"id": r["id"], "title": f"{t} (уверенность: {r['confidence']})",
                              "text": "; ".join(r["why"]), "img": fn})
        slug = "types_" + t.replace(" ", "_")
        review.build_page(slug, f"Проверка типа: {t} ({len(items)})", items,
                          ["верно", "неверный тип", "объединить с соседним", "не считать"])
        print(f"  {t}: {len(items)} карточек -> out/{slug}.html")
    journal("type_review_built", stage=5, types=types)


if __name__ == "__main__":
    run()
