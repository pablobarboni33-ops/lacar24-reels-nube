# Reel diario del pronóstico (7:00 hora argentina): Open-Meteo (gratis) -> video con locución y música -> reel + historia en @lacar24noticias.
import os, sys, math, asyncio, subprocess, tempfile, datetime, requests
from PIL import Image, ImageDraw, ImageFont
import reel
SITE, G = reel.SITE, "https://graph.facebook.com/v21.0"
TOK, IG = os.environ["META_PAGE_TOKEN"], os.environ["META_IG_USER_ID"]
WPA = (os.environ["WP_USER"], os.environ["WP_APP_PASSWORD"])
LUGARES = [("San Martín de los Andes", -40.157, -71.353), ("Junín de los Andes", -39.951, -71.069), ("Villa La Angostura", -40.763, -71.646)]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

def estado(c):  # WMO -> (texto, icono)
    if c == 0: return "despejado", "sol"
    if c in (1, 2): return "parcialmente nublado", "solnube"
    if c == 3: return "nublado", "nube"
    if c in (45, 48): return "con niebla", "nube"
    if 51 <= c <= 67 or 80 <= c <= 82: return "con lluvia", "lluvia"
    if 71 <= c <= 77 or c in (85, 86): return "con nevadas", "nieve"
    if c >= 95: return "con tormentas", "lluvia"
    return "variable", "nube"

def pronostico():
    import time
    for i in range(8):  # Open-Meteo a veces responde 503: reintenta con espera
        try: r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=60, params={
            "latitude": ",".join(str(l[1]) for l in LUGARES), "longitude": ",".join(str(l[2]) for l in LUGARES),
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_gusts_10m_max",
            "timezone": "America/Argentina/Buenos_Aires", "forecast_days": 1}).json()
        except Exception as e: r = {"error": True, "reason": repr(e)}
        if "error" not in (r if isinstance(r, dict) else {}) and r: break
        print("open-meteo reintento", i + 1, str(r)[:100]); time.sleep(15 * (i + 1))
    else:
        print("::error::Open-Meteo no respondio:", str(r)[:150]); sys.exit(1)
    r = r if isinstance(r, list) else [r]
    out = []
    for (n, _, _), d in zip(LUGARES, r):
        x = d["daily"]; t, ic = estado(x["weather_code"][0])
        out.append(dict(n=n, t=t, ic=ic, mx=round(x["temperature_2m_max"][0]), mn=round(x["temperature_2m_min"][0]),
                        ll=x["precipitation_probability_max"][0] or 0, rf=round(x["wind_gusts_10m_max"][0])))
    return out

def icono(d, ic, cx, cy, s):
    sol, nub, azul = (255, 197, 40), (226, 234, 245), (96, 165, 250)
    def nube(x, y, k=1.0):
        for ox, oy, rr in ((-34, 6, 28), (0, -8, 38), (36, 8, 26)):
            d.ellipse((x + ox * k - rr * k, y + oy * k - rr * k, x + ox * k + rr * k, y + oy * k + rr * k), fill=nub)
        d.rectangle((x - 34 * k, y + 6 * k, x + 36 * k, y + 34 * k), fill=nub)
    if ic in ("sol", "solnube"):
        px, py = (cx - 22, cy - 18) if ic == "solnube" else (cx, cy)
        r = 36 if ic == "sol" else 28
        for a in range(0, 360, 45):
            d.line((px + math.cos(math.radians(a)) * (r + 10), py + math.sin(math.radians(a)) * (r + 10), px + math.cos(math.radians(a)) * (r + 24), py + math.sin(math.radians(a)) * (r + 24)), fill=sol, width=6)
        d.ellipse((px - r, py - r, px + r, py + r), fill=sol)
    if ic in ("nube", "solnube", "lluvia", "nieve"):
        nube(cx + (14 if ic == "solnube" else 0), cy + (14 if ic == "solnube" else -10), 1.0)
    if ic == "lluvia":
        for i in (-30, 0, 30): d.line((cx + i, cy + 38, cx + i - 10, cy + 70), fill=azul, width=7)
    if ic == "nieve":
        for i in (-30, 0, 30): d.ellipse((cx + i - 7, cy + 46, cx + i + 7, cy + 60), fill="white")

