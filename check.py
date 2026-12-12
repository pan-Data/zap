"""Zap! — testa quais sites aceitam aparecer dentro do Zap! e grava ok.json.

Roda no GitHub Actions toda semana. Para cada site, abre a página inicial e lê só os
cabeçalhos: se o site proíbe ser mostrado dentro de outra página (X-Frame-Options ou
frame-ancestors), ou não responde, ele fica de fora.
"""
import asyncio, json, os, random, re, time
from datetime import datetime, timezone
import aiohttp

ORIGIN = os.environ.get("ORIGIN", "").lower().rstrip("/")
BUDGET = float(os.environ.get("TIME_BUDGET", "900"))
CATALOG_ONLY = os.environ.get("CATALOG_ONLY") == "1"  # só a seleção feita à mão; o resto vem da última checagem
UA = {"User-Agent": "Mozilla/5.0 (compatible; ZapCheck/1.0; checks whether a homepage can be shown in a frame)",
      "Accept": "text/html,application/xhtml+xml"}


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
                if not any(s in ("*", "https:") or (ORIGIN and s == ORIGIN) for s in srcs):
                    return False
    return True


async def probe(session, sem, url):
    async with sem:
        try:
            async with session.get(url, allow_redirects=True, max_redirects=6,
                                   timeout=aiohttp.ClientTimeout(total=12)) as r:
                return str(r.url) if frameable(r.headers, str(r.url), r.status) else None
        except Exception:
            return None


def load_lists():
    rede, k = {"web": [], "tiny": []}, None
    for line in open("rede.txt", encoding="utf-8"):
        v = line.strip()
        if not v:
            continue
        if v.startswith("#"):
            k = v[1:]
            continue
        if k in rede:
            rede[k].append("https://" + re.sub(r"^https?://", "", v))
    cat = re.findall(r'^\["(https://[^"]+)"', open("catalogo.js", encoding="utf-8").read(), re.M)
    return rede, cat


async def main():
    t0 = time.time()
    rede, cat = load_lists()
    sem = asyncio.Semaphore(250)
    conn = aiohttp.TCPConnector(limit=250, limit_per_host=4, ttl_dns_cache=600)
    if CATALOG_ONLY:
        try:
            old = json.load(open("ok.json", encoding="utf-8"))
        except Exception:
            old = None
        if old and old.get("web"):
            async with aiohttp.ClientSession(connector=conn, headers=UA) as s:
                res = await asyncio.gather(*(probe(s, sem, u) for u in cat))
            old["sel"] = [re.sub(r"^https?://", "", u).rstrip("/") for u, ok in zip(cat, res) if ok]
            old["checked_sel"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            json.dump(old, open("ok.json", "w", encoding="utf-8"), separators=(",", ":"))
            print("seleção:", len(old["sel"]), "de", len(cat), f"({time.time() - t0:.0f}s) — web e tiny da última checagem")
            return
    out = {"checked": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sel": [], "web": [], "tiny": [], "live": {}}
    async with aiohttp.ClientSession(connector=conn, headers=UA) as s:
        # seleção feita à mão
        res = await asyncio.gather(*(probe(s, sem, u) for u in cat))
        out["sel"] = [re.sub(r"^https?://", "", u).rstrip("/") for u, ok in zip(cat, res) if ok]
        # fontes que sorteiam páginas na hora (uma amostra de cada)
        live = {"wiki": "https://en.wikipedia.org/wiki/Special:Random", "voyage": "https://en.wikivoyage.org/wiki/Special:Random",
                "commons": "https://commons.wikimedia.org/wiki/Special:Random/File", "xkcd": "https://c.xkcd.com/random/comic/"}
        for k, u in live.items():
            out["live"][k] = bool(await probe(s, sem, u))
        wiby = await asyncio.gather(*(probe(s, sem, "https://wiby.me/surprise/") for _ in range(6)))
        out["live"]["wiby"] = sum(1 for x in wiby if x) >= 3
        # web independente, em lotes, até o tempo acabar
        for k in ("tiny", "web"):
            urls = rede[k][:]
            random.shuffle(urls)
            seen_hosts = set()
            for i in range(0, len(urls), 2000):
                if time.time() - t0 > BUDGET:
                    break
                batch = urls[i:i + 2000]
                res = await asyncio.gather(*(probe(s, sem, u) for u in batch))
                for final in res:
                    if not final:
                        continue
                    h = re.sub(r"^https://", "", final).split("/")[0].lower()
                    if h in seen_hosts:
                        continue
                    seen_hosts.add(h)
                    out[k].append(re.sub(r"^https://", "", final))
                print(f"{k}: {i + len(batch)} testados, {len(out[k])} aceitam aparecer no Zap! ({time.time() - t0:.0f}s)", flush=True)
    # se a checagem anterior achou mais sites, junta com ela
    try:
        old = json.load(open("ok.json", encoding="utf-8"))
        for k in ("web", "tiny"):
            if len(out[k]) < len(old.get(k, [])):
                out[k] = sorted(set(out[k]) | set(old[k]))
            if old.get(k + "_ok"):  # guarda o que já passou no teste de navegador
                still = set(out[k])
                out[k + "_ok"] = [u for u in old[k + "_ok"] if u in still]
    except Exception:
        pass
    json.dump(out, open("ok.json", "w", encoding="utf-8"), separators=(",", ":"))
    print("seleção:", len(out["sel"]), "de", len(cat), "| ao vivo:", out["live"], "| web:", len(out["web"]), "| tiny:", len(out["tiny"]))


if __name__ == "__main__":
    asyncio.run(main())
