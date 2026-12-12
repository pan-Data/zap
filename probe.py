import asyncio, aiohttp, json
from playwright.async_api import async_playwright
import qa
URLS = [
 "https://translate.yandex.com/translate?url=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FLucid_dream&lang=pt",
 "https://translate.yandex.com/translate?url=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FLucid_dream&lang=auto-pt",
 "https://translate.yandex.com/translate?url=https%3A%2F%2Faeon.co%2Fessays&lang=en-it",
 "https://translate.yandex.com/translate?url=https%3A%2F%2Fwww3.nhk.or.jp%2Fnews%2F&lang=ja-pt",
 "https://translate.yandex.com/translate?url=https%3A%2F%2Fg1.globo.com%2F&lang=pt-en",
]
OLD = [
 "https://en-wikipedia-org.translate.goog/wiki/Lucid_dream?_x_tr_sl=auto&_x_tr_tl=pt&_x_tr_hl=pt&_x_tr_pto=wapp",
 "https://translate.google.com/translate?sl=auto&tl=pt&u=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FLucid_dream",
 "https://aeon-co.translate.goog/essays?_x_tr_sl=auto&_x_tr_tl=pt&_x_tr_hl=pt&_x_tr_pto=wapp",
 "https://www-japantimes-co-jp.translate.goog/?_x_tr_sl=auto&_x_tr_tl=pt&_x_tr_hl=pt&_x_tr_pto=wapp",
 "https://www-thisiscolossal-com.translate.goog/?_x_tr_sl=auto&_x_tr_tl=it&_x_tr_hl=it&_x_tr_pto=wapp",
 "https://translate.yandex.com/translate?url=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FLucid_dream&lang=en-pt",
 "https://translate.yandex.ru/translate?url=https%3A%2F%2Fen.wikipedia.org%2Fwiki%2FLucid_dream&lang=en-pt",
]
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
async def heads():
    async with aiohttp.ClientSession(headers=UA) as s:
        for u in URLS:
            try:
                async with s.get(u, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    print("HDR", r.status, str(r.url)[:120], "| XFO:", r.headers.getall("X-Frame-Options", []), "| CSP:", [c[:160] for c in r.headers.getall("Content-Security-Policy", [])])
            except Exception as e:
                print("HDR ERR", u[:80], e)
async def frames():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = await b.new_context(viewport={"width": 1280, "height": 800})
        await ctx.route(qa.HARNESS_URL, lambda r: r.fulfill(status=200, content_type="text/html", body=qa.HARNESS))
        page = await qa.new_page(ctx)
        for u in URLS:
            it = {"url": u, "label": u[:40], "kind": "p"}
            await page.evaluate("([u,l])=>go(u,l)", [u, "t"])
            try:
                await page.wait_for_function("window.__done>0", timeout=20000)
            except Exception:
                print("FRAME timeout", u[:90]); continue
            await page.wait_for_timeout(9000)
            fr = next((f for f in page.frames if f.parent_frame == page.main_frame), None)
            r = None
            try:
                r = await asyncio.wait_for(fr.evaluate(qa.PROBE), 6)
            except Exception as e:
                pass
            ok, why = qa.judge("p", fr.url if fr else "", r)
            print("FRAME", ok, why, "| final:", (fr.url if fr else "")[:110], "| title:", (r or {}).get("title", "")[:70], "| head:", (r or {}).get("head", "")[:300])
        await b.close()
asyncio.run(frames())
