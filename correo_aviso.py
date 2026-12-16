# Avisa a Telegram de CADA correo nuevo en prensa@lacar24.com.ar. No marca como leído: usa la etiqueta IMAP "TgAvisado".
import os, imaplib, email, re, html, requests, datetime
from email.header import decode_header, make_header
TOK, CHATS = os.environ["TELEGRAM_BOT_TOKEN"], [c.strip() for c in os.environ["TELEGRAM_OWNER_CHAT_ID"].split(",") if c.strip()]
MAXIMO = 30
def tg(txt):
    for c in CHATS:
        r = requests.post(f"https://api.telegram.org/bot{TOK}/sendMessage", json={"chat_id": c, "text": txt, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=30)
        if not r.ok: raise RuntimeError(r.text[:120])
esc = lambda s: html.escape(str(s or ""))
def dec(v):
    try: return str(make_header(decode_header(v or "")))
    except Exception: return v or ""
def cuerpo(msg):
    plano = html_ = ""
    for p in msg.walk():
        if p.get_filename() or p.get_content_maintype() != "text": continue
        try: t = p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8", "replace")
        except Exception: continue
        if p.get_content_type() == "text/plain": plano += t
        else: html_ += t
    t = plano or re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script).*?</\1>", "", html_).replace("<br>", "\n"))
    return re.sub(r"\n{3,}", "\n\n", html.unescape(t)).strip()[:700]
m = imaplib.IMAP4_SSL(os.environ.get("MAIL_IMAP_HOST", "imap.hostinger.com"), 993)
m.login(os.environ["MAIL_USER"], os.environ["MAIL_PASS"])
m.select("INBOX")
desde = (datetime.date.today() - datetime.timedelta(days=int(os.environ.get("DIAS", "5")))).strftime("%d-%b-%Y")
ids = m.search(None, "SINCE", desde, "UNKEYWORD", "TgAvisado")[1][0].split()
print("sin avisar:", len(ids))
ok = 0
for i in ids[:MAXIMO]:
    msg = email.message_from_bytes(m.fetch(i, "(BODY.PEEK[])")[1][0][1])
    de, asunto, fecha = dec(msg.get("From")), dec(msg.get("Subject")) or "(sin asunto)", msg.get("Date", "")
    auto = bool(re.search(r"mailer-daemon|postmaster|no-?reply|noreply|do-not-reply|notification|bounce", de, re.I))
    adj = [p.get_filename() for p in msg.walk() if p.get_filename()]
    txt = (f"📧 <b>Correo nuevo en prensa@lacar24.com.ar</b>{' (automático)' if auto else ''}\n<b>De:</b> {esc(de[:120])}\n<b>Asunto:</b> {esc(asunto[:160])}\n<b>Fecha:</b> {esc(fecha[:40])}"
           + (f"\n<b>Adjuntos:</b> {esc(', '.join(dec(a) for a in adj[:5]))}" if adj else "")
           + (f"\n\n{esc(cuerpo(msg))}" if cuerpo(msg) else "") + "\n\n🔎 Revisalo en el webmail de Hostinger.")
    try:
        tg(txt[:4000]); m.store(i, "+FLAGS", "(TgAvisado)"); ok += 1
    except Exception as e:
        print("no se pudo avisar:", str(e)[:100])
print("avisados:", ok)
m.logout()
