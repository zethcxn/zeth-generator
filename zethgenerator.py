import os, sys, json, time, re, random, string
import urllib.request, urllib.error

BASE  = "https://api.mail.tm"
STATE = os.path.join(os.path.expanduser("~"), ".zeth_temp_mail.json")
TTL   = 30 * 60

class C:
    RESET="\033[0m"; BOLD="\033[1m"; DIM="\033[2m"
    RED="\033[91m"; GREEN="\033[92m"; YELLOW="\033[93m"
    BLUE="\033[94m"; MAGENTA="\033[95m"; CYAN="\033[96m"; WHITE="\033[97m"

BANNER = r"""
{BL}{B} ███████╗███████╗████████╗██╗  ██╗{RS}
{BL}{B} ╚══███╔╝██╔════╝╚══██╔══╝██║  ██║{RS}
{BL}{B}   ███╔╝ █████╗     ██║   ███████║{RS}
{BL}{B}  ███╔╝  ██╔══╝     ██║   ██╔══██║{RS}
{BL}{B} ███████╗███████╗   ██║   ██║  ██║{RS}
{BL}{B} ╚══════╝╚══════╝   ╚═╝   ╚═╝  ╚═╝{RS}
{MA}{B}      T E M P   M A I L   G E N E R A T O R{RS}
{DM}      ─────────────────────────────────────{RS}
{DM}               Zeth'den Aşklarıma · v2.2{RS}
"""

def banner():
    print(BANNER.format(BL=C.BLUE, B=C.BOLD, RS=C.RESET,
                        MA=C.MAGENTA, DM=C.DIM))

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def pause():
    input(f"\n{C.DIM}  Devam için Enter...{C.RESET}")

# ---------- API ----------
def _req(method, path, token=None, data=None):
    url = BASE + path
    headers = {"Content-Type":"application/json","Accept":"application/json"}
    if token: headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8", errors="replace")
            if not raw.strip(): return {}
            try: return json.loads(raw)
            except json.JSONDecodeError: return {"__raw__": raw}
    except urllib.error.HTTPError as e:
        try: err_body = json.loads(e.read().decode("utf-8", errors="replace"))
        except Exception: err_body = "non-json"
        return {"__error__": e.code, "detail": err_body}
    except Exception as e:
        return {"__error__": "net", "detail": str(e)}

def _as_list(obj, keys=("hydra:member","member","items","data")):
    if obj is None: return []
    if isinstance(obj, list): return obj
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, list): return v
        return []
    return []

def _is_error(obj):
    return isinstance(obj, dict) and "__error__" in obj

def err_text(obj):
    if not isinstance(obj, dict): return str(obj)
    code = obj.get("__error__"); det = obj.get("detail")
    if isinstance(det, dict):
        det = det.get("message") or det.get("detail") or det.get("title") or det
    return f"[{code}] {det}"

# ---------- state ----------
def _save(s):
    with open(STATE, "w") as f: json.dump(s, f)

def _load():
    if not os.path.exists(STATE): return None
    try:
        with open(STATE) as f: return json.load(f)
    except Exception: return None

def _clear_state():
    if os.path.exists(STATE):
        try: os.remove(STATE)
        except OSError: pass

def remaining_seconds(s):
    if not s or "created_at" not in s: return 0
    return max(0, int(TTL - (time.time() - s["created_at"])))

def fmt_remaining(sec):
    m, s = divmod(sec, 60); return f"{m:02d}:{s:02d}"

# ---------- helpers ----------
def _rand(n=10):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))

