#!/usr/bin/env python3
"""Ajan kapısı (PreToolUse: Agent). Kural kaynağı: vault Kurallar/Ajan İş Akışı.md, Bölüm 1.

Yakaladığı hata: `model` yazılmadan açılan yerleşik ajan ana oturumun modelini (Opus) devralır ve iş başı maliyeti
Sonnet'in birkaç katına çıkar. Kanca hatası işi kilitlemez. Günlük: ~/.claude/state/guvenlik.log
"""
import json
import os
import re
import sys
from datetime import datetime

LOG = os.environ.get("GUVENLIK_LOG") or os.path.expanduser("~/.claude/state/guvenlik.log")
TANIMLI = {"mekanik": "haiku", "uygulayici-haiku": "haiku", "uygulayici": "sonnet", "test-yazari": "sonnet", "guvenlik-denetcisi": "sonnet"}
SERBEST = {"fork", "web-fetch", "claude-code-guide", "statusline-setup"}  # modelini kendi seçer ya da bağlamı bilerek devralır
SIRA = ["low", "medium", "high", "xhigh", "max"]
GEREKCE = "Opus gerekçesi:"
GEREKCE_DOLU = re.compile(re.escape(GEREKCE) + r"[* \t]*[^*\s(][^\n]{14,}")  # şablondaki boş ya da parantezli satır gerekçe sayılmaz


def karar(d):
    g = d.get("tool_input") or {}
    tur, model, efor, istem = g.get("subagent_type") or "general-purpose", g.get("model"), g.get("effort"), g.get("prompt") or ""
    if d.get("agent_id") and tur != "web-fetch":
        return "deny", "alt ajan başka ajan açamaz; dur ve yöneticiye raporla"
    if tur in SERBEST:
        return None
    if not model and tur not in TANIMLI:
        return "deny", (f"`{tur}` için `model` yazılmadı; yazılmazsa ana oturumun modelini (Opus) devralır. Çağrıyı `model` ve `effort` ile yinele: "
                        "web ve fizibilite araştırması sonnet/low, kod keşfi haiku/medium, kod işi için `uygulayici` ya da `uygulayici-haiku`")
    if tur not in TANIMLI and not efor:
        return "deny", f"`{tur}` için `effort` yazılmadı; yazılmazsa ana oturumun eforunu devralabilir. Araştırmada low, keşifte medium ile yinele"
    m = model or TANIMLI[tur]
    if m == "fable":
        return "ask", "Fable 5.2 alt ajanı Opus'un iki katı fiyatlı; yalnız Opus'un iki kez çözemediği işte ve Ozan'ın onayıyla"
    if m == "opus" and tur != "guvenlik-denetcisi" and not GEREKCE_DOLU.search(istem):
        return "deny", (f"Opus alt ajanı gerekçesiz açılamaz. Sonnet yeterliyse `model: sonnet` ver; değilse isteme `{GEREKCE} …` satırı ekleyip yinele")
    tavan = {"haiku": "high", "sonnet": "high" if tur == "guvenlik-denetcisi" else "medium", "opus": "high"}.get(m)
    if efor in SIRA and tavan and SIRA.index(efor) > SIRA.index(tavan):
        return "deny", f"efor tavanı: {m} için en çok `{tavan}` (istenen `{efor}`). Tavanı yalnız Ozan yükseltir"
    return None


def main():
    d = json.load(sys.stdin)
    k = karar(d)
    if not k:
        return
    neden = f"[Ajan İş Akışı] {k[1]}."
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {k[0].upper()} Agent: {neden}\n")
    except OSError:
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": k[0], "permissionDecisionReason": neden}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