def tarjeta(datos, fecha, ruta):
    W, H = 1080, 1920; azul, osc = reel.AZUL, reel.AZUL_OSC
    im = Image.new("RGB", (W, H), osc); d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H; d.line((0, y, W, y), fill=(int(8 + 0 * k), int(27 + 50 * (1 - k)), int(51 + 110 * (1 - k))))
    F = lambda s: ImageFont.truetype(reel.FONT, s)
    d.rectangle([0, 0, W, 130], fill=osc); d.rectangle([0, 130, W, 138], fill=azul)
    lg = Image.open(reel.LOGO).convert("RGB").resize((90, 90)); m = Image.new("L", (90, 90), 0); ImageDraw.Draw(m).ellipse((0, 0, 89, 89), fill=255)
    im.paste(lg, (50, 20), m); d.text((165, 42), reel.DOM, font=F(40), fill="white")
    d.text((60, 190), "EL TIEMPO HOY", font=F(78), fill="white")
    d.text((60, 290), fecha, font=F(42), fill=(200, 214, 232))
    y = 400
    for z in datos:
        d.rounded_rectangle((50, y, W - 50, y + 400), radius=28, fill=(8, 27, 51), outline=azul, width=4)
        d.text((90, y + 30), z["n"], font=F(46), fill="white")
        icono(d, z["ic"], 190, y + 230, 1)
        d.text((340, y + 110), f'{z["mx"]}°', font=F(130), fill=(255, 197, 40)); d.text((620, y + 160), f'/ {z["mn"]}°', font=F(70), fill=(147, 197, 253))
        d.text((340, y + 270), z["t"].capitalize(), font=F(40), fill="white")
        d.text((340, y + 325), f'Lluvia {z["ll"]}%   ·   Ráfagas {z["rf"]} km/h', font=F(32), fill=(200, 214, 232))
        y += 440
    d.rectangle([0, H - 150, W, H], fill=osc); d.rectangle([0, H - 150, W, H - 142], fill=azul)
    d.text((60, H - 100), "LÁCAR 24  ·  " + reel.DOM, font=F(30), fill=(200, 214, 232))
    im.save(ruta)

def guion(datos, fecha):
    p = [f"Buenos días. Así viene el tiempo hoy, {fecha}."]
    for z in datos:
        s = f'En {z["n"]}, {z["t"]}. Máxima de {z["mx"]} grados y mínima de {z["mn"]}.'
        if z["ll"] >= 40: s += f' Probabilidad de lluvia: {z["ll"]} por ciento.'
        if z["rf"] >= 45: s += f' Ojo con las ráfagas, de hasta {z["rf"]} kilómetros por hora.'
        p.append(s)
    p.append("Más información en lácar veinticuatro punto com punto ar.")
    return " ".join(p)

def main():
    ahora = datetime.datetime.utcnow() - datetime.timedelta(hours=3)
    fecha = f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]}"
    cap0 = f"Pronóstico del tiempo para hoy, {fecha}"
    caps = requests.get(f"{G}/{IG}/media", params={"fields": "caption", "limit": 30, "access_token": TOK}, timeout=60).json().get("data", [])
    if not os.environ.get("FORZAR") and any(c.get("caption", "").startswith(cap0) for c in caps):
        print("ya publicado hoy"); return
    datos = pronostico(); tmp = tempfile.mkdtemp(); out = "clima.mp4"
    tarjeta(datos, fecha, f"{tmp}/t.png"); reel.musica(f"{tmp}/musica.wav")
    asyncio.run(reel.voz(guion(datos, fecha), f"{tmp}/voz.mp3"))
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{tmp}/voz.mp3"]).decode()) + 0.8
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", f"{tmp}/t.png", "-i", f"{tmp}/voz.mp3",
        "-stream_loop", "-1", "-i", f"{tmp}/musica.wav", "-filter_complex",
        f"[0:v]format=yuv420p[o];[1:a]asplit=2[vz][vs];[2:a]volume={reel.MUS}[m0];[m0][vs]sidechaincompress=threshold=0.02:ratio=14:attack=15:release=450[mduck];[vz][mduck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9,afade=t=out:st={dur-1.2}:d=1.2[a]",
        "-map", "[o]", "-map", "[a]", "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "160k", "-shortest", out])
    r = requests.post(f"{SITE}/wp-json/wp/v2/media", data=open(out, "rb").read(), auth=WPA, timeout=180,
                      headers={"Content-Disposition": f'attachment; filename="clima-{ahora:%Y%m%d}.mp4"', "Content-Type": "video/mp4"})
    if "source_url" not in r.json(): print("::error::WP upload", r.status_code, str(r.json())[:200]); sys.exit(1)
    url = r.json()["source_url"]
    cap = f"{cap0}\n\n" + "\n".join(f'{z["n"]}: máx {z["mx"]}° / mín {z["mn"]}°, {z["t"]}' for z in datos) + "\n\nMás en lacar24.com.ar (link en la bio)\n\n#Lacar24 #SanMartindelosAndes #Neuquén #ElTiempo #Pronóstico"
    for nombre, dd in (("reel", {"media_type": "REELS", "video_url": url, "caption": cap, "share_to_feed": "true"}), ("historia", {"media_type": "STORIES", "video_url": url})):
        c = requests.post(f"{G}/{IG}/media", data={**dd, "access_token": TOK}, timeout=60).json()
        if "id" not in c: print("::error::IG", nombre, str(c)[:150]); continue
        for _ in range(40):
            s = requests.get(f"{G}/{c['id']}", params={"fields": "status_code", "access_token": TOK}, timeout=30).json().get("status_code")
            if s in ("FINISHED", "ERROR", "EXPIRED"): break
            import time; time.sleep(8)
        m = requests.post(f"{G}/{IG}/media_publish", data={"creation_id": c["id"], "access_token": TOK}, timeout=60).json()
        print(nombre, "OK" if "id" in m else "::error::IG " + str(m)[:150])
try: main()
except SystemExit: raise
except Exception as e:
    import traceback; print("::error::" + repr(e)[:200]); traceback.print_exc(); sys.exit(1)
