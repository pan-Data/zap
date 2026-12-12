"""Prova real: abre cada página dentro de um quadro igual ao do zap, num Chromium de verdade (como o usuário veria).

Detecta o que o usuário veria de errado (quadro bloqueado, página em branco, verificação de robô,
página 404, vídeo indisponível), tira esses itens de fresh.json e ok.json, guarda a lista em
qa_bad.json e gera um relatório (qa_report.json) e uma folha de capturas (qa_sheet.jpg).
"""
import asyncio, json, os, random, re, time
from collections import Counter, defaultdict
from playwright.async_api import async_playwright

BUDGET = float(os.environ.get("QA_BUDGET", "1300"))
WORKERS = int(os.environ.get("QA_WORKERS", "8"))
T0 = time.time()
SB = "allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox allow-pointer-lock allow-presentation allow-downloads"
AL = "fullscreen; encrypted-media; picture-in-picture; clipboard-write; accelerometer; gyroscope"
HARNESS_URL = "https://pan-data.github.io/zap/__qa.html"
MOBILE = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True,
          "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"}
HARNESS = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#fff;overflow:hidden}
#bar{position:absolute;top:0;left:0;right:0;height:64px;border-bottom:3px solid #111;display:flex;align-items:center;gap:14px;padding:0 16px;font:800 22px system-ui;background:#fff}
#bar b{background:#ffe14d;border:3px solid #111;border-radius:50%;width:42px;height:42px;display:grid;place-items:center;font-size:20px;box-shadow:3px 3px 0 #111}
#bar span{font:500 15px system-ui;color:#444;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#st{position:absolute;top:67px;left:0;right:0;bottom:0}iframe{width:100%;height:100%;border:0;display:block}
</style></head><body><div id="bar">zap <b>&#9889;</b><span id="lab"></span></div><div id="st"></div><script>
window.go=(u,l)=>{window.__done=0;document.getElementById('lab').textContent=l||'';const st=document.getElementById('st');st.innerHTML='';
const f=document.createElement('iframe');f.setAttribute('sandbox','SB');f.setAttribute('allow','AL');f.setAttribute('referrerpolicy','strict-origin-when-cross-origin');
f.onload=()=>{window.__done=Date.now()};st.appendChild(f);window.__t0=Date.now();f.src=u};
</script></body></html>""".replace("'SB'", "'" + SB + "'").replace("'AL'", "'" + AL + "'")
PROBE = """() => {const b=document.body;if(!b)return{nobody:true,title:document.title||''};
const cs=getComputedStyle(b),de=getComputedStyle(document.documentElement),t=(b.innerText||'').replace(/\\s+/g,' ').trim();
const vw=innerWidth,vh=innerHeight;let wall=null;
for(const [px,py] of [[.5,.5],[.5,.3],[.5,.72]]){let e=document.elementFromPoint(vw*px,vh*py);
while(e&&e!==b&&e!==document.documentElement){const c=getComputedStyle(e);if(c.position==='fixed'||c.position==='sticky'){const r=e.getBoundingClientRect();
const a=Math.max(0,Math.min(r.right,vw)-Math.max(r.left,0))*Math.max(0,Math.min(r.bottom,vh)-Math.max(r.top,0))/(vw*vh);
if(a>.25){const f=e.tagName==='IFRAME'?e:e.querySelector('iframe');wall={area:Math.round(a*100)/100,text:(e.innerText||'').replace(/\\s+/g,' ').slice(0,700),ifr:f?(f.src||''):''};break}}e=e.parentElement}if(wall)break}
return{title:document.title||'',len:t.length,head:t.slice(0,500),media:document.querySelectorAll('img,video,canvas,svg,picture,iframe').length,wall,
hidden:cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<0.1||de.display==='none'||de.visibility==='hidden'}}"""
BOT = re.compile(r"just a moment|checking your browser|verify you are human|attention required|access denied|403 forbidden|request blocked|not acceptable|enable javascript and cookies|are you a robot|unusual traffic|captcha|ddos protection|security check|you have been blocked|error 1020", re.I)
YTBAD = re.compile(r"video unavailable|playback on other websites has been disabled|this video is private|this video is unavailable|sign in to confirm|error 15[0-3]|video player configuration error|v[ií]deo indispon[ií]vel|video non disponibile|sensitive content|may contain suicide|self-harm topics|age-restricted|conte[uú]do sens[ií]vel|contenido sensible|contenuto sensibile|contenu sensible|sensible inhalte", re.I)
NOTF = re.compile(r"\b404\b|page not found|not found|p[aá]gina n[aã]o encontrada|pagina non trovata|page introuvable|seite nicht gefunden", re.I)
CONSENT = re.compile(r"cookie|consent|privacy|gdpr|datenschutz|zustimm|einwillig|akzeptier|accetta|consenso|aceptar|consentimiento|accepter|consentement|aceitar|consentimento|werbung|abonn|subscri|abbonati|suscr|assin", re.I)
HARDWALL = re.compile(r"consent is not possible inside an iframe|open (this )?page in its own window|nicht (innerhalb|in) eine[sm] iframe|with advertising.{0,80}(subscri|abo)|mit werbung.{0,120}(abo|werbefrei)|pur[- ]?abo|accept and continue.{0,160}subscri|subscribe and decline|rifiuta e abbonati|accetta e continua.{0,160}abbona|aceptar y continuar.{0,160}suscr|aceitar e continuar.{0,160}assin", re.I)
CMP = re.compile(r"sourcepoint|sp-prod|privacy-mgmt|consensu|cookiebot|didomi|onetrust|quantcast|usercentrics|trustarc|consentmanager|iubenda|cmp\.", re.I)
FRAMEMSG = re.compile(r"cannot be displayed in a frame|can't be displayed in a frame|refused to connect|framing is not allowed|open this page in a new window", re.I)


def left():
    return BUDGET - (time.time() - T0)


def sid(u):
    return re.sub(r"^https?://", "", u).rstrip("/")


def judge(kind, frame_url, r):
    if not frame_url or frame_url.startswith("chrome-error://") or frame_url == "about:blank":
        return False, "blocked"
    if frame_url.startswith("http://"):
        return False, "http"
    if r is None:
        return False, "noeval"
    if r.get("nobody"):
        return False, "nobody"
    if r["hidden"]:
        return False, "hidden"
    head, title = r["head"], r["title"]
    if kind == "v":
        return (False, "video") if (YTBAD.search(head) or YTBAD.search(title)) else (True, "ok")
    if r["len"] < 900 and (BOT.search(head) or BOT.search(title)):
        return False, "bot"
    if FRAMEMSG.search(head[:300]):
        return False, "framemsg"
    if r["len"] < 1500 and (NOTF.search(title) or NOTF.search(head[:200])):
        return False, "404"
    if r["len"] < 60 and r["media"] == 0:
        return False, "blank"
    w = r.get("wall")
    if w:
        if HARDWALL.search(w["text"]) or HARDWALL.search(head):
            return False, "paywall"
        if w["area"] >= .7 and CMP.search(w["ifr"]):
            return False, "consent"
    elif HARDWALL.search(head[:500]):
        return False, "paywall"
    return True, "ok"


async def check(page, item):
    url, label, kind = item["url"], item["label"], item["kind"]
    t = time.time()
    try:
        await page.evaluate("([u,l])=>go(u,l)", [url, label])
        await page.wait_for_function("window.__done>0", timeout=15000)
    except Exception:
        return False, "timeout", round(time.time() - t, 1)
    await page.wait_for_timeout(2600 if kind == "v" else 1300)
    fr = next((f for f in page.frames if f.parent_frame == page.main_frame), None)
    if not fr:
        return False, "noframe", round(time.time() - t, 1)
    try:
        r = await asyncio.wait_for(fr.evaluate(PROBE), 6)
    except Exception:
        r = None
    ok, why = judge(kind, fr.url, r)
    return ok, why, round(time.time() - t, 1)


async def new_page(ctx):
    page = await ctx.new_page()
    page.on("popup", lambda pp: asyncio.ensure_future(pp.close()))  # sites que tentam abrir janelas
    await page.goto(HARNESS_URL)
    return page


async def run_checks(ctx, items, res, until, mobile=False):
    """No celular, aviso de cookies em tela cheia é normal (um toque fecha): só conta o que impede de ver a página."""
    q = asyncio.Queue()
    for it in items:
        q.put_nowait(it)

    async def worker():
        page = await new_page(ctx)
        n = 0
        while not q.empty() and time.time() < until:
            it = q.get_nowait()
            try:
                r = await check(page, it)
                if mobile and r[1] == "consent":
                    r = (True, "ok", r[2])
                res[it["id"]] = r
            except Exception:
                res[it["id"]] = (False, "error", 0)
            n += 1
            if n % 40 == 0:  # página nova de tempos em tempos para não acumular memória
                await page.close()
                page = await new_page(ctx)
        await page.close()

    await asyncio.gather(*(worker() for _ in range(WORKERS)), return_exceptions=True)
    return res


async def shots(browser, picks):
    """Capturas do zap com sites de verdade dentro, para provar visualmente."""
    from PIL import Image, ImageDraw, ImageFont
    ctx = await browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")
    await ctx.route(HARNESS_URL, lambda r: r.fulfill(status=200, content_type="text/html", body=HARNESS))
    page = await new_page(ctx)
    thumbs = []
    for it in picks:
        if left() < 15:
            break
        try:
            await page.evaluate("([u,l])=>go(u,l)", [it["url"], it["label"]])
            await page.wait_for_function("window.__done>0", timeout=15000)
            await page.wait_for_timeout(3500)
            png = await page.screenshot(type="jpeg", quality=70)
            from io import BytesIO
            im = Image.open(BytesIO(png)).convert("RGB")
            im.thumbnail((400, 250))
            thumbs.append((im, it))
        except Exception:
            continue
    await ctx.close()
    if not thumbs:
        return
    cols, W, H, cap = 5, 400, 250, 34
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (W + 12) + 12, rows * (H + cap + 12) + 12), (123, 43, 255))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    for i, (im, it) in enumerate(thumbs):
        x, y = 12 + (i % cols) * (W + 12), 12 + (i // cols) * (H + cap + 12)
        d.rectangle([x - 3, y - 3, x + W + 2, y + H + cap + 2], fill=(17, 17, 17))
        sheet.paste(im, (x, y))
        d.rectangle([x, y + H, x + W - 1, y + H + cap - 1], fill=(255, 255, 255))
        txt = (it["label"] + ("  [" + it["lang"] + "]" if it.get("lang") else ""))[:44]
        d.text((x + 8, y + H + 8), txt, fill=(17, 17, 17), font=font)
    sheet.save("qa_sheet.jpg", quality=82)


async def main():
    fresh = json.load(open("fresh.json", encoding="utf-8")) if os.path.exists("fresh.json") else {"items": []}
    ok = json.load(open("ok.json", encoding="utf-8")) if os.path.exists("ok.json") else None
    try:
        prev_bad = set(json.load(open("prev_qa_bad.json", encoding="utf-8")).get("ids", []))
    except Exception:
        prev_bad = set()
    try:  # o que falhou no teste de ponta a ponta de ontem (no site publicado) também sai
        e2e = json.load(open("prev_e2e.json", encoding="utf-8"))
        for k in ("desktop", "phone"):
            for b in e2e.get(k, {}).get("checks", {}).get("shown_bad", []):
                if b[2] in ("blocked", "bot", "paywall", "consent", "404", "hidden", "nobody"):
                    prev_bad.add(sid(b[3]))
    except Exception:
        pass
    cat = {}
    try:
        txt = open("catalogo.js", encoding="utf-8").read()
        for m in re.finditer(r'^\[\s*"(https://[^"]+)"\s*,\s*"((?:[^"\\]|\\.)*)"', txt, re.M):
            cat[sid(m.group(1))] = (m.group(1), m.group(2))
    except Exception:
        pass
    items = []
    for r in fresh["items"]:
        if r[5] in ("p", "v"):
            items.append({"id": sid(r[0]), "url": r[0], "label": r[2] + " · " + r[1][:60], "kind": r[5], "lang": r[4], "via": r[2], "grp": "fresh-" + r[5]})
    random.shuffle(items)
    items.sort(key=lambda it: 0 if it["kind"] == "p" else 1)
    if ok:
        for s in ok.get("sel", []):
            if s in cat:
                items.append({"id": s, "url": cat[s][0], "label": cat[s][1], "kind": "p", "lang": "", "via": cat[s][1], "grp": "catalog"})
        for k, n in (("web", 900), ("tiny", 80)):
            verified = set(ok.get(k + "_ok", []))
            fresh_pool = [u for u in ok.get(k, []) if u not in verified]
            sample = random.sample(fresh_pool, min(n, len(fresh_pool))) + random.sample(sorted(verified), min(n // 9, len(verified)))
            for u in sample:
                items.append({"id": sid("https://" + u), "url": "https://" + u, "label": u.split("/")[0], "kind": "p", "lang": "", "via": u.split("/")[0], "grp": k})
    # o Playwright às vezes cai com sites cheios de quadros: reabre e continua de onde parou
    res, mres, crashes = {}, {}, 0
    args = ["--disable-dev-shm-usage", "--blink-settings=imagesEnabled=false", "--autoplay-policy=user-gesture-required", "--mute-audio"]
    # 1) computador: tudo  2) celular (iPhone): só as páginas que passaram no computador
    for phase, opts, dest, until in (("computador", {"viewport": {"width": 1280, "height": 800}}, res, T0 + BUDGET * .58),
                                     ("celular", MOBILE, mres, T0 + BUDGET - 200)):
        pool = items if phase == "computador" else [it for it in items if it["kind"] == "p" and res.get(it["id"], (False,))[0]]
        for attempt in range(5):
            todo = [it for it in pool if it["id"] not in dest]
            if not todo or time.time() > until - 30:
                break
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(args=args)
                    ctx = await browser.new_context(**opts, locale="en-US", accept_downloads=False)
                    await ctx.route(HARNESS_URL, lambda r: r.fulfill(status=200, content_type="text/html", body=HARNESS))
                    await run_checks(ctx, todo, dest, until, mobile=(phase == "celular"))
                    await ctx.close()
                    await browser.close()
            except Exception as e:
                crashes += 1
                print("Playwright caiu, reabrindo:", str(e)[:120])
        print(phase, "testados:", len(dest), f"({round(time.time() - T0)}s)")
    mobile_bad = 0
    for i, r in mres.items():
        if not r[0]:
            res[i] = (False, "celular-" + r[1], r[2])
            mobile_bad += 1
    good = [it for it in items if res.get(it["id"], (False,))[0] and it["grp"].startswith("fresh")]
    picks, seen_via, seen_lang = [], set(), Counter()
    random.shuffle(good)
    for it in sorted(good, key=lambda it: (it["lang"] in ("", "en"), it["kind"] == "v")):
        if it["via"] in seen_via or seen_lang[it["lang"]] >= 6:
            continue
        seen_via.add(it["via"]); seen_lang[it["lang"]] += 1; picks.append(it)
        if len(picks) >= 30:
            break
    try:
        async with async_playwright() as p:
            shot_browser = await p.chromium.launch(args=["--disable-dev-shm-usage", "--mute-audio"])
            await shots(shot_browser, picks)
            await shot_browser.close()
    except Exception as e:
        print("capturas falharam:", str(e)[:120])
    bad = {i for i, r in res.items() if not r[0]}
    passed = {i for i, r in res.items() if r[0]}
    all_bad = (prev_bad - passed) | bad
    # tira o que falhou
    fresh["items"] = [r for r in fresh["items"] if not (r[5] in ("p", "v") and sid(r[0]) in bad)]
    fresh.setdefault("stats", {})["qa"] = {"tested": len(res), "passed": len(passed)}
    json.dump(fresh, open("fresh.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if ok:
        ok["sel"] = [s for s in ok.get("sel", []) if s not in all_bad]
        for k in ("web", "tiny"):
            ok[k] = [u for u in ok.get(k, []) if sid("https://" + u) not in all_bad]
            # lista dos que já passaram no navegador: cresce a cada dia e é a que o zap usa
            tested = [it for it in items if it["grp"] == k and it["id"] in res]
            good_k = {it["url"][8:] for it in tested if res[it["id"]][0]}
            bad_k = {it["url"][8:] for it in tested if not res[it["id"]][0]}
            ok[k + "_ok"] = sorted(((set(ok.get(k + "_ok", [])) | good_k) - bad_k) & set(ok[k]))
        json.dump(ok, open("ok.json", "w", encoding="utf-8"), separators=(",", ":"))
    json.dump({"ids": sorted(all_bad)[-30000:]}, open("qa_bad.json", "w", encoding="utf-8"), separators=(",", ":"))
    # relatório
    by_grp, by_via, by_lang, reasons, fails = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), Counter(), []
    secs = []
    for it in items:
        if it["id"] not in res:
            continue
        okk, why, t = res[it["id"]]
        for dct, key in ((by_grp, it["grp"]), (by_via, it["via"]), (by_lang, it["lang"] or "?")):
            dct[key][0] += 1; dct[key][1] += int(okk)
        reasons[why] += 1
        secs.append(t)
        if not okk and len(fails) < 400:
            fails.append([it["grp"], it["via"], why, it["url"]])
    report = {"date": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "tested": len(res), "passed": len(passed), "crashes": crashes,
              "mobile_tested": len(mres), "mobile_failed": mobile_bad,
              "untested": len(items) - len(res), "median_secs": sorted(secs)[len(secs) // 2] if secs else None,
              "by_group": by_grp, "by_lang": by_lang, "reasons": reasons,
              "by_via": dict(sorted(by_via.items(), key=lambda kv: -kv[1][0])[:250]), "fails": fails, "shots": [[it["label"], it["url"]] for it in picks]}
    json.dump(report, open("qa_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"testados num navegador: {len(res)} | aparecem: {len(passed)} | falharam: {len(bad)} | {round(time.time() - T0)}s")
    print("motivos:", dict(reasons))
    print("por grupo:", {k: v for k, v in by_grp.items()})


if __name__ == "__main__":
    asyncio.run(main())
