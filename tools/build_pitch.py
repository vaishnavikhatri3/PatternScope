"""Build static/pitch.html (a slideshow served at /pitch) from pitch_src/.

Run:  python tools/build_pitch.py
"""
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "pitch_src"
OUT = BASE / "static" / "pitch.html"

# uploaded screenshot ids in the source slides -> local copies
IMAGES = {
    "/_blob/2652f4903f2000d3bc9415da16132cc2": "/static/pitch/scanner.png",
    "/_blob/f3a1db903588f65948f533b767a77cde": "/static/pitch/chart.png",
    "/_blob/efda0ef467d15f04e08cf51ad3040652": "/static/pitch/trades.png",
}

VIEWER_CSS = """
html,body{margin:0;height:100%;background:#0B1120;overflow:hidden;font-family:'Inter',Arial,sans-serif}
#stage{position:fixed;inset:0 0 56px 0;display:flex;align-items:center;justify-content:center}
#deck{position:relative;width:1920px;height:1080px;flex:none;transform-origin:center center;box-shadow:0 20px 60px rgba(0,0,0,.45)}
#deck>section{position:absolute;inset:0;width:1920px;height:1080px}
#deck>section:not(.current){display:none}
#deck>section aside{display:none}
.flow-arrow .arr{font-family:'Space Grotesk',Arial,sans-serif;font-size:48px;font-weight:700;color:#17805A}
#bar{position:fixed;left:0;right:0;bottom:0;height:56px;display:flex;align-items:center;gap:10px;padding:0 16px;background:#111A2C;color:#BCC6D6;font-size:15px;box-sizing:border-box}
#bar a,#bar button{background:#1B2640;color:#E6EAF2;border:0;border-radius:8px;padding:8px 14px;font-size:15px;cursor:pointer;text-decoration:none;font-family:inherit}
#bar button:hover,#bar a:hover{background:#26345A}
#count{min-width:70px;text-align:center}
#bar .sp{flex:1}
#notes{position:fixed;left:0;right:0;bottom:56px;max-height:30vh;overflow:auto;background:#F6F4EE;color:#111A2C;padding:16px 22px;font-size:17px;line-height:1.5;box-shadow:0 -8px 24px rgba(0,0,0,.3);display:none}
#notes.on{display:block}
#notes b{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#17805A;margin-bottom:6px}
@media (max-width:700px){#bar .hide-sm{display:none}}
"""

VIEWER_JS = """
const slides=[...document.querySelectorAll('#deck>section')];
const deck=document.getElementById('deck'), count=document.getElementById('count');
const notes=document.getElementById('notes'), notesText=document.getElementById('notesText');
let i=0;
function fit(){const w=innerWidth,h=innerHeight-56;deck.style.transform='scale('+Math.min(w/1920,h/1080)+')';}
function go(n){
  i=Math.max(0,Math.min(slides.length-1,n));
  slides.forEach((s,k)=>s.classList.toggle('current',k===i));
  count.textContent=(i+1)+' / '+slides.length;
  const a=slides[i].querySelector('aside');
  notesText.textContent=a?a.textContent.trim():'No notes for this slide.';
  history.replaceState(null,'','#'+(i+1));
}
function toggleNotes(){notes.classList.toggle('on');}
function full(){if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{});}
document.getElementById('prev').onclick=()=>go(i-1);
document.getElementById('next').onclick=()=>go(i+1);
document.getElementById('nbtn').onclick=toggleNotes;
document.getElementById('fbtn').onclick=full;
addEventListener('keydown',e=>{
  if(['ArrowRight','PageDown',' ','Enter'].includes(e.key)){e.preventDefault();go(i+1);}
  else if(['ArrowLeft','PageUp','Backspace'].includes(e.key)){e.preventDefault();go(i-1);}
  else if(e.key==='Home')go(0);
  else if(e.key==='End')go(slides.length-1);
  else if(e.key==='n'||e.key==='N')toggleNotes();
  else if(e.key==='f'||e.key==='F')full();
});
let tx=null;
addEventListener('touchstart',e=>{tx=e.touches[0].clientX;},{passive:true});
addEventListener('touchend',e=>{if(tx===null)return;const d=e.changedTouches[0].clientX-tx;if(Math.abs(d)>50)go(i+(d<0?1:-1));tx=null;});
document.getElementById('stage').addEventListener('click',e=>{if(e.target.closest('a'))return;go(i+(e.clientX>innerWidth/2?1:-1));});
addEventListener('resize',fit);
fit();
go((parseInt(location.hash.slice(1))||1)-1);
"""


def slide_html(sid):
    s = (SRC / "slides" / f"{sid}.html").read_text(encoding="utf-8")
    for blob, local in IMAGES.items():
        s = s.replace(blob, local)
    # <x-shape kind="arrow-right"> is a Slides-only element: use a text arrow
    s = re.sub(r'<x-shape kind="arrow-right"[^>]*></x-shape>', '<span class="arr" aria-hidden="true">&rarr;</span>', s)
    if "<x-" in s:
        raise SystemExit(f"{sid}: unsupported <x-...> element left in slide")
    return s


def build():
    deck = json.loads((SRC / "deck.json").read_text(encoding="utf-8"))
    css = (SRC / "deck.css").read_text(encoding="utf-8")
    fonts = [f["href"] for f in deck.get("faces", {}).values() if f.get("href")]
    slides = "\n".join(slide_html(sid) for sid in deck["order"])
    title = html.escape(deck.get("title", "PatternScope pitch"))
    links = "\n".join(f'<link rel="stylesheet" href="{html.escape(h)}">' for h in fonts)
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='14' fill='%2317805A'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
{links}
<style>
{css}
{VIEWER_CSS}
</style>
</head>
<body>
<div id="stage"><div id="deck">
{slides}
</div></div>
<div id="notes"><b>Speaker notes</b><span id="notesText"></span></div>
<div id="bar">
<a href="/">&larr; PatternScope</a>
<span class="sp"></span>
<button id="prev" aria-label="Previous slide">&larr;</button>
<span id="count"></span>
<button id="next" aria-label="Next slide">&rarr;</button>
<span class="sp"></span>
<button id="nbtn" class="hide-sm">Notes (N)</button>
<button id="fbtn" class="hide-sm">Full screen (F)</button>
</div>
<script>{VIEWER_JS}</script>
</body>
</html>
"""
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT} with {len(deck['order'])} slides")


if __name__ == "__main__":
    build()
