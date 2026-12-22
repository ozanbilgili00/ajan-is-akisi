#!/usr/bin/env python3
"""Ajan ölçümü.
  olcum.py kaydet   SubagentStop kancası: biten alt ajanın türünü, süresini ve token harcamasını
                    ~/.claude/state/ajan-olcum.jsonl dosyasına yazar.
  olcum.py ozet [gün]   Son N günün (varsayılan 30) ajan türü ve modele göre özetini basar (medyan; dolar liste fiyatıyla tahmindir,
                    abonelikte fatura değildir, yalnız karşılaştırma içindir).
Bulgu sayısı ve denetim kararı otomatik ölçülemez; onları yönetici Günlük.md'ye yazar.
"""
import json, os, statistics, sys
from datetime import datetime, timedelta

OUT = os.path.expanduser("~/.claude/state/ajan-olcum.jsonl")
# $/1M token: girdi, 5 dk önbellek yazma, önbellek okuma, çıktı (2026-12-22, platform.claude.com/docs/en/about-claude/pricing).
# Haiku 5.5: istem 100 bin tokeni geçince beş kat (ikinci satır).
FIYAT = {"fable": (8, 10, .2, 40), "opus": (4, 5, .2, 20), "sonnet": (2, 2.5, .1, 10), "haiku": (.1, .125, .01, .5), "haiku+": (.5, .625, .05, 2.5)}
ARA_SN = 300  # iki kayıt arası bundan uzunsa bekleme sayılır, etkin süreye girmez


def an(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def dolar(girdi, yazma, okuma, cikti, model):
    ad = next((k for k in ("fable", "opus", "sonnet", "haiku") if k in (model or "")), None)
    if not ad:
        return 0.0
    f = FIYAT["haiku+" if ad == "haiku" and girdi + yazma + okuma > 100_000 else ad]
    return (girdi * f[0] + yazma * f[1] + okuma * f[2] + cikti * f[3]) / 1e6


def transcript_ozeti(yol):
    o = {"girdi": 0, "onbellek_yazma": 0, "onbellek_okuma": 0, "cikti": 0, "tur": 0, "arac": 0, "model": "", "ilk": "", "son": "",
         "etkin_sn": 0, "buyuk_tur": 0, "dolar": 0.0}
    yanit = {}
    try:
        with open(yol, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                ts = r.get("timestamp") or ""
                if ts:
                    o["ilk"] = o["ilk"] or ts
                    try:
                        fark = (an(ts) - an(o["son"])).total_seconds() if o["son"] else 0
                        o["etkin_sn"] += int(fark) if 0 < fark <= ARA_SN else 0
                    except ValueError:
                        pass
                    o["son"] = ts
                m = r.get("message") or {}
                if r.get("type") != "assistant" or not isinstance(m, dict):
                    continue
                o["arac"] += sum(1 for c in (m.get("content") or []) if isinstance(c, dict) and c.get("type") == "tool_use")
                o["model"] = m.get("model") or o["model"]
                u = m.get("usage") or {}
                # Aynı yanıt içerik bloğu başına bir satır yazılır ve ilk satırlarda çıktı sayısı kısmidir: kimlik başına son satır geçerli.
                yanit[m.get("id") or len(yanit)] = ([u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                     "cache_read_input_tokens", "output_tokens")], m.get("model"))
    except OSError:
        return None
    for x, model in yanit.values():
        for ad, v in zip(("girdi", "onbellek_yazma", "onbellek_okuma", "cikti"), x):
            o[ad] += v
        o["tur"] += 1
        o["buyuk_tur"] += sum(x[:3]) > 100_000
        o["dolar"] += dolar(*x, model)
    return o


def kaydet():
    d = json.load(sys.stdin)
    kayit = {"zaman": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "dizin": d.get("cwd", ""),
             "ajan": d.get("agent_type") or "?", "ajan_kimlik": d.get("agent_id") or "", "oturum": d.get("session_id", "")}
    yol = d.get("agent_transcript_path") or ""
    t = transcript_ozeti(yol) if yol else None
    if not t and not d.get("agent_type"):
        return  # Claude Code'un türsüz iç yardımcıları: ajan işi değildir
    if t:
        try:
            a = datetime.fromisoformat(t["ilk"].replace("Z", "+00:00")); b = datetime.fromisoformat(t["son"].replace("Z", "+00:00"))
            kayit["sure_sn"] = int((b - a).total_seconds())
        except ValueError:
            pass
        for k in ("model", "tur", "arac", "girdi", "onbellek_yazma", "onbellek_okuma", "cikti", "etkin_sn", "buyuk_tur"):
            kayit[k] = t[k]
        kayit["dolar"] = round(t["dolar"], 3)
    else:
        kayit["not"] = "transcript yok; alanlar: " + ",".join(sorted(d.keys()))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def ozet(gun):
    sinir = (datetime.now() - timedelta(days=gun)).strftime("%Y-%m-%d")
    g = {}
    try:
        for line in open(OUT, encoding="utf-8"):
            r = json.loads(line)
            if r["zaman"][:10] < sinir or r["ajan"] == "?" or not r.get("tur"):
                continue
            if "dolar" not in r:  # eski kayıt: ortalama istem boyuyla yaklaşık (tekrarlı satırlar yüzünden yüksek çıkar)
                n = r["tur"]
                r["dolar"] = n * dolar(r["girdi"] / n, r["onbellek_yazma"] / n, r["onbellek_okuma"] / n, r["cikti"] / n, r.get("model"))
                r["eski"] = True
            g.setdefault((r["ajan"], (r.get("model") or "?").replace("claude-", "")), []).append(r)
    except OSError:
        print("Henüz kayıt yok."); return
    med = lambda l, f: statistics.median([f(x) for x in l])
    top = sum(x["dolar"] for l in g.values() for x in l) or 1
    print(f"Son {gun} gün · medyan · dolar liste fiyatıyla tahmin")
    print(f"{'ajan':20}{'model':13}{'iş':>4}{'etkin dk':>9}{'araç':>6}{'istem/tur bin':>15}{'$/iş':>8}{'pay':>6}")
    for (ad, model), l in sorted(g.items(), key=lambda x: -sum(r["dolar"] for r in x[1])):
        print(f"{ad:20}{model:13}{len(l):>4}{med(l, lambda r: r.get('etkin_sn', r.get('sure_sn', 0))) / 60:>9.1f}{med(l, lambda r: r.get('arac', 0)):>6.0f}"
              f"{med(l, lambda r: (r['girdi'] + r['onbellek_yazma'] + r['onbellek_okuma']) / r['tur'] / 1000):>15.0f}"
              f"{med(l, lambda r: r['dolar']):>8.2f}{sum(r['dolar'] for r in l) / top:>6.0%}")
    eski = sum(1 for l in g.values() for x in l if x.get("eski"))
    if eski:
        print(f"({eski} kayıt 2026-12-22 öncesi: süreleri beklemeyi içerir, token ve dolar tekrarlı satırlar yüzünden yüksektir)")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "ozet":
            ozet(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
        else:
            kaydet()
    except Exception:
        pass
    sys.exit(0)
