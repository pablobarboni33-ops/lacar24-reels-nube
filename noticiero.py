# Reel formato noticiero de LÁCAR 24: la presentadora abre, la foto de la nota aparece como una tarjeta flotante a su lado, se agranda a pantalla completa
# con movimiento suave mientras suena la locución, y la presentadora cierra. Con efectos "whoosh" de transición.
# Uso: python noticiero.py <post_id> [salida.mp4]. No toca reel.py ni run.py: reutiliza sus funciones.
import sys, os, subprocess, tempfile, asyncio, wave, struct, math, random
from PIL import Image, ImageDraw, ImageFont
import edge_tts
import reel
from reel import get, nota, wrap, musica, voz, FONT, LOGO, AZUL, AZUL_OSC, DOM, MUS
AQUI = os.path.dirname(os.path.abspath(__file__))
PRES = os.path.join(AQUI, "assets", "presentadora")
INTRO, OUTRO, IDLE = (os.path.join(PRES, n) for n in ("intro.mp4", "outro.mp4", "idle.mp4"))
W, H = 1080, 1920
VT, VB = 146, 1210          # ventana de video: y de 146 a 1210
A = VB - VT                 # alto de la ventana
TICK_Y = 1722
TICKER = "LÁCAR 24  ·  lacar24.com.ar  ·  Noticias de Lácar y la región  ·  Seguinos en Instagram   ●   "
HOLD0, SHR, ZOOM = 0.5, 0.8, 1.4   # el reel arranca con la foto a pantalla completa (primer cuadro = portada), se achica a tarjeta junto a la presentadora y se agranda al empezar la locución
HI = 120                                   # el zoom se renderiza a 120 cuadros y se mezclan de a 3 para lograr desenfoque de movimiento (efecto fluido)
SW, MARCO, RAD, PADS = 380, 14, 64, 70   # ancho de la tarjeta chica, marco blanco, radio de las esquinas, margen para la sombra
SS = 2                                     # supersampling del movimiento de la foto (evita saltos de 1 px y da más calidad)

def f(s): return ImageFont.truetype(FONT, s)

