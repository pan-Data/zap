"""Teste de ponta a ponta no site publicado, num Chromium de verdade (computador e celular).

Abre https://pan-data.github.io/zap/, aperta o botão, dá dezenas de hits seguidos e confere em cada um:
a barra continua no topo, nenhuma aba nova abre, o site aparece dentro do quadro (não em branco, não
bloqueado) e a fonte não se repete em seguida. Grava e2e_report.json e e2e_sheet.jpg.
"""
import asyncio, json, os, re, time
from io import BytesIO
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
from qa import PROBE, judge

SITE = os.environ.get("SITE", "https://pan-data.github.io/zap/")
HITS = int(os.environ.get("E2E_HITS", "40"))


async def frame_state(page):
    el = await page.query_selector("#stage iframe.on")
    if not el:
        card = await page.query_selector("#screen:not([hidden]) .card")
        return {"card": bool(card)}
    src = await el.get_attribute("data-u") or await el.get_attribute("src") or ""
    fr = await el.content_frame()
    r = None
    if fr:
        try:
            r = await asyncio.wait_for(fr.evaluate(PROBE), 6)
        except Exception:
            r = None
    kind = "v" if ("youtube" in src or "vimeo" in src) else "p"
    ok, why = judge(kind, fr.url if fr else "", r)
    return {"src": src, "ok": ok, "why": why, "len": (r or {}).get("len"), "title": (r or {}).get("title", "")[:80]}


async def wait_loaded(page, timeout=12):
    t = time.time()
    while time.time() - t < timeout:
        off = await page.evaluate("document.querySelector('#loader').classList.contains('off')")
        if off:
            return round(time.time() - t, 2)
        await page.wait_for_timeout(150)
    return None


async def session(browser, name, ctx_opts, hits, shots, out):
    """Uma sessão de testes. Se o Playwright cair no meio (acontece com alguns sites cheios de quadros), main() reabre e continua."""
    ctx = await browser.new_context(**ctx_opts)
    pages_opened = []
    ctx.on("page", lambda p: pages_opened.append(p.url))
    page = await ctx.new_page()
    errors = out.setdefault("errors", [])
    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
    first = not out["hits"]
    await page.goto(SITE + "?e2e=" + str(int(time.time())), wait_until="load")
    await page.wait_for_timeout(2800)
    c = out["checks"]
    if first:
        shots.append((await page.screenshot(type="jpeg", quality=75), f"{name}: capa"))
    else:
        await page.evaluate("document.querySelector('.landing .bolt').click()")
        await page.wait_for_timeout(500)
        await session_loop(page, name, hits - len(out["hits"]), shots, out)
        return await finish(page, ctx, pages_opened, out, shots)
    c["chips"] = await page.evaluate("document.querySelectorAll('.fchip.in').length")
    c["chip_overlaps"] = await page.evaluate("""(()=>{const r=[...document.querySelectorAll('.fchip')].map(e=>e.getBoundingClientRect());let o=0;
      for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],b=r[j];if(a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)o++}return o})()""")
    # anéis: cada um gira num sentido (o de dentro no horário), devagar
    c["rings"] = await page.evaluate("window.__zapRings ? window.__zapRings().rings.map(r=>[r.n,r.dir]) : null")
    c["chips_visible"] = await page.evaluate("[...document.querySelectorAll('.fchip.in')].filter(e=>{const r=e.getBoundingClientRect();return r.right>0&&r.left<innerWidth&&r.bottom>0&&r.top<innerHeight}).length")
    ANG = """(()=>{const b=document.querySelector('.landing .bolt').getBoundingClientRect(),cx=b.left+b.width/2,cy=b.top+b.height/2;const o={};
      for(const e of document.querySelectorAll('.fchip')){const r=e.getBoundingClientRect();o[e.dataset.ft]=[+e.dataset.r,Math.atan2(r.top+r.height/2-cy,r.left+r.width/2-cx)]}return o})()"""
    a0 = await page.evaluate(ANG)
    await page.wait_for_timeout(2500)
    a1 = await page.evaluate(ANG)
    import math
    turn = {}
    for t, (r, ang) in a0.items():
        if t in a1 and a1[t][0] == r:
            d = (a1[t][1] - ang + math.pi) % (2 * math.pi) - math.pi
            turn.setdefault(r, []).append(d)
    c["ring_turns"] = {str(r): ("horário" if sum(v) > 0 else "anti-horário") for r, v in sorted(turn.items())}
    c["rings_alternate"] = all((sum(turn[r]) > 0) == (r % 2 == 0) for r in turn) and len(turn) > 0
    c["chip_overlaps_later"] = await page.evaluate("""(()=>{const r=[...document.querySelectorAll('.fchip')].map(e=>e.getBoundingClientRect());let o=0;
      for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],b=r[j];if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)o++}return o})()""")
    # escolher um tema e limpar
    chip = await page.query_selector(".fchip:not(.more)")
    if chip:
        await chip.dispatch_event("click")
        await page.wait_for_timeout(400)
        c["topic_selected"] = await page.evaluate("!document.querySelector('#tsel').hidden")
        await page.evaluate("document.querySelector('#tselX').click()")
        await page.wait_for_timeout(300)
        c["topic_cleared"] = await page.evaluate("document.querySelector('#tsel').hidden")
    await page.wait_for_timeout(1500)  # deixa o fresh.json chegar
    c["fresh_loaded"] = await page.evaluate("(async()=>{const r=await fetch('fresh.json');const j=await r.json();return j.items.length})()")
    await page.evaluate("document.querySelector('.landing .bolt').click()")
    await page.wait_for_timeout(400)
    c["app_open"] = await page.evaluate("document.querySelector('#app').classList.contains('on')")
    await session_loop(page, name, hits, shots, out)
    return await finish(page, ctx, pages_opened, out, shots)


