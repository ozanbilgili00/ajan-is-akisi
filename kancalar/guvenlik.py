#!/usr/bin/env python3
"""Güvenlik kancası v3 (PreToolUse). Kural kaynağı: vault Kurallar/İş Akışı/Güvenlik Hattı.md, Bölüm 6.

Karar: deny (her zaman yasak) · ask (Ozan onaylar; alt ajanda deny) · sessiz (karışmaz).
Komut ayrıştırılır (tırnak, boru, $(…), <(…), bash -c, eval, heredoc, package.json betiği) ve
bütün bulgular toplanıp EN SIKI karar verilir. Amaç kazayı önlemek; kasıtlı atlatmaya karşı kale değildir.
Kanca hatasında karar düşmez: komut Ozan'a sorulur (alt ajanda engel) ve hata günlüğe yazılır. Günlük: ~/.claude/state/guvenlik.log
Deneme: python3 ~/.claude/hooks/test_guvenlik.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

EV = os.path.expanduser("~")
LOG = os.environ.get("GUVENLIK_LOG") or EV + "/.claude/state/guvenlik.log"

ORNEK = re.compile(r"\.(example|sample|template|dist|ornek|örnek)$", re.I)
SIR_DOSYA = re.compile(
    r"(^|/)(\.env(\.[\w.-]+)?|\.envrc|\.dev\.vars(\.[\w-]+)?|id_(rsa|ed25519|ecdsa)|[\w.-]+\.(pem|p8|p12|pfx|keystore|jks)"
    r"|service[-_]?account[\w.-]*\.json|credentials\.json|\.netrc|\.pypirc|\.git-credentials)$", re.I)
SIR_KLASOR = re.compile(r"/\.(ssh|aws|gnupg)/(?!config$|known_hosts|[\w.-]+\.pub$)|/\.config/(gh/hosts\.yml|gcloud/)|/\.kube/config$|/\.docker/config\.json$"
                        r"|/\.supabase/access-token$|/\.wrangler/config/|/\.cloudflared/|^" + re.escape(EV) + r"/\.npmrc$", re.I)
# Betik gövdesinde yalnız sır dosyasını AÇAN çağrı aranır; metinde adının geçmesi (belge, yama betiği) sorun değildir.
SIR_ACAN = re.compile(r"(open|readFile(Sync)?|Path|file_get_contents|File\.read|Bun\.file)\s*\(\s*(os\.path\.expanduser\()?[rbfu]{0,2}['\"][^'\"\n]*"
                      r"((?<![\w.-])\.env(?!\.(example|sample|template|dist))(\.[\w-]+)?|\.dev\.vars|/\.ssh/id_\w+|\.git-credentials)['\"]"
                      r"|\b(cat|head|tail|less)\s+[^'\"\n;|]*(?<![\w.-])\.env(?!\.(example|sample|template|dist))\b[^'\"\n]*['\"]\s*[,)]")
AYAR = re.compile(re.escape(EV) + r"/(\.claude/(hooks|agents|skills|commands|plugins)(/|$)|\.claude/(settings[\w.-]*\.json|CLAUDE\.md)$"
                  r"|\.gemini/|\.zshrc$|\.zprofile$|\.gitconfig$|Library/LaunchAgents/)|/\.git/hooks/|^" + re.escape(EV) + r"/\.(claude|gemini)$", re.I)
ACIK_PEM = re.compile(r"(^|/)(?![^/]*priv)(?![^/]*(?<!public)(?<!public[-_.])key)[^/]*(cert|chain|bundle|ca|public)[^/]*\.pem$", re.I)  # herkese açık sertifika
SIR_DIZIN = re.compile("^" + re.escape(EV) + r"/\.(ssh|aws|gnupg|config/gh|config/gcloud)$", re.I)
TARAMA_AYARI = re.compile(r"(^|/)(\.gitleaksignore|\.?gitleaks\.toml)$")
KORUNAN = {"/", "/Users", "/System", "/Library", "/Applications", EV} | {EV + "/" + d for d in (
    "Desktop", "Documents", "Downloads", "Library", "Pictures", ".claude", ".ssh", "Desktop/app", "Desktop/hafıza",
    "Desktop/hafıza/hafıza", "Desktop/Ada", "Desktop/xcode", "Desktop/APP EKRANLARI")}
KORUNAN = {x.lower() for x in KORUNAN}  # macOS dosya sistemi harf duyarsız

OKUYAN = set("cat less more head tail bat nl strings xxd od hexdump base64 pbcopy sed awk gawk grep egrep fgrep rg ag sort uniq tac rev cut "
             "paste column open code vim vi nano diff comm tar zip gzip curl wget jq yq tee fold tr dd ditto textutil gpg openssl pr iconv view nvim emacs ex ed expand fmt split csplit json.tool base64".split())
# Ayar klasöründe alt ajana serbest olan, dosya değiştirmeyen komutlar
ZARARSIZ = (OKUYAN - set("curl wget dd tar zip gzip open code vim vi nano view nvim emacs ex ed split csplit tee ditto openssl gpg textutil".split())) | set(
    "ls stat file wc test [ [[ cd pushd echo printf du md5 shasum cmp which type basename dirname realpath readlink git for case export plutil ruff mypy".split())
GECIREN = set("cat head tail tee less more nl tr cut sed awk grep rev fold xxd base64 od hexdump sort uniq".split())
DESENLI = {"grep", "egrep", "fgrep", "rg", "ag", "sed", "awk", "gawk", "jq", "yq"}
KABUK = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
YORUM = {"python", "python3", "node", "ruby", "perl", "php", "osascript", "bun", "deno", "tsx"}
SARAN = {"sudo", "env", "command", "exec", "time", "nohup", "nice", "caffeinate", "timeout", "gtimeout", "stdbuf", "builtin", "noglob",
         "then", "do", "else", "elif", "if", "while", "until", "!", "{", "(", "doas", "setsid", "watch", "arch", "ionice", "unbuffer"}
DEGERLI = {"sudo": "-u -g -h -p -C -T -r -t -U -D -R", "doas": "-u -C", "env": "-u -C -P --unset --chdir", "timeout": "-s -k --signal --kill-after", "gtimeout": "-s -k --signal --kill-after",
           "nice": "-n", "ionice": "-c -n", "stdbuf": "-i -o -e", "time": "-o -f", "caffeinate": "-t -w", "exec": "-a", "watch": "-n"}
MODUL = {"twine": "twine", "json.tool": "json.tool", "base64": "base64", "awscli": "aws"}
BULUT = {"fly", "netlify", "railway", "heroku", "gcloud", "aws", "az", "render", "doctl", "hcloud"}
BULUT_YAZAN = re.compile(r"^(deploy|delete|create|update|set|put|rm|remove|destroy|up|scale|import|terminate|add|cp|sync|mv|stop|start|restart|launch|run|apply|attach|detach|enable|disable|grant|revoke)\b")
BULUT_OKUYAN = re.compile(r"^(list|ls|describe|show|get|head|logs?|tail|status|info|read|view|search|releases|ps|wait|scan|query|lookup|filter|batch-get|validate|help|version)([-:].*)?$|:(list|info)$")
BULUT_YEREL = {"config", "configure", "login", "logout", "auth", "whoami", "completion", "components", "plugins", "docs", "dev", "build", "link", "init", "interactive", "topic"}
BULUT_SIR = re.compile(r"^(print-(access|identity)-token|get-secret-value|access|get-login-password|export-credentials|get-session-token|env:(get|list)|config:get|variables|aws_secret_access_key|get-access-token)$")
PAKET = {"npm", "pnpm", "yarn", "bun"}
YEREL = r"(localhost|127\.0\.0\.1|0\.0\.0\.0|\[?::1\]?|host\.docker\.internal)"
YAZAN_FIIL = {"create", "delete", "put", "update", "insert", "upsert", "purge", "bulk", "deploy", "remove", "set", "restore", "import", "trigger", "send", "pause", "terminate", "add", "enable", "disable", "rename"}
OKU_FIIL = {"get", "list", "search", "count", "aggregate", "filter", "read", "query", "find", "validate", "web", "wait", "answer"}
SQL_YAZAN = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call|do|vacuum|reindex|refresh|merge|lock|cluster"
                       r"|set|comment\s+on|security\s+label)\b|\bselect\b[^;]*\binto\b"
                       r"|\b(pg_(terminate|cancel)_backend|setval|nextval|lo_\w+|dblink\w*|pg_read_file|http_\w+|cron\.\w+|net\.http\w*|vault\.\w+)\s*\(", re.I)


def log(s):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {s}\n")
    except OSError:
        pass


# ---------------------------------------------------------------- yol yardımcıları
def ac(w):
    return re.sub(r"^\$\{?HOME\}?(?=/|$)", EV, re.sub(r"^~(?=/|$)", EV, w))


def kume(w, sinir=32):
    """Süslü parantez açılımı: `.env{,.local}` → `.env`, `.env.local`."""
    acik, son = [w], []
    while acik and len(acik) + len(son) < sinir:
        x = acik.pop()
        m = re.search(r"\{([^{}]*,[^{}]*)\}", x)
        if m:
            acik += [x[:m.start()] + y + x[m.end():] for y in m.group(1).split(",")]
        else:
            son.append(x)
    return son + acik


def sir_mi(w, yol=False):
    """Sözcük (ya da `a=@.env`, `HEAD:.env` gibi parçası) bir sır dosyasını gösteriyor mu?
    `yol`: değer kesin dosya yolu (araç alanı). Kabuk sözcüğünde dosya adında boşluk varsa düz metin sayılır; klasör adındaki boşluk önemsizdir."""
    adaylar = {y for x in kume(w) for y in ((x,) if yol else (x, *re.split(r"[=@:,]", x)))}
    for p in [x for x in adaylar if re.search(r"[*?\[]", x)]:  # joker: `.env*`, `*.pem`, `*.env`
        adaylar |= {re.sub(r"[.*?]+$", "", p), re.sub(r"^\*+(?=\.env)", "", p), re.sub(r"[*?]", "x", p)}
    for p in adaylar:
        p = ac(p.strip())
        if not p or ORNEK.search(p) or ACIK_PEM.search(p) or (not yol and ("\n" in p or re.search(r"\s", os.path.basename(p)))):
            continue
        if SIR_DOSYA.search(p) or SIR_KLASOR.search(p):
            return True
    return False


# ---------------------------------------------------------------- kabuk ayrıştırıcı
class Komut:
    __slots__ = ("soz", "atama", "yon", "alt", "onceki", "govde", "tuketilen", "cikti")

    def __init__(self):
        self.soz, self.atama, self.yon, self.alt, self.onceki, self.govde, self.tuketilen, self.cikti = [], [], [], [], None, "", False, False


def parantez_sonu(s, i):
    """s[i] == '(' iken eşleşen ')' konumu; tırnak içini atlar."""
    d, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 1
        elif c in "'\"":
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if (s[j] == "\\" and c == '"') else 1
            i = j
        elif c == "(":
            d += 1
        elif c == ")":
            d -= 1
            if d == 0:
                return i
        i += 1
    return n


def ayristir(s, derin=0):
    """Kabuk metnini basit komut listesine çevirir. Hoşgörülüdür: kapanmayan tırnak satır sonuna kadar sayılır."""
    sonuc = []
    if derin > 6:
        return sonuc
    govdeler, canli = [], []

    def heredoc(m):
        govdeler.append(m.group("g"))
        if not m.group("t"):
            canli.append(m.group("g"))  # tırnaksız sınır: gövdedeki $(…) çalışır
        return m.group("bas") + " " + m.group("kalan") + "\n"

    s = re.sub(r"(?P<bas>)<<-?\s*(?P<t>['\"]?)(?P<ad>\w+)(?P=t)(?P<kalan>[^\n]*)\n(?P<g>.*?)^\s*(?P=ad)\s*$", heredoc, s, flags=re.S | re.M)
    k, w, var, yon, fd = Komut(), "", False, None, ("", "")
    i, n = 0, len(s)

    def soz_bitir():
        nonlocal w, var, yon
        if var:
            if yon:
                k.yon.append((yon, w))
                if yon == ">" and fd[0] in ("", "1") and not ("&" in fd[1] and w.isdigit()) and w not in ("/dev/stdout", "/dev/stderr", "/dev/tty"):
                    k.cikti = True
                yon = None
            elif not k.soz and re.match(r"^[A-Za-z_]\w*\+?=", w):
                k.atama.append(w)
            else:
                k.soz.append(w)
        w, var = "", False

    def komut_bitir(boru=False):
        nonlocal k
        soz_bitir()
        yeni = Komut()
        if k.soz or k.atama or k.yon or k.alt:
            sonuc.append(k)
            yeni.onceki = k if boru else None
        k = yeni

    def ic(metin):
        a = ayristir(metin, derin + 1)
        k.alt.extend(a)

    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:
            if s[i + 1] != "\n":
                w += s[i + 1]
                var = True
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            j = n if j < 0 else j
            w += s[i + 1:j]
            var, i = True, j + 1
            continue
        if c == '"':
            var = True
            i += 1
            while i < n and s[i] != '"':
                if s[i] == "\\" and i + 1 < n:
                    w += s[i + 1]
                    i += 2
                elif s.startswith("$(", i) and not s.startswith("$((", i):
                    j = parantez_sonu(s, i + 1)
                    ic(s[i + 2:j])
                    w += "$()"
                    i = j + 1
                elif s[i] == "`":
                    j = s.find("`", i + 1)
                    j = n if j < 0 else j
                    ic(s[i + 1:j])
                    w += "$()"
                    i = j + 1
                else:
                    w += s[i]
                    i += 1
            i += 1
            continue
        if (s.startswith("$(", i) and not s.startswith("$((", i)) or (c in "<>" and s.startswith("(", i + 1)):
            j = parantez_sonu(s, i + 1)
            ic(s[i + 2:j])
            w += "$()"
            var, i = True, j + 1
            continue
        if c == "`":
            j = s.find("`", i + 1)
            j = n if j < 0 else j
            ic(s[i + 1:j])
            w += "$()"
            var, i = True, j + 1
            continue
        if c == "#" and not var:
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in " \t":
            soz_bitir()
        elif c in "<>":
            no = w if w.isdigit() else ""
            if no:
                w, var = "", False
            soz_bitir()
            j = i
            while j < n and s[j] in "<>&":
                j += 1
            yon, fd = "<" if c == "<" else ">", (no, s[i:j])
            i = j
            continue
        elif c in ";\n":
            komut_bitir()
        elif c == "&":
            if s.startswith("&>", i):
                i += 1
                continue
            komut_bitir()
        elif c == "|":
            cift = s.startswith("||", i)
            komut_bitir(boru=not cift)
            i += 2 if cift or s.startswith("|&", i) else 1
            continue
        elif c in "()" and not var:
            komut_bitir()
        else:
            w += c
            var = True
        i += 1
    komut_bitir()
    if govdeler and sonuc:
        for x in sonuc:  # gövde yalnız kabuğa ya da yorumlayıcıya veriliyorsa incelenir
            if x.soz and cozumle(x)[0] in KABUK | YORUM:
                x.govde = "\n".join(govdeler)
    for g in canli:
        if "$(" in g or "`" in g:
            sonuc += ayristir(': "' + g.replace('"', "") + '"', derin + 1)
    return sonuc


def cozumle(k):
    """Sarmalayıcıları (sudo, env, npx, timeout…) soyar; (ad, argümanlar) döndürür."""
    a = list(k.soz)
    while a:
        ad = os.path.basename(a[0])
        if ad in SARAN:
            degerli, a = DEGERLI.get(ad, "").split(), a[1:]
            while a and (a[0].startswith("-") or re.match(r"^\d+(\.\d+)?[smhd]?$", a[0]) or re.match(r"^[A-Za-z_]\w*=", a[0])):
                if ad == "env" and a[0] in ("-S", "--split-string") and len(a) > 1:
                    a = a[1].split() + a[2:]
                    continue
                if "=" in a[0] and not a[0].startswith("-") and a[0] not in k.atama:
                    k.atama.append(a[0])
                a = a[2:] if a[0] in degerli else a[1:]
            continue
        if ad in ("npx", "bunx", "pnpx") or (ad in PAKET | {"bundle", "poetry", "uv", "pipenv"} and len(a) > 1 and a[1] in ("exec", "dlx", "x", "run") and not (ad in PAKET and a[1] == "run")):
            a = a[1:] if ad in ("npx", "bunx", "pnpx") else a[2:]
            while a and a[0].startswith("-"):
                a = a[2:] if a[0] in ("-p", "--package") else a[1:]
            continue
        if ad == "script" and len(a) > 1:
            i = 1
            while i < len(a) and a[i].startswith("-"):
                i += 2 if a[i] in ("-t", "-T") else 1
            if len(a) > i + 1:
                a = a[i + 1:]
                continue
        if ad == "xcrun" and len(a) > 1:
            i = 1
            while i < len(a) and a[i].startswith("-"):
                i += 2 if a[i] in ("--sdk", "-sdk", "--toolchain", "-toolchain") else 1
            if i < len(a) and a[i] in ("git", "python3", "swift", "make"):
                a = a[i:]
                continue
        if re.match(r"^python[\d.]*$", ad) and len(a) > 2 and a[1] == "-m" and a[2] in MODUL:
            a = [MODUL[a[2]]] + a[3:]
        break
    if not a:
        return "", []
    ad = re.sub(r"(?<=.)@[\w.^~-]+$", "", os.path.basename(a[0]))
    ad = re.sub(r"^python[\d.]*$", "python3", ad)
    return {"firebase-tools": "firebase", "flyctl": "fly", "gsed": "sed"}.get(ad, ad), a[1:]


def konum(arg, degerli=()):
    """Seçenek olmayan argümanlar; `degerli` seçeneklerin değerini atlar."""
    out, atla = [], False
    for x in arg:
        if atla:
            atla = False
        elif x.startswith("-") and x != "-":
            atla = x in degerli
        else:
            out.append(x)
    return out


# ---------------------------------------------------------------- denetim
class Denetim:
    def __init__(self, cwd, alt_ajan):
        self.cwd, self.alt, self.bulgu = cwd, alt_ajan, []
        self.commit, self.ekle, self.indirilen, self.var, self.belirsiz = [], [], set(), {}, False

    def b(self, tur, neden):
        """tur: deny | ask | altdeny (yalnız alt ajanda yasak)"""
        if tur == "altdeny":
            if self.alt:
                self.bulgu.append(("deny", neden))
        else:
            self.bulgu.append((tur, neden))

    def metin(self, s, derin=0):
        if derin > 4:
            return
        ks = ayristir(s)
        tumu = []

        def topla(l, icte):
            for k in reversed(l):  # boruda sondan başa: `| cat` çıktıyı yine ekrana verir
                k.tuketilen = k.tuketilen or icte or k.cikti
                if k.onceki is not None and (k.tuketilen or cozumle(k)[0] not in GECIREN):
                    k.onceki.tuketilen = True
            for k in l:
                tumu.append(k)
                topla(k.alt, k.tuketilen or cozumle(k)[0] not in ("echo", "printf"))
        topla(ks, False)
        git_yazan = any("git" in k.soz[:3] and {"commit", "push", "merge", "rebase"} & set(k.soz) for k in tumu)
        for k in tumu:
            self.guvenli(k, git_yazan, derin)

    def guvenli(self, k, git_yazan, derin):
        """Tek komuttaki kanca hatası öteki kararları düşürmez."""
        try:
            self.komut(k, git_yazan, derin)
        except Exception as e:
            log(f"HATA komut {type(e).__name__}: {e}")
            self.b("ask", "kanca bu komutu çözümleyemedi")

    def yerine(self, w):
        """Aynı komutta atanan değişkeni açar: `F=.env; cat $F`."""
        return re.sub(r"\$(\w+)|\$\{(\w+)\}", lambda m: self.var.get(m.group(1) or m.group(2), m.group(0)), w) if "$" in w and self.var else w

    def sm(self, w):
        """sir_mi + göreli yolun bulunduğu klasöre göre hali + sır klasörünün kendisi."""
        if sir_mi(w):
            return True
        if w.startswith("-") or re.search(r"[\s$]", w):
            return False
        t = self.tam(w)
        return bool(SIR_KLASOR.search(t) or SIR_DIZIN.search(t))

    def calistir(self, soz, onceki, derin):
        """xargs, find -exec gibi komutların çağırdığı komutu denetler."""
        if soz and derin < 5:
            k = Komut()
            k.soz, k.onceki = list(soz), onceki
            self.guvenli(k, False, derin + 1)

    def komut(self, k, git_yazan, derin):
        k.soz, k.yon = [self.yerine(x) for x in k.soz], [(y, self.yerine(h)) for y, h in k.yon]
        ad, arg = cozumle(k)
        for t in k.atama:
            v, _, deger = t.partition("=")
            if not k.soz:
                self.var[v.rstrip("+")] = self.yerine(deger)
            if (v in ("HUSKY", "LEFTHOOK") and deger.lower() in ("0", "false")) or v in ("PRE_COMMIT_ALLOW_NO_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT") \
                    or (v in ("SKIP", "HUSKY", "LEFTHOOK") and git_yazan):
                self.b("deny", "commit kancasını kapatan ortam değişkeni")
        for yon, hedef in k.yon:
            if yon == ">" and sir_mi(hedef):
                self.b("ask", "sır dosyasına yazılıyor: " + os.path.basename(hedef))
            if yon == ">" and TARAMA_AYARI.search(hedef):
                self.b("ask", "sır taramasının istisna listesi değişiyor")
            if yon == "<" and self.sm(hedef) and ad not in ("source", "."):
                self.b("deny", "sır dosyası okunamaz: " + os.path.basename(hedef))
            if yon == ">" and AYAR.search(self.tam(hedef)):
                self.b("altdeny", "alt ajan Claude ayarlarına ve kancalara dokunamaz")
        if not ad:
            return
        if ad == "export":
            k2 = Komut()
            k2.atama = [x for x in arg if "=" in x]
            return self.komut(k2, True, derin)
        if ad in ("cd", "pushd"):
            p = konum(arg)
            if p and "$" not in ac(p[0]):
                self.cwd = self.tam(p[0])
            elif p and not self.kok_mu(k):
                self.belirsiz = True
            return
        inen = lambda l: any(cozumle(x)[0] in ("curl", "wget") or inen(x.alt) for x in l)
        if ad in KABUK | {"eval", "source", "."}:
            if inen(k.alt):
                self.b("ask", "internetten indirilen betik doğrudan çalıştırılıyor")
            if ad == "eval":
                self.metin(" ".join(arg), derin + 1)
            for i, x in enumerate(arg):
                if ad in KABUK and re.match(r"^-[a-z]*c[a-z]*$", x) and i + 1 < len(arg):
                    self.metin(arg[i + 1], derin + 1)
                    break
            if any(self.tam(x) in self.indirilen for x in arg):
                self.b("ask", "internetten indirilen betik doğrudan çalıştırılıyor")
            if k.govde and ad in KABUK:
                self.metin(k.govde, derin + 1)
            if ad in KABUK and k.onceki is not None and cozumle(k.onceki)[0] in ("echo", "printf"):
                self.metin("\n".join(cozumle(k.onceki)[1]), derin + 1)
        if ad in KABUK | YORUM:
            betik = [x for x in arg if x != "-"]
            o = k.onceki
            while o is not None:
                if cozumle(o)[0] in ("curl", "wget") and (not betik or (ad in KABUK and betik[0] == "-s")):
                    self.b("ask", "internetten indirilen betik doğrudan çalıştırılıyor")
                    break
                o = o.onceki
        if ad in YORUM:
            kod_i = [i + 1 for i, x in enumerate(arg[:-1]) if re.match(r"^-[a-zA-Z]*[cepr]$|^--(eval|print)$", x)]
            for kod in [arg[i] for i in kod_i] + [k.govde]:
                for m in SIR_ACAN.finditer(kod):
                    yazar = re.match(r"\s*,\s*(mode\s*=\s*)?['\"][wax]", kod[m.end():])
                    self.b("ask" if yazar else "deny", "betik içinden sır dosyası " + ("yazılıyor" if yazar else "okunuyor"))
                if re.search(r"\.claude/(hooks|agents|skills|commands|settings)|\.gemini/", kod) and \
                        re.search(r"['\"][wa]b?\+?['\"]|\.write|writeFile|write_text|unlink|remove|rename|rmtree|replace\(|move|copy", kod):
                    self.b("altdeny", "alt ajan Claude ayarlarına ve kancalara dokunamaz")
            if ad in ("perl", "ruby") and kod_i and any(self.sm(x) for x in arg[kod_i[0] + 1:]):
                self.b("deny", "sır dosyası okunamaz")
        if ad in ("curl", "wget"):
            for i, x in enumerate(arg[:-1]):
                if x in ("-o", "--output", "-O", "--output-document"):
                    self.indirilen.add(self.tam(arg[i + 1]))
            self.indirilen |= {self.tam(h) for y, h in k.yon if y == ">"}
        self.sir(ad, arg, k)
        self.ayar(ad, arg)
        f = getattr(self, "k_" + re.sub(r"\W", "_", ad), None)
        if f:
            f(arg, k, derin)
        elif ad in PAKET:
            self.paket(ad, arg, derin)
        elif ad in ("psql", "pg_dump", "pg_dumpall", "pg_restore", "mysql", "mysqldump", "mongosh", "mongodump", "redis-cli"):
            self.vt(arg, k)
        elif ad in ("scp", "rsync", "sftp"):
            if any(re.match(rf"^(?!{YEREL}:)[\w.@-]{{2,}}:(?!//)|^(rsync|sftp)://", x) for x in konum(arg, ("-e", "-i", "-P", "-F", "-o", "--exclude", "--include"))) \
                    or (ad == "sftp" and konum(arg)):
                self.b("ask", "uzak sunucuya bağlantı")
        elif ad in BULUT:
            self.bulut(ad, arg)
        elif ad in ("kubectl", "helm") and set(arg) & {"apply", "delete", "create", "patch", "scale", "rollout", "install", "upgrade", "uninstall", "exec", "replace", "edit", "set",
                                                       "label", "annotate", "taint", "drain", "cordon", "uncordon", "cp", "run", "expose", "autoscale", "rollback"}:
            self.b("ask", "canlı altyapı değişikliği")
        elif ad in ("terraform", "tofu", "pulumi") and set(arg) & {"apply", "destroy", "up", "import"}:
            self.b("ask", "canlı altyapı değişikliği")
        elif ad in ("cargo", "twine", "gem", "poetry", "uv") and set(arg[:1]) & {"publish", "upload", "push"} and "--dry-run" not in arg:
            self.b("ask", "paket yayınlama")
        elif (ad == "pod" and arg[:2] == ["trunk", "push"]) or (ad == "eas" and set(arg[:1]) & {"submit", "update"}):
            self.b("ask", "mağazaya gönderim ya da paket yayınlama")

    def bulut(self, ad, arg):
        """Okuma fiili tanınmıyorsa sorulur."""
        p = konum(arg, ("--profile", "--region", "--project", "-a", "--app", "--output", "--format", "--query", "-o", "--zone", "--account"))
        if not p or {"--help", "-h", "--version", "--dryrun", "--dry-run"} & set(arg):
            return
        if any(BULUT_SIR.match(x) for x in p) or (ad == "heroku" and p == ["config"]):
            return self.b("ask", f"canlı sır yazdırılıyor ({ad})")
        if p[0] in BULUT_YEREL:
            return
        if any(BULUT_YAZAN.match(x) for x in p[:5]) or not any(BULUT_OKUYAN.match(x) for x in p):
            self.b("ask", f"canlı altyapı değişikliği ({ad})")

    def ayar(self, ad, arg):
        """Alt ajan Claude/Gemini ayarlarını ve kancaları yalnız okuyabilir."""
        if not self.alt:
            return
        yol = lambda x: not x.startswith("-") and bool(AYAR.search(self.tam(x)))
        hedef = [x for a in arg for x in ({a, a.partition("=")[2]} if "=" in a else {a}) if x and yol(x)]
        if not hedef:
            return
        p = konum(arg)
        if ad in ("cp", "ditto", "rsync", "install", "scp"):
            kotu = bool(p) and (yol(p[-1]) or any(re.match(r"^(-t|--target-directory)", x) for x in arg))
        elif ad in KABUK | YORUM | {"source", "."}:
            kotu = any(yol(x) for x in p[1:])
        elif ad == "find":
            kotu = any(x in ("-delete", "-exec", "-execdir", "-ok", "-fprint") for x in arg)
        elif ad in ("sort", "sed", "awk", "gawk", "yq"):
            kotu = any(re.match(r"^-[a-zA-Z]*[io]|^--(in-place|output|inplace)", x) for x in arg)
        else:
            kotu = ad not in ZARARSIZ
        if kotu:
            self.b("deny", "alt ajan Claude ayarlarına ve kancalara dokunamaz")

    @staticmethod
    def kok_mu(k):
        """`$(git rev-parse --show-toplevel)`: aynı deponun kökü."""
        return any("rev-parse" in x.soz and "--show-toplevel" in x.soz for x in k.alt)

    def tam(self, p):
        p = ac(p)
        return os.path.normpath(p if os.path.isabs(p) else os.path.join(self.cwd, p))

    # -- sır dosyası
    def sir(self, ad, arg, k):
        if ad == "cut" and re.search(r"(^|\s)-d\s*=\s", " ".join(arg) + " ") and re.search(r"(^|\s)-f\s*1(\s|$)", " ".join(arg)):
            return
        if ad in ("cp", "mv", "ln", "install", "ditto"):
            p = konum(arg)
            kaynak, hedef = p[:-1], p[-1:] or [""]
            if any(map(self.sm, kaynak)):  # worktree'ye .env kopyalamak olağandır: sorulur; geçici klasöre ya da başka ada kopya yasak
                t = self.tam(hedef[0])
                olagan = not any(SIR_DIZIN.search(self.tam(x)) or SIR_KLASOR.search(self.tam(x)) for x in kaynak) and (sir_mi(hedef[0]) or hedef[0].endswith(("/", ".")) or os.path.isdir(t)) and not re.match(r"(/private)?(/tmp|/var)/", t + "/")
                self.b("ask" if olagan else "deny", "sır dosyası kopyalanıyor ya da taşınıyor")
            if TARAMA_AYARI.search(hedef[0]):
                self.b("ask", "sır taramasının istisna listesi değişiyor")
            return
        arg = self.ele(ad, arg)
        aday = list(arg)
        if ad in DESENLI and "\0desen" not in arg and not any(re.match(r"^(-f|--file|--from-file)", x) for x in arg):
            p = konum(arg, ("-A", "-B", "-C", "-m", "-t", "-g", "--include", "--exclude", "--glob"))
            if p and p[0] in aday:
                aday.remove(p[0])  # ilk konum argümanı desendir, dosya değil
        aday = [x for x in aday if not re.match(r"^--?(exclude|ignore)", x)]
        if ad == "find":
            for i, x in enumerate(arg):
                if x in ("-exec", "-execdir", "-ok") and i + 1 < len(arg) and os.path.basename(arg[i + 1]) in OKUYAN and any(map(sir_mi, arg)):
                    self.b("deny", "sır dosyası okunamaz")
                if x in ("-exec", "-execdir", "-ok"):
                    son = next((j for j in range(i + 1, len(arg)) if arg[j] in (";", "+")), len(arg))
                    ic = arg[i + 1:son]
                    if ic[:1] and os.path.basename(ic[0]) == "rm" and any(re.match(r"^-[a-zA-Z]*[rR]", y) for y in ic) and self.tam(arg[0]).lower() in KORUNAN \
                            and not any(re.match(r"^-(i?name|i?path|i?regex|empty|newer|mtime|size|user)", y) for y in arg[:i]):
                        self.b("deny", "korunan klasör toptan silinemez: " + arg[0])
                    self.calistir([y.replace("{}", "x") for y in ic], None, 1)
            return
        if ad == "xargs" and k.onceki is not None:
            p = konum(arg, ("-n", "-I", "-P", "-L"))
            if p and os.path.basename(p[0]) in OKUYAN and any(map(sir_mi, k.onceki.soz)):
                self.b("deny", "sır dosyası okunamaz")
            atla, i = ("-n", "-I", "-P", "-L", "-s", "-E", "-J", "-R", "-d", "-a"), 0
            while i < len(arg) and arg[i].startswith("-"):
                i += 2 if arg[i] in atla else 1
            self.calistir(arg[i:], None, 1)
            return
        if ad == "tee":
            for x in konum(arg):
                if sir_mi(x):
                    self.b("ask", "sır dosyasına yazılıyor: " + os.path.basename(x))
                if TARAMA_AYARI.search(x):
                    self.b("ask", "sır taramasının istisna listesi değişiyor")
            return
        if ad in ("docker", "podman") and arg[:1] and arg[0] in ("run", "exec", "compose"):
            i = next((i for i, x in enumerate(arg) if os.path.basename(x) in OKUYAN), None)
            if i is not None and any(sir_mi(x) for x in arg[i + 1:]):
                self.b("deny", "sır dosyası kapsayıcı üzerinden okunamaz")
        if ad in OKUYAN:
            if ad in ("curl", "wget"):
                for i, x in enumerate(arg[:-1]):
                    if x in ("-o", "--output", "-O", "--output-document") and sir_mi(arg[i + 1]) and arg[i + 1] in aday:
                        aday.remove(arg[i + 1])
                        self.b("ask", "sır dosyasına yazılıyor: " + os.path.basename(arg[i + 1]))
            if ad == "tar":
                for i, x in enumerate(arg[:-1]):
                    if x in ("-C", "--directory"):
                        aday += [os.path.join(arg[i + 1], y) for y in konum(arg[i + 2:])]
            if ad == "openssl" and arg[:1] and arg[0] in ("x509", "verify", "s_client", "crl", "req", "version", "rand"):
                aday = [x for x in aday if not x.lower().endswith(".pem")]
            kotu = next((x for x in aday if self.sm(x)), None)
            if kotu:
                self.b("deny", f"sır dosyası okunamaz: {os.path.basename(kotu)}. Değişken adları için yalnız `cut -d= -f1 .env` kullanılabilir")

    @staticmethod
    def ele(ad, arg):
        """Dosya okumayan seçenek değerlerini çıkarır (dışlama deseni, arama deseni, sertifika, jq değişkeni)."""
        cikar = {"--exclude": 1, "--exclude-dir": 1, "--ignore": 1, "--ignore-file": 1, "--cacert": 1, "--capath": 1}
        if ad in DESENLI:
            cikar |= {"-e": 1, "--regexp": 1, "--expression": 1} if ad != "jq" and ad != "yq" else {"--arg": 2, "--argjson": 2}
        out, i, desen = [], 0, False
        while i < len(arg):
            x = arg[i]
            if ad == "zip" and x in ("-x", "--exclude"):
                break
            if x in cikar:
                desen = desen or x in ("-e", "--regexp", "--expression")
                i += 1 + cikar[x]
                continue
            if ad in DESENLI and ad not in ("jq", "yq") and re.match(r"^(-e.|--(regexp|expression)=)", x):
                desen = True
            else:
                out.append(x)
            i += 1
        return out + (["\0desen"] if desen else [])

    # -- komutlar
    def k_rm(self, arg, k, derin):
        hedef = konum(arg)
        for x in hedef:
            t = self.tam(x)
            if re.search(r"/(\.git/hooks|\.husky)(/|$)", t):
                self.b("ask", "commit kancası siliniyor")
        if any(re.match(r"^-[a-zA-Z]*[rR]", x) or x == "--recursive" for x in arg):
            for x in hedef:
                if re.sub(r"/\*+$", "", self.tam(x)).lower() in KORUNAN or x in ("/*",):
                    self.b("deny", "korunan klasör toptan silinemez: " + x)

    def k_find(self, arg, k, derin):
        if "-delete" in arg and any(self.tam(x).lower() in KORUNAN for x in arg[:1]):
            self.b("ask", "korunan klasörde toplu silme")

    def k_chmod(self, arg, k, derin):
        if any(re.match(r"^[augo]*-[rw]*x|^-[rw]*x", x) for x in arg) and any(re.search(r"(\.git/hooks|\.husky)/", x) for x in arg):
            self.b("deny", "commit kancası kapatılamaz")

    def k_git(self, arg, k, derin):
        a, dizin = list(arg), self.cwd
        while a and a[0].startswith("-"):
            if a[0] in ("-c", "--config-env") and len(a) > 1:
                if a[1].lower().startswith("core.hookspath"):
                    self.b("deny", "git kanca yolu değiştirilemez")
                a = a[2:]
            elif a[0] in ("-C", "--git-dir", "--work-tree", "--namespace") and len(a) > 1:
                if a[0] == "-C":
                    dizin = self.tam(a[1])
                a = a[2:]
            else:
                a = a[1:]
        if not a:
            return
        alt, a = a[0], a[1:]
        if any(re.match(r"^--no-veri(f|fy)?$", x) for x in a) and alt in ("commit", "push", "merge", "am", "rebase", "cherry-pick", "pull"):
            self.b("deny", "commit kancası atlatılamaz (--no-verify)")
        if alt == "config":
            i = next((i for i, x in enumerate(a) if x.lower() == "core.hookspath"), None)
            if i is not None and not {"--get", "--get-all", "get"} & set(a) and (len(a) > i + 1 or {"--unset", "--unset-all", "unset"} & set(a)):
                olagan = len(a) > i + 1 and a[i + 1].rstrip("/") in (".husky", ".husky/_", ".githooks")
                self.b("ask" if olagan else "deny", "git kanca yolu değiştiriliyor")
        elif alt == "commit":
            for x in a:
                if re.match(r"^-[a-zA-Z]+$", x):
                    for h in x[1:]:
                        if h in "mFCctSu":
                            break
                        if h == "n":
                            self.b("deny", "commit kancası atlatılamaz (-n)")
            if (self.belirsiz and dizin == self.cwd) or ("$" in dizin and not self.kok_mu(k)):
                self.b("ask", "commit yapılacak klasör okunamadı, sır taraması yapılamıyor")
            self.commit.append(self.cwd if "$" in dizin else dizin)
        elif alt in ("add", "stage"):
            p = konum(a)
            if any(self.sm(x) for x in p):
                self.b("ask", "sır dosyası git'e ekleniyor")
            zorla = any(re.match(r"^-[a-zA-Z]*f|^--force$", x) for x in a)
            butun = any(re.match(r"^-[a-zA-Z]*[Au]|^--(all|update)$", x) for x in a)
            self.ekle += [(dizin, x, zorla) for x in p or ([":/"] if butun else ["."])]
        elif alt in ("show", "diff", "log", "cat-file", "blame", "grep"):
            p, i, yama = [], 0, any(re.match(r"^(-p|-u|--patch|-U\d*|--unified.*|-L.*|-c|--cc)$", x) for x in a)
            while i < len(a):  # arama deseni ve biçim değeri dosya değildir
                if a[i] in ("--grep", "--author", "--format", "--pretty", "-S", "-G", "-e", "--since", "--until"):
                    i += 2
                    continue
                p.append(a[i])
                i += 1
            if alt == "grep" and "-e" not in a and konum(p):
                p.remove(konum(p)[0])
            ozet = {"--stat", "--name-only", "--name-status", "--shortstat", "--numstat", "--summary"} & set(a)
            if any(self.sm(x) for x in p) and (yama if alt == "log" or ozet else True):
                self.b("deny", "sır dosyasının içeriği git üzerinden okunamaz")
        elif alt == "send-pack" or (alt in ("subtree", "lfs") and "push" in a[:3]):
            self.b("altdeny", "alt ajan push, PR ve birleştirme yapamaz")
        elif alt == "push" and not {"--dry-run", "-n"} & set(a):
            self.b("altdeny", "alt ajan push, PR ve birleştirme yapamaz")
            p = konum(a, ("-o", "--push-option", "--receive-pack", "--repo"))
            if any(re.match(r"^--(forc|mirr|prune)", x) or re.match(r"^-[a-zA-Z]*f", x) for x in a) or any(x.startswith("+") for x in p):
                self.b("ask", "zorla push")
            if any(re.match(r"^--dele", x) for x in a) or any(re.match(r"^-[a-zA-Z]*d", x) for x in a) or any(re.match(r"^:.", x) for x in p):
                self.b("ask", "uzak dal siliniyor")

    def k_gh(self, arg, k, derin):
        p = konum(arg, ("-R", "--repo"))
        a, b = (p + ["", ""])[:2]
        if a == "auth" and (b == "token" or {"-t", "--show-token"} & set(arg)):
            self.b("deny", "GitHub belirteci yazdırılamaz")
        if a == "config" and any("token" in x for x in p):
            self.b("deny", "GitHub belirteci yazdırılamaz")
        if (a, b) in {("repo", x) for x in ("delete", "create", "edit", "rename", "archive", "fork", "sync")} | \
                {(g, x) for g in ("secret", "variable") for x in ("set", "delete")} | {("release", x) for x in ("create", "delete", "edit", "upload")} | \
                {("gist", x) for x in ("create", "edit", "delete")} | {("workflow", x) for x in ("run", "enable", "disable")} | {("ruleset", "delete"), ("ssh-key", "add"), ("deploy-key", "add")}:
            self.b("ask", "GitHub'da yazma")
        elif a == "api":
            yontem = next((arg[i + 1] for i, x in enumerate(arg[:-1]) if x in ("-X", "--method")), None) or \
                next((re.sub(r"^(-X|--method=)", "", x) for x in arg if re.match(r"^(-X\w|--method=)", x)), None)
            govde = any(re.match(r"^(-f|-F|--field|--raw-field|--input)", x) for x in arg)
            if "graphql" in arg:
                if any(re.search(r"\bmutation\b", x) for x in arg):
                    self.b("ask", "GitHub'da yazma")
            elif (yontem or ("POST" if govde else "GET")).upper() != "GET":
                self.b("ask", "GitHub'da yazma")
        elif a in ("pr", "issue", "run", "label", "cache", "project") and b not in ("", "view", "list", "status", "diff", "checks", "checkout", "watch", "download", "item-list", "field-list"):
            self.b("altdeny", "alt ajan push, PR, yorum ve birleştirme yapamaz")

    def k_security(self, arg, k, derin):
        if (arg and arg[0].startswith("find-") and any(re.match(r"^-[a-zA-Z]*[wg][a-zA-Z]*$", x) for x in arg)) or "dump-keychain" in arg:
            self.b("altdeny", "alt ajan Anahtar Zinciri'nden parola okuyamaz")
            if not k.tuketilen:
                self.b("ask", "Anahtar Zinciri parolası ekrana yazdırılıyor")

    def k_ssh(self, arg, k, derin):
        p = konum(arg, ("-i", "-p", "-l", "-o", "-F", "-L", "-R", "-D", "-J", "-E", "-S", "-W", "-b", "-c", "-m", "-O", "-Q", "-w", "-B", "-I"))
        if p and not {"-V", "-G", "-Q"} & set(arg) and not re.search(r"^git@(github|gitlab)\.com$", p[0]) and not re.search(rf"(^|@){YEREL}$", p[0]):
            self.b("ask", "uzak sunucuya bağlantı")

    def vt(self, arg, k):
        ev = [arg[i + 1] for i, x in enumerate(arg[:-1]) if x in ("-h", "--host")] + \
             [re.sub(r"^(-h|--host=)", "", x) for x in arg if re.match(r"^(-h[\w.]|--host=)", x)] + [t[7:] for t in k.atama if t.startswith("PGHOST=")]
        ev = [x for x in ev if not x.startswith("/") and "$" not in x]
        url = [x for x in arg if re.search(r"^\w+(\+\w+)?://", x)]
        if any(not re.match(rf"^{YEREL}$", x) for x in ev) or any(not re.match(rf"^\w+(\+\w+)?://([^@/]*@)?({YEREL}|/|$)", x) for x in url) \
                or any(re.search(r"\$\{?\w*(PROD|LIVE|CANLI|REMOTE|LINKED)", x, re.I) for x in arg):
            self.b("ask", "uzak veritabanına bağlantı")

    def k_supabase(self, arg, k, derin):
        p = " ".join(konum(arg, ("--project-ref", "--workdir")))
        uzak = any(x.startswith(("--linked", "--db-url")) for x in arg)
        # db reset yalnız --linked / --db-url ile canlıya gider; düz hali yerel Docker yığınını sıfırlar (Ozan, 2026-12-01).
        if re.match(r"(functions (deploy|delete)|secrets (set|unset)|projects (create|delete)|branches (create|delete|merge|update)|config push|domains|sso (add|remove|update)|storage (rm|cp|mv))", p) \
                or (p.startswith("db push") and not {"--dry-run", "--local"} & set(arg)) \
                or (uzak and re.match(r"(db (reset|query)|migration (up|down|repair)|seed)", p)) or (p.startswith("migration repair") and "--local" not in arg):
            self.b("ask", "Supabase canlı yazma")

    def k_firebase(self, arg, k, derin):
        p = " ".join(konum(arg, ("--project", "-P", "--only", "--config")))
        if "--dry-run" not in arg and re.match(r"(deploy|hosting:(channel:(deploy|delete)|clone|disable|sites:(create|delete))|ext:(install|update|uninstall|configure)|appdistribution:distribute|functions:config:get|functions:(delete|config:set|config:unset|secrets:(set|destroy))|firestore:(delete|indexes:delete)"
                                               r"|database:(set|update|remove|push|import)|auth:import|remoteconfig:rollback|apphosting:|projects:create|apps:create)", p):
            self.b("ask", "Firebase canlı yazma")
        if re.match(r"(functions:secrets:access|login:ci)", p):
            self.b("deny", "sır yazdıran komut")

    def k_vercel(self, arg, k, derin):
        p = konum(arg, ("--scope", "--cwd", "-S"))
        if {"--prod", "--prebuilt"} & set(arg) or (not p and not {"--version", "-v", "--help", "-h"} & set(arg)) or \
                (p and p[0] in ("deploy", "promote", "rollback", "remove", "rm", "alias", "domains", "dns", "redeploy", "env") and p[1:2] != ["ls"]):
            self.b("ask", "Vercel canlı yazma ya da sır çekme (Vercel projelerde kullanılmaz)")

    def k_wrangler(self, arg, k, derin):
        p = konum(arg, ("--env", "-e", "--config", "-c", "--name", "--command", "--file", "--cwd", "--project-name", "--branch", "--binding", "--namespace-id"))
        a, b, c = (p + ["", "", ""])[:3]
        if "--dry-run" in arg or "--help" in arg:
            return
        yerel = "--local" in arg
        if a in ("deploy", "publish", "delete", "rollback", "triggers") or (a == "secret" and b != "list") or \
                (a == "versions" and b in ("upload", "deploy", "secret")) or (a == "pages" and b not in ("dev", "functions", "") and not {"list", "tail"} & set(p) and b != "download"):
            return self.b("ask", "Cloudflare canlı yazma")
        if a == "d1":
            if "--remote" in arg and (b in ("execute", "export") or c == "apply"):
                sql = next((arg[i + 1] for i, x in enumerate(arg[:-1]) if x == "--command"), "")
                if not (re.match(r"\s*(select|explain|pragma\s+table)", sql, re.I) and not yazan_sql(sql)):
                    self.b("ask", "Cloudflare D1 canlı veritabanı")
            elif b in ("create", "delete", "time-travel") and "info" not in p:
                self.b("ask", "Cloudflare canlı yazma")
        elif a in ("kv", "r2", "queues", "hyperdrive", "vectorize", "workflows", "containers", "dispatch-namespace", "secrets-store", "pipelines", "cert", "mtls-certificate") \
                and not yerel and set(p[1:5]) & YAZAN_FIIL:
            self.b("ask", "Cloudflare canlı yazma")

    def k_cloudflared(self, arg, k, derin):
        if "tunnel" in arg and (set(arg) & {"create", "delete", "route", "run"} or any(x.startswith("--url") for x in arg)):
            self.b("ask", "yerel sunucu internete açılıyor (Cloudflare tüneli)")

    def k_ngrok(self, arg, k, derin):
        self.b("ask", "yerel sunucu internete açılıyor")

    def k_docker(self, arg, k, derin):
        if "push" in arg[:2] or any(x == "--push" or "type=registry" in x for x in arg) or any(re.match(r"^(ssh|tcp)://", x) for x in arg) or "--context" in arg:
            self.b("ask", "canlı altyapı değişikliği")

    def k_xcrun(self, arg, k, derin):
        if "altool" in arg or ("notarytool" in arg and "submit" in arg):
            self.b("ask", "mağazaya gönderim")

    def k_fastlane(self, arg, k, derin):
        if any(re.match(r"(deliver|pilot|release|upload|beta|supply)", x) for x in arg):
            self.b("ask", "mağazaya gönderim")

    def paket(self, ad, arg, derin):
        dizin = self.cwd
        for i, x in enumerate(arg[:-1]):
            if x in ("-C", "--dir", "--prefix", "--cwd"):
                dizin = self.tam(arg[i + 1])
        p = konum(arg, ("-C", "--dir", "--prefix", "--cwd", "--filter", "-F", "-w", "--workspace"))
        if not p:
            return
        if p[0] == "publish" and "--dry-run" not in arg:
            return self.b("ask", "paket yayınlama")
        betik = p[1] if p[0] in ("run", "run-script") and len(p) > 1 else p[0]
        try:
            with open(os.path.join(dizin, "package.json"), encoding="utf-8") as f:
                govde = (json.load(f).get("scripts") or {}).get(betik)
        except (OSError, ValueError, AttributeError):
            govde = None
        if isinstance(govde, str):
            alt = Denetim(dizin, self.alt)
            alt.metin(govde, derin + 1)
            for t, neden in alt.bulgu:
                self.b(t, f"`{betik}` betiği: {neden}")
            self.commit += alt.commit
            self.ekle += alt.ekle
        elif re.match(r"^(deploy|release|publish)(:|$)", betik):
            self.b("ask", f"`{betik}` betiği canlıya yazabilir")
        elif ad != "npm" and p[0] not in ("run", "run-script", "install", "add", "test"):  # `pnpm wrangler deploy`
            k = Komut()
            k.soz = arg[arg.index(p[0]):]
            self.komut(k, False, derin + 1) if os.path.basename(p[0]) not in PAKET else None


def yazan_sql(q):
    q = re.sub(r"--[^\n]*|/\*.*?\*/", " ", q, flags=re.S)
    q = re.sub(r"'(?:[^']|'')*'|\"[^\"]*\"", "''", q)
    return bool(SQL_YAZAN.search(q))


# ---------------------------------------------------------------- commit öncesi sır taraması
BUTCE = 45  # sn; settings.json sınırı 60. Aşılırsa Claude Code kancayı atlar, o yüzden önce biz durup sorarız.


def sir_tara(dizin, eklenen, son):
    """gitleaks: sahnedekiler + çalışma kopyası + aynı komutta `git add` ile eklenecek YENİ dosyalar. Deponun tamamı taranır.
    Döner: (bulgular, hata). Yeni dosyalar geçici bir dizinle (intent-to-add) taranır; gerçek dizine dokunulmaz."""
    gl = shutil.which("gitleaks") or "/opt/homebrew/bin/gitleaks"

    def kos(komut, sinir, **kw):
        kalan = min(sinir, son - time.monotonic())
        if kalan <= 0:
            raise subprocess.TimeoutExpired(komut, 0)
        return subprocess.run(komut, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=kalan, **kw)
    git = lambda *a, **kw: kos(["git", *a], 15, cwd=dizin, **kw)
    bulgu, ortam, gecici = [], dict(os.environ), None
    try:
        if not os.path.isdir(dizin) or git("rev-parse", "--git-dir").returncode:
            return [], None
        if not os.path.exists(gl):
            return [], "gitleaks kurulu değil"
        kok = git("rev-parse", "--show-toplevel").stdout.strip() or dizin
        if eklenen:
            asil = os.path.join(dizin, git("rev-parse", "--git-path", "index").stdout.strip())
            gecici = tempfile.mkdtemp(prefix="gkanca-")
            ortam["GIT_INDEX_FILE"] = os.path.join(gecici, "index")
            if os.path.exists(asil):
                shutil.copy(asil, ortam["GIT_INDEX_FILE"])
            for x, zorla in eklenen:
                bayrak = ["-N", "-f"] if zorla else ["-N"]
                if re.search(r"[$~]", x) or git("add", *bayrak, "--", x, env=ortam).returncode:
                    git("add", "-N", "--", ":/", env=ortam)
        for ek, o in ((["--staged"], None), ([], ortam)):
            r = kos([gl, "git", "--pre-commit", "--redact", "--no-banner", "--exit-code", "9", "-v", *ek, "."], 25, cwd=kok, env=o)
            if r.returncode == 9:
                al = lambda ad: re.findall(rf"^{ad}:\s+(.+)$", r.stdout, re.M)
                d, s, kural = al("File"), al("Line"), al("RuleID")
                bulgu += [f"{x}:{s[i] if i < len(s) else '?'} ({kural[i] if i < len(kural) else 'sır'})" for i, x in enumerate(d)] or ["(yer okunamadı)"]
            elif r.returncode:
                return bulgu, "gitleaks hata verdi"
    except subprocess.TimeoutExpired:
        return sorted(set(bulgu)), "sır taraması zaman aşımına uğradı"
    except Exception as e:
        log(f"HATA tarama {type(e).__name__}: {e}")
        return sorted(set(bulgu)), f"sır taraması çalışmadı ({type(e).__name__})"
    finally:
        if gecici:
            shutil.rmtree(gecici, ignore_errors=True)
    return sorted(set(bulgu)), None


# ---------------------------------------------------------------- MCP
def mcp(d, arac, g):
    _, sunucu, ad = (arac.split("__", 2) + ["", ""])[:3]
    if sunucu == "filesystem":
        yollar = [g.get("path"), g.get("source"), g.get("destination"), *(g.get("paths") or [])]
        yollar = [y for y in yollar if isinstance(y, str)]
        kotu = [y for y in yollar if sir_mi(y, True)]
        yazan = re.match(r"(write|edit|append|move|delete|create|copy)", ad)
        if kotu:
            d.b("ask" if yazan and not ad.startswith(("copy", "move")) else "deny", "sır dosyası: " + os.path.basename(kotu[0]))
        if yazan and any(AYAR.search(d.tam(y)) for y in yollar):
            d.b("altdeny", "alt ajan Claude ayarlarına ve kancalara dokunamaz")
        if ad == "delete_directory" and any(d.tam(y).lower() in KORUNAN for y in yollar):
            d.b("deny", "korunan klasör toptan silinemez")
        return
    parca = ad.split("_")
    if sunucu == "github":
        if parca[0] not in OKU_FIIL:
            d.b("altdeny", "alt ajan GitHub'da yazamaz")
            if ad in ("create_repository", "fork_repository"):
                d.b("ask", "GitHub'da yazma: " + ad)
        return
    if sunucu == "gemini":
        return d.b("altdeny", "alt ajan Gemini'yi çağıramaz; yalnız yönetici çağırır")
    if sunucu in ("claude-artifacts", "claude_ai_Claude_Docs"):
        if not re.match(r"(read|get|list|guide|describe|query|export|db_(get|list|query|profiles|usage|whoami|rules_get))", ad):
            d.b("altdeny", "alt ajan dışarıya yayın yapamaz")
        return
    if sunucu not in ("supabase", "plugin_firebase_firebase", "plugin_vercel_vercel"):
        return
    d.b("altdeny", "canlı sisteme erişen araç alt ajana kapalı")
    if ad == "execute_sql":
        if yazan_sql(g.get("query") or ""):
            d.b("ask", "canlı veritabanında yazan SQL")
        return
    if parca[0] in ("firebase", "firestore", "auth", "realtimedatabase", "remoteconfig", "storage", "messaging", "functions", "developerknowledge", "crashlytics", "apphosting", "dataconnect"):
        parca = parca[1:] or [""]
    if re.search(r"_envs?$|_env_var|token|secret|get_or_create|get_access_to", ad):
        d.b("ask", f"canlıda sır okuyan ya da yazan araç: {ad}")
    elif parca[0] not in OKU_FIIL and "_".join(parca) not in ("deploy_status", "artifact_query", "generate_typescript_types", "authenticate", "complete_authentication"):
        d.b("ask", f"canlıda yazma: {ad}")


# ---------------------------------------------------------------- giriş
def denetle(d, arac, g):
    if arac in ("Read", "Edit", "Write", "NotebookEdit"):
        yol = g.get("file_path") or g.get("notebook_path") or ""
        if sir_mi(yol, True):
            ad = os.path.basename(yol)
            d.b("deny" if arac == "Read" else "ask", f"sır dosyası {'okunamaz' if arac == 'Read' else 'değiştiriliyor'}: {ad}. "
                "Değişken adları gerekiyorsa `cut -d= -f1 <dosya>`")
        if arac != "Read":
            if AYAR.search(d.tam(yol)):
                d.b("altdeny", "alt ajan Claude ayarlarına ve kancalara dokunamaz")
            yeni, eski = g.get("new_string") or g.get("content") or "", g.get("old_string") or ""
            if TARAMA_AYARI.search(yol) or ("gitleaks:allow" in yeni and "gitleaks:allow" not in eski and not yol.endswith(".md") and "/hooks/" not in yol):
                d.b("ask", "sır taramasına istisna ekleniyor")
    elif arac in ("Grep", "Glob"):
        glob = g.get("glob") or ""
        if arac == "Grep" and (sir_mi(g.get("path") or "", True) or (not glob.startswith("!") and sir_mi(glob.replace("*", "")))):
            d.b("deny", "sır dosyası aranamaz")
    elif arac.startswith("mcp__"):
        mcp(d, arac, g)
    elif arac in ("Bash", "Monitor"):
        d.metin(g.get("command") or "")
        if d.commit and not any(t == "deny" for t, _ in d.bulgu):
            son = time.monotonic() + BUTCE
            for dizin in dict.fromkeys(d.commit):
                bulgu, hata = sir_tara(dizin, [(os.path.normpath(os.path.join(y, x)) if y != dizin and not x.startswith(":") else x, z) for y, x, z in d.ekle], son)
                if bulgu:
                    d.b("deny", "commit durduruldu, değişikliklerde olası sır var: " + "; ".join(bulgu[:8]) +
                        ". Gerçek sırsa kaldır ve Ozan'a haber ver (anahtar yenilenmeli). Yanlış alarmsa Ozan'a göster; "
                        "onayıyla `.gitleaksignore` ya da satır sonuna `gitleaks:allow` eklenir")
                elif hata:
                    d.b("ask", f"commit öncesi sır taraması yapılamadı: {hata}")


def main():
    data = json.load(sys.stdin)
    arac, g = data.get("tool_name", ""), data.get("tool_input") or {}
    alt_ajan = bool(data.get("agent_id"))
    d = Denetim(data.get("cwd") or os.getcwd(), alt_ajan)
    try:
        denetle(d, arac, g)
    except Exception as e:  # biriken kararlar düşmesin
        log(f"HATA {type(e).__name__}: {e}")
        d.b("ask", "güvenlik kancası hata verdi, işlem denetlenemedi")

    if not d.bulgu:
        return
    if alt_ajan:
        d.bulgu = [(("deny", n + ". Alt ajan canlıya yazamaz ve dışarıya gönderemez; dur ve yöneticiye raporla") if t == "ask" else (t, n)) for t, n in d.bulgu]
    tur = "deny" if any(t == "deny" for t, _ in d.bulgu) else "ask"
    neden = "[Güvenlik Hattı] " + " · ".join(dict.fromkeys(n for t, n in d.bulgu if t == tur)) + "."
    if tur == "deny":
        neden += " Başka yoldan deneme; " + ("dur ve yöneticiye raporla." if alt_ajan else "gerekiyorsa Ozan'a sor.")
    log(f"{tur.upper()} {'alt-ajan' if alt_ajan else 'ana'} {arac}: {neden}")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
          "permissionDecision": tur, "permissionDecisionReason": neden}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # girdi okunamadı
        log(f"HATA {type(e).__name__}: {e}")
    sys.exit(0)