def comun(titulo, ruta):
    """Gráficos fijos del noticiero: barra superior, cintillo con el titular, cinta del ticker y aviso de IA. La ventana de video queda transparente."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, VT], fill=AZUL_OSC + (255,)); d.rectangle([0, VT - 8, W, VT], fill=AZUL + (255,))
    lg = Image.open(LOGO).convert("RGB").resize((90, 90)); m = Image.new("L", (90, 90), 0); ImageDraw.Draw(m).ellipse((0, 0, 89, 89), fill=255)
    im.paste(lg, (50, 24), m)
    d.text((165, 30), "LÁCAR 24", font=f(46), fill="white"); d.text((165, 86), "NOTICIAS", font=f(28), fill=(200, 214, 232))
    d.rectangle([0, VB, W, H], fill=AZUL_OSC + (255,))
    d.rectangle([0, VB, 330, VB + 58], fill=AZUL + (255,)); d.text((28, VB + 8), "LO ÚLTIMO", font=f(34), fill="white")
    d.rectangle([0, VB + 58, W, VB + 66], fill=AZUL + (255,))
    for s in range(72, 33, -2):
        fn = f(s); lin = wrap(d, titulo, fn, W - 120)
        if len(lin) * int(s * 1.35) <= 420: break
    y = VB + 100
    for l in lin: d.text((60, y), l, font=fn, fill="white"); y += int(s * 1.35)
    d.rectangle([0, TICK_Y - 8, W, TICK_Y + 70], fill=AZUL + (255,))
    d.text((60, 1815), "Presentadora virtual generada con IA", font=f(30), fill=(200, 214, 232))
    d.text((60, 1860), DOM, font=f(26), fill=(140, 165, 200))
    im.save(ruta)

def ticker(ruta):
    fn = f(38); d = ImageDraw.Draw(Image.new("RGB", (1, 1))); u = int(d.textlength(TICKER, font=fn)) + 40
    im = Image.new("RGBA", (u * 4, 64), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k in range(4): d.text((k * u, 8), TICKER, font=fn, fill="white")
    im.save(ruta); return u

def mascara(ruta, w, h, r):
    """Máscara de tarjeta con esquinas redondeadas (dibujada al cuádruple para que el borde quede suave)."""
    k = 4; m = Image.new("L", (w * k, h * k), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=r * k, fill=255)
    m.resize((w, h), Image.LANCZOS).save(ruta)

def whoosh(ruta, sr=44100, d=1.0):
    """Efecto 'whoosh' de transición generado a mano (sin archivos con derechos): ruido filtrado que barre de grave a agudo, paneo de izquierda a derecha y un golpe grave al pico."""
    rnd = random.Random(7); n = int(sr * d); y1 = y2 = 0.0; muestras = []
    for i in range(n):
        t = i / n
        env = (t / 0.42) ** 2 if t < 0.42 else ((1 - t) / 0.58) ** 1.6
        fc = 250 + 6500 * math.sin(math.pi * min(t / 0.8, 1)) ** 1.2
        a = 1 - math.exp(-2 * math.pi * fc / sr)
        y1 += a * (rnd.uniform(-1, 1) - y1); y2 += a * (y1 - y2)
        thump = math.sin(2 * math.pi * (110 - 55 * t) * i / sr) * math.exp(-((t - 0.42) / 0.12) ** 2) * 0.5
        s = (y2 * 3.2 * env + thump)
        p = 0.15 + 0.7 * t
        muestras.append((s * (1 - p), s * p))
    pico = max(max(abs(l), abs(r)) for l, r in muestras) or 1
    with wave.open(ruta, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<hh", int(l / pico * 26000), int(r / pico * 26000)) for l, r in muestras))

async def voz_fluida(txt, ruta):
    """Locución un poco más ágil que la del reel clásico (misma voz y tono que los clips de la presentadora)."""
    await edge_tts.Communicate(txt, reel.VOZ, rate="+10%", pitch="-2Hz").save(ruta)

def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).decode())

def cubica(var, ini, d):
    """Expresión ffmpeg de una transición 0..1 (ease in-out cúbico: arranca con fuerza, acelera en el medio y frena suave) desde 'ini' durante 'd' segundos."""
    u = f"clip(({var}-{ini})/{d},0,1)"
    return f"if(lt({u},0.5),4*{u}*{u}*{u},1-pow(-2*{u}+2,3)/2)"

def main():
    pid = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else f"noticiero-{pid}.mp4"
    for p in (INTRO, OUTRO, IDLE):
        if not os.path.exists(p): raise SystemExit(f"falta el clip de la presentadora: {p}")
    t, ex, img = nota(pid)
    guion = f"{t}. {ex}."
    tmp = tempfile.mkdtemp()
    open(f"{tmp}/foto", "wb").write(get(img)); Image.open(f"{tmp}/foto").convert("RGB").save(f"{tmp}/foto.jpg", quality=95)
    pw, ph = W + 2 * MARCO, A + 2 * MARCO
    comun(t, f"{tmp}/comun.png"); u = ticker(f"{tmp}/ticker.png"); musica(f"{tmp}/musica.wav"); mascara(f"{tmp}/mask.png", pw, ph, RAD); whoosh(f"{tmp}/whoosh.wav")
    asyncio.run(voz_fluida(guion, f"{tmp}/voz.mp3"))
    dI0, dO = dur(INTRO), dur(OUTRO); dI = dI0 + HOLD0           # la presentadora empieza a hablar cuando la foto ya se achicó (HOLD0 s de foto completa al inicio)
    dB = max(min(dur(f"{tmp}/voz.mp3") + 0.6, 60), 3.0); total = dI + dB + dO
    t0 = 0; T1 = max(dI - 0.2, HOLD0 + SHR + 0.4)                  # T1: empieza el zoom hacia pantalla completa (tiempo del video final)
    lp = dI + dB                                                   # duración de la tarjeta (todo el cuerpo)
    f0 = SW / pw; ff = (W + 2 * RAD) / pw                          # escala inicial y final (la final desborda la pantalla para que las esquinas queden fuera)
    pwp, php = pw + 2 * PADS, ph + 2 * PADS                        # lienzo de la tarjeta con margen para la sombra
    x0, y0 = W - SW - 24, 26                                       # tarjeta chica: arriba a la derecha, al lado de la presentadora
    tau1 = T1 + ZOOM                                               # fin del zoom
    E = f"1-({cubica('t', HOLD0, SHR)})+({cubica('t', T1, ZOOM)})"  # 1 = foto a pantalla completa, 0 = tarjeta chica
    F = f"({f0}+({ff}-{f0})*({E}))"
    xc = f"({x0}+(-{RAD}-{x0})*({E}))"
    yc = f"({y0}+(-{RAD}-{y0})*({E})+7*sin(t*2.2)*(1-({E})))"                              # flota suavemente mientras está chica
    w2, h2 = round(W * ff), round(A * ff); x2, y2 = round(-RAD + MARCO * ff), round(-RAD + MARCO * ff)   # foto a pantalla completa tras el zoom
    def kb(ent):   # movimiento de la foto: zoom lento + paneo, calculado al doble de resolución y reducido al final
        return (f"{ent}scale={SS * W}:{SS * A}:force_original_aspect_ratio=increase:flags=lanczos,crop={SS * W}:{SS * A},format=yuv444p,"
                f"scale=w='{SS * W}*(1+0.24*t/{lp})':h=-2:eval=frame:flags=bicubic,"
                f"crop={SS * W}:{SS * A}:x='(iw-{SS * W})*(0.5+0.5*sin(t*0.6))':y='(ih-{SS * A})*(0.5+0.5*sin(t*0.4+1))',scale={W}:{A}:flags=lanczos")
    pres = f"crop=731:720:300:0,scale={W}:{A}:flags=lanczos,fps=30,format=yuv420p,setsar=1"
    tz = max(tau1 - dI, 0) + 0.1                                   # cuánto sigue la presentadora (clip idle) tras terminar su frase, hasta que la foto la tapa
    d1, d2, d3 = (max(int(x * 1000), 0) for x in (HOLD0 - 0.1, T1 - 0.35, dI + dB - 0.55))    # tres whoosh: se achica la foto, zoom a pantalla completa, vuelve la presentadora
    ms = int(HOLD0 * 1000)
    fc = (
        f"[0:v]{pres},tpad=start_duration={HOLD0}:start_mode=clone[p0];[2:v]trim=0:{tz},setpts=PTS-STARTPTS,{pres}[p1];"
        f"color=c=0x081b33:s={W}x{A}:r=30:d={dB - tz},format=yuv420p,setsar=1[p2];[1:v]{pres}[p3];"
        f"[p0][p1][p2][p3]concat=n=4:v=1:a=0[P];"
        # foto: movimiento (zoom + paneo) calculado al doble de resolución y reducido al final, para que sea fluido y nítido
        f"{kb('[3:v]')}[k1];{kb('[10:v]')}[k2];"
        f"[k1]pad={pw}:{ph}:{MARCO}:{MARCO}:color=white,format=rgba[c0];"
        f"[c0][4:v]alphamerge,split=2[c][s];"
        f"[s]pad={pwp}:{php}:{PADS}:{PADS + 18}:color=black@0,colorchannelmixer=rr=0:gg=0:bb=0:aa=0.6,boxblur=24:2[sh];"
        f"[c]pad={pwp}:{php}:{PADS}:{PADS}:color=black@0[cd];[sh][cd]overlay=0:0:format=auto[cc];"
        # fase 1 (tarjeta chica + zoom): se anima a 120 cuadros y se mezclan de a 3 para que el movimiento tenga desenfoque y se vea fluido
        f"[cc]trim=0:{tau1},setpts=PTS-STARTPTS,fps={HI},scale=w='{pwp}*{F}':h='{php}*{F}':eval=frame:flags=bicubic[cz];"
        f"color=c=black@0:s={W}x{A}:r={HI}:d={tau1},format=rgba[cv];"
        f"[cv][cz]overlay=x='{xc}-{PADS}*{F}':y='{yc}-{PADS}*{F}':eval=frame:eof_action=pass:format=auto,tmix=frames=3,fps=30,setpts=PTS+{t0}/TB[l1];"
        # fase 2 (foto a pantalla completa, con su movimiento): mismo encuadre donde terminó el zoom
        f"[k2]scale={w2}:{h2}:flags=bicubic,setpts=PTS+{t0}/TB[l2];"
        f"[P][l1]overlay=0:0:eof_action=pass:format=auto[Pa];[Pa][l2]overlay=x={x2}:y={y2}:eof_action=pass:format=auto:enable='gte(t,{t0 + tau1 - 0.1})',"
        f"pad={W}:{H}:0:{VT}:color=0x081b33[base];"
        f"[base][5:v]overlay=0:0[b2];[b2][6:v]overlay=x='-mod(t*170,{u})':y={TICK_Y + 3}:eval=frame,format=yuv420p[o];"
        f"[0:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},apad=whole_dur={dI},atrim=0:{dI}[a0];[7:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={dB},atrim=0:{dB}[a1];[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={dO},atrim=0:{dO}[a2];"
        f"[a0][a1][a2]concat=n=3:v=0:a=1,asplit=2[vz][vs];[8:a]volume={MUS}[m0];[m0][vs]sidechaincompress=threshold=0.02:ratio=14:attack=15:release=450[mduck];"
        f"[vz][mduck]amix=inputs=2:duration=first:normalize=0[vm];"
        f"[9:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.55,asplit=3[x1][x2][x3];"
        f"[x1]adelay={d1}|{d1}[y1];[x2]adelay={d2}|{d2}[y2];[x3]adelay={d3}|{d3}[y3];"
        f"[vm][y1][y2][y3]amix=inputs=4:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9,afade=t=out:st={total - 1.2}:d=1.2[a]")
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", INTRO, "-i", OUTRO, "-i", IDLE,
        "-loop", "1", "-framerate", "30", "-t", str(lp), "-i", f"{tmp}/foto.jpg", "-loop", "1", "-framerate", "30", "-t", str(lp), "-i", f"{tmp}/mask.png",
        "-loop", "1", "-framerate", "30", "-t", str(total), "-i", f"{tmp}/comun.png", "-loop", "1", "-framerate", "30", "-t", str(total), "-i", f"{tmp}/ticker.png",
        "-i", f"{tmp}/voz.mp3", "-stream_loop", "-1", "-i", f"{tmp}/musica.wav", "-i", f"{tmp}/whoosh.wav", "-loop", "1", "-framerate", "30", "-t", str(lp), "-i", f"{tmp}/foto.jpg",
        "-filter_complex", fc, "-map", "[o]", "-map", "[a]", "-t", str(total), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", out])
    print(out, round(total, 1), "s")
if __name__ == "__main__": main()