async def session_loop(page, name, hits, shots, out):
    prev_label = out["hits"][-1]["label"] if out["hits"] else None
    for _ in range(hits):
        i = len(out["hits"])
        t = await wait_loaded(page)
        await page.wait_for_timeout(900)
        st = await frame_state(page)
        label = await page.evaluate("document.querySelector('#hostT').textContent")
        bar = await page.evaluate("(()=>{const b=document.querySelector('.bar').getBoundingClientRect();return b.top===0&&b.height>40&&getComputedStyle(document.querySelector('.bar')).visibility==='visible'})()")
        st.update({"i": i + 1, "label": label, "load_s": t, "bar": bar, "same_as_prev": label == prev_label})
        out["hits"].append(st)
        if i in (0, 7, 15, 23, 31) or (name == "celular" and i in (0, 4)):
            shots.append((await page.screenshot(type="jpeg", quality=75), f"{name}: hit {i + 1} · {label}"))
        prev_label = label
        if name == "celular":  # no celular a pessoa toca no raio
            await page.evaluate("document.querySelector('.bar .bolt').click()")
        else:  # no computador, a tecla Z (testa também se algum site roubou o foco)
            await page.keyboard.press("z")
        await page.wait_for_timeout(250)


def name_of(out):
    return out.get("name", "")


