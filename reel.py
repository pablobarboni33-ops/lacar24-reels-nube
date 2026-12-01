# Reel de LÁCAR 24: foto en movimiento + titular + locución es-AR. Uso: python reel.py <post_id> [salida.mp4]
import sys, re, html, json, asyncio, subprocess, urllib.request, tempfile, os
from PIL import Image, ImageDraw, ImageFont
import edge_tts
SITE = "https://lacar24.com.ar"
DOM = "lacar24.com.ar"
VOZ = os.environ.get("VOZ", "es-AR-ElenaNeural")
MUS = os.environ.get("MUSICA_VOL", "0.4")  # volumen del fondo musical antes del ducking (la voz siempre queda por encima)
def _fuente():
    # Fuente libre (DejaVu Serif Bold, viene con Ubuntu): el repo es publico y no se redistribuyen fuentes con licencia.
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSerif-Bold.ttf", "C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf"):
        if os.path.exists(p): return p
    raise SystemExit("falta una fuente serif en negrita")
FONT = _fuente()
LOGO = os.path.join(os.path.dirname(__file__), "logo.jpg")
AZUL, AZUL_OSC = (0, 95, 204), (8, 27, 51)

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()

def nota(pid):
    d = json.loads(get(f"{SITE}/wp-json/wp/v2/posts/{pid}?_embed=wp:featuredmedia"))
    t = html.unescape(re.sub("<[^>]+>", "", d["title"]["rendered"])).strip()
    ex = html.unescape(re.sub("<[^>]+>", "", d["excerpt"]["rendered"])).strip()
    return t, ex, d["_embedded"]["wp:featuredmedia"][0]["source_url"]

def wrap(draw, txt, font, ancho):
    lin, cur = [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= ancho: cur = t
        else: lin.append(cur); cur = w
    return lin + [cur]

def overlay(titulo, ruta):
    W, H = 1080, 1920
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for s in range(54, 34, -2):
        f = ImageFont.truetype(FONT, s); lin = wrap(d, titulo, f, W - 120)
        if len(lin) <= 7: break
    alto = len(lin) * int(s * 1.45) + 150
    y0 = H - alto - 140
    d.rectangle([0, y0, W, H], fill=AZUL_OSC + (238,)); d.rectangle([0, y0, W, y0 + 10], fill=AZUL + (255,))
    y = y0 + 50
    for l in lin: d.text((60, y), l, font=f, fill="white"); y += int(s * 1.45)
    d.text((60, H - 110), "LÁCAR 24  ·  " + DOM, font=ImageFont.truetype(FONT, 30), fill=(200, 214, 232))
    d.rectangle([0, 0, W, 130], fill=AZUL_OSC + (220,)); d.rectangle([0, 130, W, 138], fill=AZUL + (255,))
    lg = Image.open(LOGO).convert("RGB").resize((90, 90)); m = Image.new("L", (90, 90), 0); ImageDraw.Draw(m).ellipse((0, 0, 89, 89), fill=255)
    im.paste(lg, (50, 20), m)
    d.text((165, 42), DOM, font=ImageFont.truetype(FONT, 40), fill="white")
    im.save(ruta)

ACORDES = [(110, 164.81, 220, 261.63, 329.63), (87.31, 130.81, 174.61, 220, 261.63), (130.81, 196, 261.63, 329.63), (98, 146.83, 196, 246.94, 293.66)]

def musica(ruta):
    """Pad ambiente propio (sin derechos de autor): 4 acordes de 4 s (Am, F, C, G) en bucle, suave y sin melodia para no competir con la voz."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]; fc = []; n = 0; seg = []
    for k, ac in enumerate(ACORDES):
        ini = n
        for f in ac:
            cmd += ["-f", "lavfi", "-t", "4.6", "-i", f"sine=frequency={f}:sample_rate=44100"]; n += 1
        ins = "".join(f"[{j}:a]" for j in range(ini, n))
        fc.append(f"{ins}amix=inputs={len(ac)}:normalize=0,afade=t=in:d=0.6,afade=t=out:st=4:d=0.6,atrim=0:4.6,asetpts=PTS-STARTPTS[c{k}]")
    fc.append("[c0][c1][c2][c3]concat=n=4:v=0:a=1,tremolo=f=0.3:d=0.35,lowpass=f=1300,aformat=sample_fmts=fltp:channel_layouts=stereo[m]")
    subprocess.check_call(cmd + ["-filter_complex", ";".join(fc), "-map", "[m]", ruta])

async def voz(txt, ruta):
    await edge_tts.Communicate(txt, VOZ, rate="+0%", pitch="-2Hz").save(ruta)

def main():
    pid = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else f"reel-{pid}.mp4"
    t, ex, img = nota(pid)
    guion = f"{t}. {ex}. Nota completa en lácar veinticuatro punto com punto ar."
    tmp = tempfile.mkdtemp()
    open(f"{tmp}/foto", "wb").write(get(img))
    Image.open(f"{tmp}/foto").convert("RGB").save(f"{tmp}/foto.jpg", quality=92)
    overlay(t, f"{tmp}/ov.png")
    musica(f"{tmp}/musica.wav")
    asyncio.run(voz(guion, f"{tmp}/voz.mp3"))
    dur = min(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{tmp}/voz.mp3"]).decode()) + 0.8, 85)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", f"{tmp}/foto.jpg",
        "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", f"{tmp}/ov.png", "-i", f"{tmp}/voz.mp3", "-stream_loop", "-1", "-i", f"{tmp}/musica.wav",
        "-filter_complex",
        f"[0:v]split=2[x][y];[x]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:10[bg];[y]scale='if(gte(iw/ih,1080/1300),-2,1080)':'if(gte(iw/ih,1080/1300),1300,-2)',crop=1080:1300:x='(iw-1080)*t/{dur}':y=0[fg];[bg][fg]overlay=0:100[b];[b][1:v]overlay=0:0,format=yuv420p[o];[2:a]asplit=2[vz][vs];[3:a]volume={MUS}[m0];[m0][vs]sidechaincompress=threshold=0.02:ratio=14:attack=15:release=450[mduck];[vz][mduck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9,afade=t=out:st={dur-1.2}:d=1.2[a]",
        "-map", "[o]", "-map", "[a]", "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "160k", "-shortest", out])
    print(out, round(dur, 1), "s")
if __name__ == "__main__": main()
