"""Проверка человеком: вырезки из плана и страница с карточками (один HTML-файл).
Страница сохраняет выбор в браузере и выгружает решения в файл. Пользователь только нажимает кнопки."""
import html
import json
import subprocess

from PIL import Image, ImageDraw

from walls_2.common import OUT, pdf_path


def render_page(dpi=200):
    """Рисуем лист картинкой один раз, дальше режем вырезки из неё."""
    base = OUT / "page"
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", str(pdf_path()), str(base)], check=True)
    return OUT / "page.png", dpi / 72


def crop(png, scale, x, y, half, out, outline=None):
    """Вырезка вокруг точки (x, y) в pt. outline: список точек контура в pt, рисуется красным."""
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(png).convert("RGB")
    box = tuple(int(v * scale) for v in (x - half, y - half, x + half, y + half))
    c = im.crop(box)
    d = ImageDraw.Draw(c)
    cx, cy = c.width // 2, c.height // 2
    d.line((cx - 14, cy, cx + 14, cy), fill=(255, 0, 0), width=3)
    d.line((cx, cy - 14, cx, cy + 14), fill=(255, 0, 0), width=3)
    if outline:
        pts = [((px - x + half) * scale, (py - y + half) * scale) for px, py in outline]
        d.line(pts + [pts[0]], fill=(255, 0, 0), width=3)
    c.save(OUT / out)


PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8"><title>{title}</title>
<style>body{{font:15px system-ui;max-width:1100px;margin:24px auto;padding:0 12px}}
.card{{border:1px solid #bbb;border-radius:8px;margin:12px 0;padding:10px;display:flex;gap:14px}}
.card img{{max-width:420px;border:1px solid #ddd}} .done{{background:#eef8ee}}
.bar{{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc}}
label{{display:block;margin:4px 0}} button{{padding:6px 12px}}</style>
<div class="bar"><b>{title}</b> · решено <span id="n">0</span> из {total}
<button onclick="dl()">Скачать решения</button></div><div id="c"></div>
<script>
const items={items};const acts={acts};const key="rooms-{slug}";
let st={{}};
try {{ st=JSON.parse(localStorage.getItem(key)||"{{}}"); }} catch(e) {{}}
function render(){{document.getElementById("c").innerHTML=items.map(it=>`<div class="card ${{st[it.id]?"done":""}}">
<img src="${{it.img}}"><div><b>${{it.id}}</b> ${{it.title}}<p>${{it.text}}</p>
${{acts.map(a=>`<label><input type="radio" name="${{it.id}}" ${{st[it.id]==a?"checked":""}} onchange="pick('${{it.id}}','${{a}}')"> ${{a}}</label>`).join("")}}</div></div>`).join("");
document.getElementById("n").textContent=Object.keys(st).length;}}
function pick(i,a){{st[i]=a;try{{localStorage.setItem(key,JSON.stringify(st));}}catch(e){{}}render();}}
function dl(){{const b=new Blob([JSON.stringify(st,null,1)],{{type:"application/json"}});
const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="{slug}_decisions.json";a.click();}}
render();</script></html>"""


def build_page(slug, title, items, actions):
    """items: [{id, title, text, img}]. Создаёт out/<slug>.html"""
    esc = [{k: html.escape(str(v)) for k, v in it.items()} for it in items]
    (OUT / f"{slug}.html").write_text(PAGE.format(
        title=html.escape(title), total=len(items), items=json.dumps(esc, ensure_ascii=False),
        acts=json.dumps(actions, ensure_ascii=False), slug=slug), encoding="utf-8")
