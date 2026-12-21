# Corre en GitHub Actions (lo dispara el Worker cada hora): busca notas de las últimas 24 h sin reel, arma el video y publica reel + historia en @lacar24noticias.
import os, re, html, sys, shutil, subprocess, time, datetime, requests
if not shutil.which("ffprobe"):
    subprocess.check_call("sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg", shell=True)
SITE = "https://lacar24.com.ar"
G = "https://graph.facebook.com/v21.0"
TOK, IG = os.environ["META_PAGE_TOKEN"], os.environ["META_IG_USER_ID"]
WPA = (os.environ["WP_USER"], os.environ["WP_APP_PASSWORD"])
MAX = 5  # reels por corrida (el Worker dispara cada hora): a mayor cantidad, mejor
desde = (datetime.datetime.utcnow() - datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
posts = None
for _i in range(5):
    try:
        posts = requests.get(f"{SITE}/wp-json/wp/v2/posts", params={"per_page": 30, "after": desde, "_fields": "id,title,featured_media"}, timeout=60).json(); break
    except requests.RequestException as e:
        print("sitio no responde, reintento", _i + 1, type(e).__name__); time.sleep(30)
if posts is None:
    print("sitio inaccesible: se reintenta en la proxima corrida"); sys.exit(0)
caps = requests.get(f"{G}/{IG}/media", params={"fields": "caption", "limit": 50, "access_token": TOK}, timeout=60).json().get("data", [])
hechos = " ".join(c.get("caption", "") for c in caps)
def limpio(p): return html.unescape(re.sub("<[^>]+>", "", p["title"]["rendered"])).strip()
import unicodedata
STOP = set("martin andes junin angostura villa neuquen municipal municipio provincia provincial ciudad nueva nuevo para sobre entre desde hasta tras ante luego mientras anuncian anuncio lacar".split())
def pal(t):
    t = unicodedata.normalize("NFD", t.lower()); t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {w for w in re.findall(r"[a-z0-9]{5,}", t) if w not in STOP}
def repetida(t, previos):
    a = pal(t)
    return any(len(a & b) >= 2 or (a and b and len(a & b) / len(a | b) >= 0.4) for b in previos)
previos = [pal(c.get("caption", "").split(chr(10))[0]) for c in caps]
pend = []
for p in posts:
    if not p.get("featured_media") or limpio(p) in hechos or repetida(limpio(p), previos): continue
    pend.append(p); previos.append(pal(limpio(p)))
    if len(pend) >= MAX: break
if os.environ.get("FORZAR_ID"):  # prueba manual: sube ese post aunque sea repetido
    pend = [p for p in posts if str(p["id"]) == os.environ["FORZAR_ID"]][:1]
print("pendientes:", [p["id"] for p in pend])
LOG = []
def avisar(txt):
    t, c = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_OWNER_CHAT_ID")
    if t and c:
        try: requests.post(f"https://api.telegram.org/bot{t}/sendMessage", data={"chat_id": c, "text": txt[:3500]}, timeout=30)
        except Exception: pass
def esperar(cid):
    for _ in range(40):
        s = requests.get(f"{G}/{cid}", params={"fields": "status_code", "access_token": TOK}, timeout=30).json().get("status_code")
        if s == "FINISHED": return
        if s in ("ERROR", "EXPIRED"): raise RuntimeError(s)
        time.sleep(8)
    raise RuntimeError("timeout")
for p in pend:
    i, t = p["id"], limpio(p)
    out = f"reel-{i}.mp4"
    try:
        try:
            subprocess.check_call([sys.executable, "noticiero.py", str(i), out])  # formato noticiero con presentadora virtual
        except Exception as e:
            print("::warning::noticiero fallo, uso el reel clasico:", str(e)[:120])
            subprocess.check_call([sys.executable, "reel.py", str(i), out])  # respaldo: el reel de siempre
    except Exception as e:
        LOG.append(f"{i} video ERROR {str(e)[:120]}"); print(LOG[-1]); continue
    r = requests.post(f"{SITE}/wp-json/wp/v2/media", data=open(out, "rb").read(), auth=WPA, timeout=180,
                      headers={"Content-Disposition": f'attachment; filename="{out}"', "Content-Type": "video/mp4"})
    if "source_url" not in r.json():
        print("::error::largos WP_USER", len(WPA[0]), "WP_APP_PASSWORD", len(WPA[1]), "espacios", WPA[1].count(" "), "borde", WPA[0]!=WPA[0].strip() or WPA[1]!=WPA[1].strip(), "salto", chr(10) in WPA[1]+WPA[0]); print("::error::WP upload", r.status_code, str(r.json())[:200]); continue
    url = r.json()["source_url"]
    portada = None  # portada del reel = primer cuadro (la foto de la nota); si algo falla, Instagram usa el primer cuadro igual
    try:
        subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-frames:v", "1", "-q:v", "2", f"portada-{i}.jpg"])
        rp = requests.post(f"{SITE}/wp-json/wp/v2/media", data=open(f"portada-{i}.jpg", "rb").read(), auth=WPA, timeout=120,
                           headers={"Content-Disposition": f'attachment; filename="portada-{i}.jpg"', "Content-Type": "image/jpeg"})
        portada = rp.json().get("source_url")
    except Exception as e:
        print("::warning::sin portada:", str(e)[:100])
    cap =f"{t}\n\nNota completa en lacar24.com.ar (link en la bio)\n\n#Lacar24 #SanMartindelosAndes #Neuquén #Noticias"
    for nombre, d in (("reel", {"media_type": "REELS", "video_url": url, "caption": cap, "share_to_feed": "true", **({"cover_url": portada} if portada else {})}), ("historia", {"media_type": "STORIES", "video_url": url})):
        try:
            c = requests.post(f"{G}/{IG}/media", data={**d, "access_token": TOK}, timeout=60).json()
            if "id" not in c: raise RuntimeError(str(c)[:140] + " | largos TOK " + str(len(TOK)) + " IG " + str(len(IG)))
            esperar(c["id"])
            m = requests.post(f"{G}/{IG}/media_publish", data={"creation_id": c["id"], "access_token": TOK}, timeout=60).json()
            LOG.append(f"{i} {nombre} " + ("OK" if "id" in m else str(m)[:150])); print(LOG[-1] if "id" in m else "::error::IG " + LOG[-1])
        except Exception as e:
            LOG.append(f"{i} {nombre} ERROR {str(e)[:150]}"); print("::error::IG " + LOG[-1])

if LOG: avisar("Reels Lacar 24:" + chr(10) + chr(10).join(LOG))
if os.environ.get("DIAG"):
    avisar("Modos en la nube: " + ", ".join(f"{k}={os.environ.get(k) or '(vacio)'}" for k in ("SOCIAL_MODE", "SOCIAL_LEVEL", "MAIL_MODE", "ATENCION_MODE", "CAPTACION_ACTIVA")) + f" | pendientes reels: {[p['id'] for p in pend]}")
