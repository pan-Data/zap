"""Coleta o que é atual para o zap.

Lê feeds de notícias, ciência, cultura e canais de vídeo (feeds.json), os artigos mais lidos do dia
na Wikipédia e posts recentes da Small Web; testa quais páginas aceitam abrir dentro do zap e grava
fresh.json. Roda todo dia no GitHub Actions.
"""
import asyncio, html, json, os, random, re, time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, quote
import aiohttp, feedparser

ORIGIN = os.environ.get("ORIGIN", "https://pan-data.github.io").lower().rstrip("/")
BUDGET = float(os.environ.get("TIME_BUDGET", "540"))
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
THEMES = set(json.loads(re.search(r"ZAP_THEMES\s*=\s*(\[.*?\])", open("i18n.js", encoding="utf-8").read(), re.S).group(1)))
NOW = datetime.now(timezone.utc)
T0 = time.time()
STATS = {"feeds": {}, "fail": [], "yt_status": {}}
DROP = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|ref_src|cmpid|ocid|ito|at_|CMP|dmcid|guccounter|ncid|sr_share|smid)", re.I)


def left():
    return BUDGET - (time.time() - T0)


def tags_ok(t):
    return " ".join(x for x in t.split() if x in THEMES)


def clean_url(u):
    try:
        p = urlsplit(u.strip())
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    q = urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not DROP.match(k)])
    return urlunsplit(("https", p.netloc, p.path or "/", q, ""))


def sid(u):
    return re.sub(r"^https?://", "", u).rstrip("/")