async def finish(page, ctx, pages_opened, out, shots=None):
    shots = shots if shots is not None else []
    c = out["checks"]
    # voltar para o site anterior e para a capa
    await wait_loaded(page)
    await page.wait_for_timeout(700)
    await page.evaluate("history.back()")
    await page.wait_for_timeout(1300)
    c["back_goes_to_previous"] = (await page.evaluate("document.querySelector('#hostT').textContent")) == out["hits"][-1]["label"]
    # botões da barra
    await page.evaluate("document.querySelector('#bShare').click()")
    await page.wait_for_timeout(300)
    c["share_pop"] = await page.evaluate("!document.querySelector('#spop').hidden")
    await page.evaluate("document.querySelector('#spop').hidden=true;document.querySelector('#bProb').click()")
    await page.wait_for_timeout(300)
    c["problem_pop"] = await page.evaluate("!document.querySelector('#pop').hidden")
    # tradução: um artigo da Wikipédia em inglês vira o mesmo artigo em português, aqui dentro
    await page.evaluate("document.querySelector('#pop').hidden=true;location.hash='#go='+encodeURIComponent('https://en.wikipedia.org/wiki/Lighthouse')")
    await page.wait_for_timeout(2500)
    await page.evaluate("document.querySelector('#bTr').click()")
    await page.wait_for_timeout(1500)
    c["translate_pop"] = await page.evaluate("!document.querySelector('#tpop').hidden&&document.querySelectorAll('#tls [data-tl]').length")
    await page.evaluate("document.querySelector('#tls [data-tl=pt]').click()")
    await wait_loaded(page)
    await page.wait_for_timeout(1500)
    st = await frame_state(page)
    c["translate_wiki"] = [st.get("src", "")[:80], st.get("ok"), st.get("title", "")[:40]]
    if name_of(out) in ("computador",):
        shots.append((await page.screenshot(type="jpeg", quality=75), f"{name_of(out)}: Wikipédia traduzida"))
    await page.evaluate("document.querySelector('.bar [data-menu]').click()")
    await page.wait_for_timeout(500)
    c["menu_opens"] = await page.evaluate("document.querySelector('#drawer').classList.contains('on')")
    c["themes_in_menu"] = await page.evaluate("document.querySelectorAll('#chips .chip').length")
    await page.evaluate("document.querySelector('#dClose').click()")
    await page.wait_for_timeout(400)
    await page.evaluate("document.querySelector('#home').click()")
    await page.wait_for_timeout(900)
    c["home_returns_to_cover"] = await page.evaluate("!document.querySelector('#app').classList.contains('on')")
    c["new_tabs_opened"] = c.get("new_tabs_opened", 0) + len(pages_opened) - 1
    c["js_errors"] = out.get("errors", [])[:10]
    hits_ = out["hits"]
    framed = [h for h in hits_ if "ok" in h]
    c["shown_ok"] = sum(1 for h in framed if h["ok"])
    c["shown_bad"] = [(h["i"], h["label"], h["why"], h["src"][:120]) for h in framed if not h["ok"]]
    c["cards"] = sum(1 for h in hits_ if h.get("card"))
    c["bar_always_on_top"] = all(h["bar"] for h in hits_)
    c["repeats_in_a_row"] = sum(1 for h in hits_ if h["same_as_prev"])
    loads = sorted(h["load_s"] for h in hits_ if h["load_s"] is not None)
    c["load_median_s"] = loads[len(loads) // 2] if loads else None
    c["load_slow_over_7s"] = sum(1 for h in hits_ if h["load_s"] is None)
    await ctx.close()
    return out


def sheet(shots, path):
    W, H, cap = 480, 300, 30
    thumbs = []
    for png, label in shots:
        im = Image.open(BytesIO(png)).convert("RGB")
        im.thumbnail((W, H))
        thumbs.append((im, label))
    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (W + 12) + 12, rows * (H + cap + 12) + 12), (123, 43, 255))
    d = ImageDraw.Draw(sh)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
    for i, (im, label) in enumerate(thumbs):
        x, y = 12 + (i % cols) * (W + 12), 12 + (i // cols) * (H + cap + 12)
        d.rectangle([x - 3, y - 3, x + W + 2, y + H + cap + 2], fill=(17, 17, 17))
        sh.paste(im, (x + (W - im.width) // 2, y))
        d.rectangle([x, y + H, x + W - 1, y + H + cap - 1], fill=(255, 255, 255))
        d.text((x + 8, y + H + 7), label[:56], fill=(17, 17, 17), font=font)
    sh.save(path, quality=82)


async def run(name, opts, hits, shots):
    out = {"name": name, "checks": {}, "hits": [], "crashes": 0}
    for attempt in range(5):
        try:
            async with async_playwright() as p:
                b = await p.chromium.launch(args=["--disable-dev-shm-usage", "--mute-audio", "--autoplay-policy=user-gesture-required"])
                await session(b, name, opts(p), hits, shots, out)
                await b.close()
                return out
        except Exception as e:
            out["crashes"] += 1
            out.setdefault("crash_msgs", []).append(str(e)[:160])
            print(name, "— o Playwright caiu, reabrindo:", str(e)[:120])
    return out


async def main():
    shots = []
    desk = await run("computador", lambda p: {"viewport": {"width": 1366, "height": 820}, "locale": "pt-BR"}, HITS, shots)
    phone = await run("celular", lambda p: {**p.devices["iPhone 13"], "locale": "pt-BR"}, max(10, HITS // 3), shots)
    rep = {"date": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "site": SITE, "desktop": desk, "phone": phone}
    json.dump(rep, open("e2e_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sheet(shots, "e2e_sheet.jpg")
    for s in (desk, phone):
        c = s["checks"]
        print(s["name"], "| hits:", len(s["hits"]), "| aparecem:", c.get("shown_ok"), "| com problema:", len(c.get("shown_bad", [])), "| barra sempre no topo:", c.get("bar_always_on_top"),
              "| abas novas:", c.get("new_tabs_opened"), "| repetidos seguidos:", c.get("repeats_in_a_row"), "| quedas do Playwright:", s.get("crashes"))


if __name__ == "__main__":
    asyncio.run(main())