LINK_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
HREF_RE = re.compile(r'href\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)

def extract_links(*texts):
    """Hem düz metin linklerini hem <a href> değerlerini toplar."""
    seen = []
    def add(u):
        if not u: return
        u = u.strip()
        if not u.lower().startswith(("http://","https://")): return
        u = u.rstrip(".,);\"'")
        if u and u not in seen: seen.append(u)
    for t in texts:
        if not t: continue
        for m in LINK_RE.findall(t): add(m)
        for m in HREF_RE.findall(t): add(m)
    return seen

def html_to_text(html):
    if not html: return ""
    html = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</p>", "\n", html)
    html = re.sub(r"(?s)<[^>]+>", "", html)
    return html.strip()

def join_html(html_raw):
    if isinstance(html_raw, list):
        return "\n".join(str(x) for x in html_raw)
    if isinstance(html_raw, str):
        return html_raw
    return ""

def message_links(msg_obj):
    """Hem listeden gelen kısa objeden hem tam objeden link çıkarır."""
    if not isinstance(msg_obj, dict): return []
    text = msg_obj.get("text") or ""
    html = join_html(msg_obj.get("html"))
    # bazı yanıtlarda intro alanı var
    intro = msg_obj.get("intro") or ""
    return extract_links(text, html, intro)

# ---------- account ----------
def create_account(custom_local=None):
    clear(); banner()
    print(f"{C.CYAN}[*] Domain listesi alınıyor...{C.RESET}")
    dom = _req("GET", "/domains?page=1")
    if _is_error(dom):
        print(f"{C.RED}[!] Domain alınamadı: {err_text(dom)}{C.RESET}"); return None
    domains = []
    for d in _as_list(dom):
        if isinstance(d, dict) and "domain" in d: domains.append(d["domain"])
        elif isinstance(d, str): domains.append(d)
    if not domains:
        print(f"{C.RED}[!] Domain listesi boş. Cevap: {str(dom)[:200]}{C.RESET}"); return None
    domain = domains[0]

    if custom_local:
        local = re.sub(r"[^a-z0-9._-]", "", custom_local.lower().strip())
        if not local:
            print(f"{C.RED}[!] Geçersiz ad.{C.RESET}"); return None
    else:
        local = _rand(10)

    address  = f"{local}@{domain}"
    password = _rand(20)

    print(f"{C.CYAN}[*] Hesap açılıyor: {address}{C.RESET}")
    acc = _req("POST", "/accounts", data={"address": address, "password": password})
    if _is_error(acc):
        print(f"{C.RED}[!] Hesap hatası: {err_text(acc)}{C.RESET}"); return None

    print(f"{C.CYAN}[*] Token isteniyor...{C.RESET}")
    tok = _req("POST", "/token", data={"address": address, "password": password})
    if _is_error(tok) or not isinstance(tok, dict) or "token" not in tok:
        print(f"{C.RED}[!] Token alınamadı: {err_text(tok) if _is_error(tok) else str(tok)[:200]}{C.RESET}")
        return None

    state = {"address": address, "password": password,
             "token": tok["token"], "created_at": time.time()}
    _save(state); return state

def show_account_block(s):
    rem = fmt_remaining(remaining_seconds(s))
    print()
    print(f"{C.GREEN}{C.BOLD}  ✓ ADRES HAZIR{C.RESET}")
    print(f"  {C.WHITE}Adres{C.RESET}   : {C.CYAN}{C.BOLD}{s['address']}{C.RESET}")
    print(f"  {C.WHITE}Şifre{C.RESET}   : {C.DIM}{s['password']}{C.RESET}")
    print(f"  {C.WHITE}Kalan{C.RESET}   : {C.YELLOW}{rem}{C.RESET} {C.DIM}(30 dk){C.RESET}")
    print()

def do_random():
    s = create_account(None)
    if s: show_account_block(s)
    pause()

def do_custom():
    clear(); banner()
    print(f"{C.WHITE}  Özel ad seç (sadece @ öncesi kısım):{C.RESET}")
    local = input(f"  {C.CYAN}>{C.RESET} ").strip()
    if not local: return
    s = create_account(local)
    if s: show_account_block(s)
    pause()

def ensure_active():
    s = _load()
    if not s:
        print(f"\n{C.YELLOW}[!] Kayıtlı adres yok. Önce üret.{C.RESET}"); pause(); return None
    if remaining_seconds(s) <= 0:
        print(f"\n{C.RED}[!] Adresin süresi doldu (30 dk).{C.RESET}")
        ans = input(f"  Yeni adres üretilsin mi? {C.DIM}(e/h){C.RESET} ").strip().lower()
        if ans.startswith("e"):
            s = create_account(None)
            if s: show_account_block(s); pause()
            return s
        return None
    return s

# ---------- messages ----------
def fetch_messages(token):
    r = _req("GET", "/messages?page=1", token=token)
    if _is_error(r): return None, err_text(r)
    return _as_list(r), None

def fetch_full(token, msg_id):
    r = _req("GET", f"/messages/{msg_id}", token=token)
    if _is_error(r): return None, err_text(r)
    return r, None

def do_inbox():
    s = ensure_active()
    if not s: return
    clear(); banner()
    rem = fmt_remaining(remaining_seconds(s))
    print(f"  {C.WHITE}Adres:{C.RESET} {C.CYAN}{C.BOLD}{s['address']}{C.RESET}  "
          f"{C.DIM}(kalan: {rem}){C.RESET}\n")
    msgs, err = fetch_messages(s["token"])
    if err:
        print(f"{C.RED}[!] {err}{C.RESET}"); pause(); return
    if not msgs:
        print(f"  {C.DIM}(gelen kutusu boş){C.RESET}"); pause(); return
    print(f"  {'#':<4} {'DURUM':<8} {'GÖNDEREN':<30} {'KONU'}")
    print(f"  {C.DIM}{'─'*74}{C.RESET}")
    for i, m in enumerate(msgs, 1):
        if not isinstance(m, dict): continue
        frm = (m.get("from") or {}).get("address", "?")[:28]
        sub = (m.get("subject") or "(konu yok)")[:40]
        mark = f"{C.DIM}okundu{C.RESET}" if m.get("seen") else f"{C.GREEN}YENİ{C.RESET}"
        print(f"  {i:<4} {mark:<17} {C.CYAN}{frm:<30}{C.RESET} {sub}")
    print(f"\n  {C.DIM}Okumak için menüden 4.{C.RESET}"); pause()

def do_read_menu():
    s = ensure_active()
    if not s: return
    clear(); banner()
    msgs, err = fetch_messages(s["token"])
    if err:
        print(f"{C.RED}[!] {err}{C.RESET}"); pause(); return
    if not msgs:
        print(f"  {C.DIM}(gelen kutusu boş){C.RESET}"); pause(); return
    for i, m in enumerate(msgs, 1):
        if not isinstance(m, dict): continue
        frm = (m.get("from") or {}).get("address", "?")[:28]
        sub = (m.get("subject") or "(konu yok)")[:40]
        print(f"  {i:<3} {C.CYAN}{frm:<30}{C.RESET} {sub}")
    print()
    sel = input(f"  {C.CYAN}Hangi mesaj (boş=iptal):{C.RESET} ").strip()
    if not sel.isdigit(): return
    idx = int(sel) - 1
    if not (0 <= idx < len(msgs)):
        print(f"{C.RED}[!] Geçersiz numara.{C.RESET}"); pause(); return
    mid = msgs[idx].get("id") if isinstance(msgs[idx], dict) else None
    if not mid:
        print(f"{C.RED}[!] Mesaj id yok.{C.RESET}"); pause(); return
    show_message(s, mid)

def show_message(s, msg_id):
    r, err = fetch_full(s["token"], msg_id)
    if err:
        print(f"{C.RED}[!] {err}{C.RESET}"); pause(); return
    if not isinstance(r, dict):
        print(f"{C.RED}[!] Beklenmeyen cevap.{C.RESET}"); pause(); return

    clear(); banner()
    print(f"  {C.MAGENTA}{C.BOLD}KONU{C.RESET}    : {r.get('subject')}")
    print(f"  {C.MAGENTA}{C.BOLD}GÖNDEREN{C.RESET}: {(r.get('from') or {}).get('address')}")
    print(f"  {C.MAGENTA}{C.BOLD}TARİH{C.RESET}   : {str(r.get('createdAt',''))[:19].replace('T',' ')}")
    print(f"  {C.DIM}{'─'*60}{C.RESET}")

    text_body = r.get("text") or ""
    html_body = join_html(r.get("html"))

    body = text_body.strip()
    if not body:
        body = html_to_text(html_body) or "(içerik yok)"
    for line in body.splitlines():
        print(f"  {line}")

    links = extract_links(text_body, html_body, body)
    if links:
        print(f"\n  {C.YELLOW}{C.BOLD}LINKLER ({len(links)}):{C.RESET}")
        for L in links:
            print(f"  {C.CYAN}→{C.RESET} {L}")
    else:
        print(f"\n  {C.DIM}(link yok){C.RESET}")
    pause()

# ---------- watch ----------
def _clear_line():
    sys.stdout.write("\r\033[K")
    sys.stdout.flush()

def _draw_status(text):
    sys.stdout.write(f"\r{C.DIM}{text}{C.RESET}\033[K")
    sys.stdout.flush()

def do_watch():
    s = ensure_active()
    if not s: return
    clear(); banner()
    print(f"  {C.WHITE}Adres:{C.RESET} {C.CYAN}{C.BOLD}{s['address']}{C.RESET}")
    print(f"  {C.DIM}Canlı izleme — Ctrl+C ile çık. Yeni mail anında burada.{C.RESET}\n")

    # ilk anlık görüntü
    msgs, err = fetch_messages(s["token"])
    if err:
        print(f"{C.RED}[!] İlk liste alınamadı: {err}{C.RESET}"); pause(); return
    seen = set()
    for m in msgs:
        if isinstance(m, dict) and "id" in m: seen.add(m["id"])
    total = len(msgs)
    print(f"  {C.DIM}Mevcut {total} mesaj izlemeye alındı.{C.RESET}\n")

    poll_interval = 1.5  # saniye — anlık bildirim için
    last_poll = time.time()
    poll_err = None

    try:
        while True:
            rem = remaining_seconds(s)
            if rem <= 0:
                _clear_line()
                print(f"{C.RED}[!] Adres süresi doldu. İzleme kapandı.{C.RESET}\n")
                return

            now = time.time()
            if now - last_poll >= poll_interval:
                last_poll = now
                msgs, err = fetch_messages(s["token"])
                if err:
                    poll_err = err
                else:
                    poll_err = None
                    for m in msgs:
                        if not isinstance(m, dict): continue
                        mid = m.get("id")
                        if not mid or mid in seen: continue
                        seen.add(mid)
                        total += 1
                        # tam mesajı çek — linkler için
                        full, ferr = fetch_full(s["token"], mid)
                        text_body = ""; html_body = ""; body_preview = ""
                        links = []
                        if full and isinstance(full, dict):
                            text_body = full.get("text") or ""
                            html_body = join_html(full.get("html"))
                            body_preview = text_body.strip() or html_to_text(html_body)
                            links = extract_links(text_body, html_body, body_preview)
                        elif ferr:
                            poll_err = ferr

                        frm = (m.get("from") or {}).get("address", "?")
                        sub = m.get("subject") or "(konu yok)"

                        # bildirimi yaz — mevcut status satırını temizle
                        _clear_line()
                        print(f"\a{C.GREEN}{C.BOLD}  ╔══ YENİ MAİL ══════════════════════════════════════╗{C.RESET}")
                        print(f"{C.GREEN}{C.BOLD}  ║{C.RESET} {C.DIM}{time.strftime('%H:%M:%S')}{C.RESET}  {C.CYAN}{frm}{C.RESET}")
                        print(f"{C.GREEN}{C.BOLD}  ║{C.RESET} {C.WHITE}{C.BOLD}{sub}{C.RESET}")
                        if links:
                            print(f"{C.GREEN}{C.BOLD}  ║{C.RESET} {C.YELLOW}LINKLER ({len(links)}):{C.RESET}")
                            for L in links[:8]:
                                print(f"{C.GREEN}{C.BOLD}  ║{C.RESET}   {C.CYAN}→{C.RESET} {L}")
                            if len(links) > 8:
                                print(f"{C.GREEN}{C.BOLD}  ║{C.RESET}   {C.DIM}... +{len(links)-8} link daha{C.RESET}")
                        else:
                            print(f"{C.GREEN}{C.BOLD}  ║{C.RESET} {C.DIM}(link yok){C.RESET}")
                        if body_preview:
                            snippet = " ".join(body_preview.split())[:120]
                            print(f"{C.GREEN}{C.BOLD}  ║{C.RESET} {C.DIM}{snippet}{C.RESET}")
                        print(f"{C.GREEN}{C.BOLD}  ╚════════════════════════════════════════════════════╝{C.RESET}\n")

            # saniyelik canlı status
            status = f"[{fmt_remaining(rem)}] izleniyor · {total} mail"
            if poll_err:
                status += f" · HATA: {poll_err[:60]}"
            _draw_status(status)
            time.sleep(0.2)
    except KeyboardInterrupt:
        _clear_line()
        print(f"{C.YELLOW}  İzleme durduruldu.{C.RESET}\n")

def do_status():
    s = _load(); clear(); banner()
    if not s:
        print(f"  {C.DIM}Kayıtlı adres yok.{C.RESET}\n"); pause(); return
    rem = remaining_seconds(s)
    print(f"  {C.WHITE}Adres{C.RESET} : {C.CYAN}{C.BOLD}{s.get('address')}{C.RESET}")
    print(f"  {C.WHITE}Şifre{C.RESET} : {C.DIM}{s.get('password')}{C.RESET}")
    if rem > 0:
        print(f"  {C.WHITE}Kalan{C.RESET} : {C.GREEN}{fmt_remaining(rem)}{C.RESET}")
    else:
        print(f"  {C.WHITE}Durum{C.RESET} : {C.RED}SÜRESİ DOLDU{C.RESET}")
    pause()

def do_logout():
    _clear_state()
    print(f"\n  {C.YELLOW}Adres silindi.{C.RESET}")
    time.sleep(0.8)

# ---------- menu ----------
def menu():
    while True:
        clear(); banner()
        s = _load()
        if s:
            rem = remaining_seconds(s)
            if rem > 0:
                print(f"  {C.DIM}Aktif:{C.RESET} {C.CYAN}{s.get('address','?')}{C.RESET}  "
                      f"{C.YELLOW}{fmt_remaining(rem)}{C.RESET}\n")
            else:
                print(f"  {C.RED}SÜRESİ DOLDU — yeni adres üret.{C.RESET}\n")
        else:
            print(f"  {C.DIM}Kayıtlı adres yok.{C.RESET}\n")

        print(f"  {C.WHITE}{C.BOLD}[1]{C.RESET} Özel ad seç")
        print(f"  {C.WHITE}{C.BOLD}[2]{C.RESET} Rastgele mail üret")
        print(f"  {C.WHITE}{C.BOLD}[3]{C.RESET} Gelen kutusunu göster")
        print(f"  {C.WHITE}{C.BOLD}[4]{C.RESET} Mesaj oku (linklerle)")
        print(f"  {C.WHITE}{C.BOLD}[5]{C.RESET} Canlı izle (anlık bildirim + linkler)")
        print(f"  {C.WHITE}{C.BOLD}[6]{C.RESET} Adres durumu")
        print(f"  {C.WHITE}{C.BOLD}[7]{C.RESET} Çıkış")
        print()

        sel = input(f"  {C.CYAN}Seçim >{C.RESET} ").strip()
        if   sel == "1": do_custom()
        elif sel == "2": do_random()
        elif sel == "3": do_inbox()
        elif sel == "4": do_read_menu()
        elif sel == "5": do_watch()
        elif sel == "6": do_status()
        elif sel == "7":
            print(f"\n{C.YELLOW}  Görüşürüz Zeth.{C.RESET}\n"); sys.exit(0)
        else:
            print(f"\n{C.RED}  Geçersiz seçim.{C.RESET}")
            time.sleep(0.7)

if __name__ == "__main__":
    try:
        menu()
    except KeyboardInterrupt:
        print(f"\n{C.YELLOW}  Çıkılıyor.{C.RESET}\n")
        sys.exit(0)