def clean_title(t):
    t = re.sub(r"<[^>]+>", "", html.unescape(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:150]


def when(e):
    for k in ("published_parsed", "updated_parsed", "created_parsed"):
        v = e.get(k)
        if v:
            try:
                return datetime(*v[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass
    return None


def frameable(headers, final_url, status):
    if status != 200 or not final_url.startswith("https://"):
        return False
    if "html" not in headers.get("Content-Type", "").lower():
        return False
    xfo = ",".join(headers.getall("X-Frame-Options", [])).lower()
    if any(x in xfo for x in ("deny", "sameorigin", "allow-from")):
        return False
    for csp in headers.getall("Content-Security-Policy", []):
        for d in csp.split(";"):
            parts = d.strip().split()
            if parts and parts[0].lower() == "frame-ancestors":
                srcs = [s.lower().rstrip("/") for s in parts[1:]]
                if not any(s in ("*", "https:") or s == ORIGIN for s in srcs):
                    return False
    return True


async def get_text(s, url, timeout=15, **kw):
    try:
        async with s.get(url, timeout=aiohttp.ClientTimeout(total=timeout), **kw) as r:
            if r.status != 200:
                return None
            return await r.text(errors="replace")
    except Exception:
        return None


async def get_bytes(s, url, timeout=15, **kw):
    """Feeds vão em bytes para o feedparser descobrir a codificação (evita "S�o Paulo")."""
    try:
        async with s.get(url, timeout=aiohttp.ClientTimeout(total=timeout), **kw) as r:
            if r.status != 200:
                return None
            return await r.read()
    except Exception:
        return None


async def probe(s, sem, url):
    """(abre dentro do zap?, endereço final) sem baixar a página inteira."""
    async with sem:
        if left() < 20:
            return None, url
        try:
            async with s.get(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=12)) as r:
                return frameable(r.headers, str(r.url), r.status), str(r.url)
        except Exception:
            return None, url


# ---------- páginas de feeds ----------
async def read_feed(s, sem, feed, via, tags, lang, keep=20, days=30):
    async with sem:
        txt = await get_bytes(s, feed)
    if not txt:
        STATS["fail"].append(feed)
        return []
    d = feedparser.parse(txt)
    out, cut = [], NOW - timedelta(days=days)
    for e in d.entries[:40]:
        link, t = clean_url(e.get("link") or ""), clean_title(e.get("title"))
        if not link or not t:
            continue
        w = when(e)
        if w and w < cut:
            continue
        out.append({"url": link, "title": t, "via": via, "tags": tags, "lang": lang, "w": w})
        if len(out) >= keep:
            break
    STATS["feeds"][via + " " + feed[-40:]] = [len(d.entries), len(out)]
    return out


# ---------- vídeos ----------
async def resolve_handles(s, sem, handles, cache):
    ids = {h: cache[h] for h in handles if cache.get(h)}
    async def one(h):
        async with sem:
            txt = await get_text(s, "https://www.youtube.com/" + h, cookies={"CONSENT": "YES+cb", "SOCS": "CAI"})
        if not txt:
            return
        m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', txt)
             or re.search(r'"externalId":"(UC[\w-]{22})"', txt) or re.search(r'"channelId":"(UC[\w-]{22})"', txt))
        if m:
            ids[h] = m.group(1)
    await asyncio.gather(*(one(h) for h in handles if h not in ids))
    return ids


YT_COOKIES = {"CONSENT": "YES+cb", "SOCS": "CAI"}


async def yt_feed(s, sem, cid):
    """Feed RSS do canal. O YouTube costuma recusar (503) quando os pedidos vêm de servidores: aí pula direto para a página."""
    if STATS["yt_status"].get("503", 0) > 12:
        return None
    for u in ("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid, "https://www.youtube.com/feeds/videos.xml?playlist_id=UU" + cid[2:]):
        async with sem:
            try:
                async with s.get(u, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    STATS["yt_status"][str(r.status)] = STATS["yt_status"].get(str(r.status), 0) + 1
                    if r.status == 200:
                        return await r.text(errors="replace")
            except Exception:
                STATS["yt_status"]["err"] = STATS["yt_status"].get("err", 0) + 1
        await asyncio.sleep(1 + random.random())
    return None


def walk_videos(o, out, seen):
    if isinstance(o, dict):
        v = o.get("videoRenderer") or o.get("gridVideoRenderer")
        if isinstance(v, dict) and v.get("videoId"):
            t = v.get("title") or {}
            title = "".join(r.get("text", "") for r in t.get("runs", [])) or t.get("simpleText", "")
            if v["videoId"] not in seen:
                seen.add(v["videoId"]); out.append((v["videoId"], title))
        lv = o.get("lockupViewModel")
        if isinstance(lv, dict) and lv.get("contentId") and "VIDEO" in str(lv.get("contentType", "")):
            md = ((lv.get("metadata") or {}).get("lockupMetadataViewModel") or {})
            title = (md.get("title") or {}).get("content", "")
            if lv["contentId"] not in seen:
                seen.add(lv["contentId"]); out.append((lv["contentId"], title))
        for k, x in o.items():
            if k not in ("reelItemRenderer", "shortsLockupViewModel", "reelShelfRenderer"):
                walk_videos(x, out, seen)
    elif isinstance(o, list):
        for x in o:
            walk_videos(x, out, seen)


async def yt_page(s, sem, cid):
    """Lê os vídeos mais novos direto da página do canal (aba Vídeos, sem Shorts)."""
    async with sem:
        txt = await get_text(s, f"https://www.youtube.com/channel/{cid}/videos", cookies=YT_COOKIES)
        await asyncio.sleep(0.5 + random.random())
    if not txt:
        STATS["yt_status"]["page_fail"] = STATS["yt_status"].get("page_fail", 0) + 1
        return None, []
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", txt, re.S) or re.search(r'ytInitialData"\]\s*=\s*(\{.*?\});\s*</script>', txt, re.S)
    name = re.search(r'<meta property="og:title" content="([^"]+)"', txt)
    if not m:
        return (html.unescape(name.group(1)) if name else None), []
    try:
        data = json.loads(m.group(1))
    except ValueError:
        return None, []
    out = []
    walk_videos(data, out, set())
    STATS["yt_status"]["page_ok"] = STATS["yt_status"].get("page_ok", 0) + 1
    return (html.unescape(name.group(1)) if name else None), out[:8]


async def read_channel(s, sem, h, cid, tags, lang, cache):
    txt = await yt_feed(s, sem, cid)
    out = []
    if txt:
        d, cut = feedparser.parse(txt), NOW - timedelta(days=540)
        name = clean_title(d.feed.get("title")) or h.lstrip("@")
        for e in d.entries:
            vid, link = e.get("yt_videoid"), e.get("link") or ""
            if not vid or "/shorts/" in link:
                continue
            w = when(e)
            if w and w < cut:
                continue
            out.append({"vid": vid, "title": clean_title(e.get("title")), "via": name, "tags": tags, "lang": lang})
            if len(out) >= 8:
                break
    if not out:
        name, vids = await yt_page(s, sem, cid)
        out = [{"vid": v, "title": clean_title(t), "via": clean_title(name) or h.lstrip("@"), "tags": tags, "lang": lang} for v, t in vids if t]
    if out:
        cache[h] = [[v["vid"], v["title"], v["via"]] for v in out]
    elif cache.get(h):
        out = [{"vid": v, "title": t, "via": n, "tags": tags, "lang": lang} for v, t, n in cache[h]]
        STATS["yt_status"]["reused"] = STATS["yt_status"].get("reused", 0) + 1
    else:
        STATS["fail"].append(h)
    STATS["feeds"][h] = [len(out), len(out)]
    return out


async def embeddable(s, sem, vid):
    async with sem:
        if left() < 20:
            return True
        try:
            u = "https://www.youtube.com/oembed?format=json&url=" + quote("https://www.youtube.com/watch?v=" + vid, safe="")
            async with s.get(u, timeout=aiohttp.ClientTimeout(total=10)) as r:
                return r.status == 200 or r.status >= 500
        except Exception:
            return True


async def read_vimeo(s, sem, feed, via, tags, lang):
    async with sem:
        txt = await get_bytes(s, feed)
    if not txt:
        STATS["fail"].append(feed)
        return []
    out = []
    for e in feedparser.parse(txt).entries[:30]:
        m = re.search(r"vimeo\.com/(?:.*/)?(\d{5,})", e.get("link") or "")
        if m:
            out.append([f"https://player.vimeo.com/video/{m.group(1)}?dnt=1", clean_title(e.get("title")), via, tags, lang, "v", f"https://vimeo.com/{m.group(1)}"])
    STATS["feeds"][via] = [len(out), len(out)]
    return out


# ---------- Wikipédia: o que o mundo está lendo ----------
async def wiki_now(s, sem):
    out, day = [], NOW - timedelta(days=1)
    async def one(lang):
        url = f"https://api.wikimedia.org/feed/v1/wikipedia/{lang}/featured/{day:%Y/%m/%d}"
        async with sem:
            txt = await get_text(s, url, headers={"User-Agent": "zap/1.0 (https://pan-data.github.io/zap/)", "Accept": "application/json"})
        if not txt:
            STATS["fail"].append("wiki-" + lang)
            return
        try:
            j = json.loads(txt)
        except ValueError:
            return
        arts = [a for a in (j.get("mostread") or {}).get("articles", [])][:30]
        for n in j.get("news") or []:
            arts += n.get("links") or []
        if j.get("tfa"):
            arts.append(j["tfa"])
        n = 0
        for a in arts:
            t = a.get("title") or ""
            if not t or ":" in t or t in ("Main_Page",):
                continue
            nice = (a.get("normalizedtitle") or (a.get("titles") or {}).get("normalized") or t.replace("_", " "))
            out.append([f"https://{lang}.wikipedia.org/wiki/{quote(t, safe='()_,:-')}", clean_title(nice), "Wikipedia", "atualidades curioso", lang, "w"])
            n += 1
        STATS["feeds"]["wiki-" + lang] = [len(arts), n]
    await asyncio.gather(*(one(l) for l in ("en", "pt", "it", "es", "fr", "de")))
    return out


# ---------- Small Web: posts recentes de sites pessoais ----------
async def small_web(s, sem, n=900):
    txt = await get_text(s, "https://raw.githubusercontent.com/kagisearch/smallweb/main/smallweb.txt", timeout=30)
    if not txt:
        STATS["fail"].append("smallweb.txt")
        return []
    feeds = [l.strip() for l in txt.splitlines() if l.strip().startswith("http")]
    random.shuffle(feeds)
    cut = NOW - timedelta(days=120)
    async def one(f):
        async with sem:
            if left() < 200:
                return None
            t = await get_bytes(s, f, timeout=8)
        if not t:
            return None
        d = feedparser.parse(t)
        for e in d.entries[:5]:
            w = when(e)
            link, title = clean_url(e.get("link") or ""), clean_title(e.get("title"))
            if link and title and w and w >= cut:
                return {"url": link, "title": title, "via": urlsplit(link).netloc.replace("www.", ""), "tags": "web ler", "lang": "", "w": w}
        return None
    res = await asyncio.gather(*(one(f) for f in feeds[:n]))
    out = [r for r in res if r]
    STATS["feeds"]["smallweb"] = [n, len(out)]
    return out


async def main():
    cfg = json.load(open("feeds.json", encoding="utf-8"))
    try:
        prev = json.load(open("prev_fresh.json", encoding="utf-8"))
    except Exception:
        prev = {}
    conn = aiohttp.TCPConnector(limit=120, limit_per_host=4, ttl_dns_cache=600)
    async with aiohttp.ClientSession(connector=conn, headers=UA) as s:
        sem = asyncio.Semaphore(60)
        # vídeos
        handles = [v[0] for v in cfg["videos"]]
        ids = await resolve_handles(s, asyncio.Semaphore(8), handles, prev.get("yt_ids", {}))
        STATS["yt_missing"] = [h for h in handles if h not in ids]
        ysem, ycache = asyncio.Semaphore(3), dict(prev.get("yt_cache", {}))
        chans = await asyncio.gather(*(read_channel(s, ysem, h, ids[h], tags_ok(t), l, ycache) for h, t, l in cfg["videos"] if h in ids))
        vids = [v for c in chans for v in c]
        esem = asyncio.Semaphore(16)
        oks = await asyncio.gather(*(embeddable(s, esem, v["vid"]) for v in vids))
        videos = [[f"https://www.youtube-nocookie.com/embed/{v['vid']}?rel=0&playsinline=1", v["title"], v["via"], v["tags"], v["lang"], "v",
                   f"https://www.youtube.com/watch?v={v['vid']}"] for v, ok in zip(vids, oks) if ok]
        for f, via, t, l in cfg.get("vimeo", []):
            videos += await read_vimeo(s, sem, f, via, tags_ok(t), l)
        # páginas
        pages = [p for lst in await asyncio.gather(*(read_feed(s, sem, f, via, tags_ok(t), l) for f, via, t, l in cfg["pages"])) for p in lst]
        wnow = await wiki_now(s, sem)
        small = await small_web(s, sem)
        seen, uniq = set(), []
        for p in pages + small:
            k = sid(p["url"])
            if k not in seen:
                seen.add(k)
                uniq.append(p)
        res = await asyncio.gather(*(probe(s, sem, p["url"]) for p in uniq))
    items, nf = [], []
    for p, (ok, final) in zip(uniq, res):
        final = clean_url(final) or p["url"]
        row = [final if ok else p["url"], p["title"], p["via"], p["tags"], p["lang"]]
        if ok:
            items.append(row + ["p"])
        elif ok is False and not p["tags"].startswith("web"):
            nf.append(row + ["n"])
    random.shuffle(nf)
    out = {"updated": NOW.isoformat(timespec="seconds"), "yt_ids": ids, "yt_cache": ycache,
           "items": items + videos + wnow + nf[:900],
           "stats": {"pages": len(items), "videos": len(videos), "wiki": len(wnow), "cards": min(len(nf), 900),
                     "checked": len(uniq), "secs": round(time.time() - T0), **STATS}}
    json.dump(out, open("fresh.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"páginas que abrem no zap: {len(items)} de {len(uniq)} | vídeos: {len(videos)} | wikipédia hoje: {len(wnow)} | cartões: {min(len(nf), 900)} | {round(time.time() - T0)}s")
    print("feeds com falha:", len(STATS["fail"]), STATS["fail"][:40])
    print("canais não encontrados:", STATS["yt_missing"])


if __name__ == "__main__":
    asyncio.run(main())
