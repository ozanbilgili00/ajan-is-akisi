#!/usr/bin/env python3
"""ajan_kapisi.py için kalıcı test: python3 ~/.claude/hooks/test_ajan_kapisi.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ajan_kapisi import karar  # noqa: E402

G = "Opus gerekçesi: kriptografi çekirdeği"
V = [  # beklenen, tür, model, efor, istem, alt ajan mı
    ("deny", None, None, None, "", False), ("deny", "general-purpose", None, "medium", "", False), ("deny", "Explore", None, None, "", False),
    ("deny", "claude", None, None, "", False), ("deny", "Plan", None, None, "", False), ("deny", "vercel:ai-architect", None, None, "", False),
    ("deny", "general-purpose", "sonnet", None, "", False), ("deny", "Explore", "haiku", None, "", False),
    (None, "general-purpose", "sonnet", "low", "", False), (None, "general-purpose", "sonnet", "medium", "", False), (None, "Explore", "haiku", "medium", "", False),
    ("deny", "general-purpose", "sonnet", "high", "", False), ("deny", "uygulayici", None, "high", "", False), (None, "uygulayici", None, None, "", False),
    (None, "guvenlik-denetcisi", None, "high", "", False), ("deny", "guvenlik-denetcisi", None, "xhigh", "", False), (None, "guvenlik-denetcisi", "opus", "high", "", False),
    (None, "mekanik", None, None, "", False), (None, "uygulayici-haiku", None, "high", "", False), ("deny", "uygulayici-haiku", None, "max", "", False),
    ("deny", "general-purpose", "opus", "medium", "", False), (None, "general-purpose", "opus", "medium", G, False), ("deny", "general-purpose", "opus", "xhigh", G, False),
    ("deny", "general-purpose", "opus", "medium", "**Opus gerekçesi:** (yalnız Opus alt ajanında) Sonnet neden yetmez.", False), ("deny", "general-purpose", "opus", "medium", "Opus gerekçesi: \n\nAmaç: ödeme modülünü baştan yaz ve test et", False),
    (None, "general-purpose", "opus", "medium", "**Opus gerekçesi:** çok modüllü tasarım parçalanamıyor", False),
    ("ask", "general-purpose", "fable", "high", G, False), ("ask", "uygulayici", "fable", None, "", False),
    (None, "fork", None, None, "", False), (None, "web-fetch", None, None, "", False), (None, "claude-code-guide", None, None, "", False),
    ("deny", "mekanik", None, None, "", True), ("deny", "fork", None, None, "", True), (None, "web-fetch", None, None, "", True),
]
hata = 0
for bek, tur, model, efor, istem, alt in V:
    g = {k: v for k, v in {"subagent_type": tur, "model": model, "effort": efor, "prompt": istem}.items() if v is not None}
    k = karar({"tool_input": g, **({"agent_id": "x"} if alt else {})})
    if (k[0] if k else None) != bek:
        hata += 1
        print("FARK", bek, k, g)
print(f"{len(V)} karar, {hata} farklı")
sys.exit(bool(hata))
