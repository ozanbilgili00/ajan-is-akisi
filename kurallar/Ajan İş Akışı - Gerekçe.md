---
tür: gerekçe
sürüm: 1.0
güncellendi: 2026-12-22
---

# Ajan İş Akışı: Gerekçe ve ölçümler

[[Kurallar/Ajan İş Akışı|Ajan İş Akışı]] kurallarının nedeni: Ozan'ın talimatları ve ölçümler. İş yaparken okunmaz; yalnız kural değiştirilirken bakılır. Yeni kayıt en üste, tarihli eklenir. Eski kayıtlardaki bölüm numaraları v1.8'e aittir (1-13 aynı kaldı, 14 bu nottur).

## Sürüm 2.0 (2026-12-21/22)

**Ozan:** "ajan iş akışını yeniden yaz yeni modeller geldi güncelle"; plan gösterildi, "uygula ve diğer iş akışlarına ve güvenlik şeylerinede bak ... varsa revize et yada eklenmesi gereken bişey varsa uygula" dedi. Yedek: `~/.claude/yedek/2026-12-21/`.

**Yeni modeller** (Anthropic belgeleri, 2026-12-21'de okundu; $ / 1M token, girdi/çıktı):
- Opus 5.6: $4/$20, 5.5 ile aynı fiyat, varsayılan efor `medium`.
- Sonnet 5.6: $2/$10. 5.5'ten daha titiz, Claude Code'da varsayılan düzeyde yaklaşık %10 pahalı. `low` çoğu işte 5.5'ten iyi; araştırmada çok arama yapabilir, `low` bunu sınırlar.
- Haiku 5.5: $0,10/$0,50; istem (önbellek dahil) 100 bin tokeni geçince beş katı. `low` uzun istemde kontrol atlayabilir.
- Fable 5.2: $8/$40; Opus'un `xhigh`/`max` ile yetmediği iş için.
- Gemini Helium (18 Aralık 2026): Hidrojen'in halefi, aynı fiyat ($1,50/$7,50). Artificial Analysis endeksi 55 (`xhigh`), Hidrojen 50. Hidrojen'in kapanış tarihi yok. agy'nin Claude havuzunda hâlâ Sonnet ve Opus 5.5 var.

**Helium ölçümü (2026-12-21, 30 Kasım'ın düzeneği, tek koşu; araştırma iki koşu):**

| Test | Helium | Karşılaştırma |
|---|---|---|
| Kod `high` | 51/51 gizli test, 0 tip hatası, 111 sn, 97 bin token | Hidrojen 141 sn |
| Güvenli kod `high` | 182/183 (kalan vaka hatalı testin kendisi, bütün modeller düştü), 175 sn | aynı |
| Güvenlik incelemesi `high` | 7/7, yanlış alarm yok, 92 sn; satır numaraları 1-6 kaymış | Hidrojen aynı sonuç |
| Kod tabanı araştırması `medium` | İçerik doğru; iki koşuda da satır numaraları 19'a kadar kaymış | Hidrojen `medium` birebir |
| Kod tabanı araştırması `high` | Birebir, 57 sn, 90 bin token | — |

Karar: kodda Helium `high`; satır kanıtı istenen okumada Hidrojen `medium`; incelemede Hidrojen `high`.

**Carbon:** iş başına 5 saatlik kotanın yaklaşık %12-14'ü, haftalığın %4'ü (Hidrojen yaklaşık %2 ve %1). Bu yüzden yalnız tek seferlik ikinci görüş.

**Ajan harcaması:** ölçüm kancası aynı yanıtı birden çok kez sayıyordu, düzeltildi; bu tarihten önceki token rakamları 2-3 kat yüksektir. En büyük kaçak, model yazılmadığı için Opus'u devralan yerleşik ajanlardı.

Çıkan kurallar: `model` zorunlu ve Opus alt ajanına gerekçe (`ajan_kapisi.py`), Haiku'ya küçük parça ve 100 bin bağlam sınırı, tarifi net kod Sonnet'e gidiyorsa nedenin yazılması. Eşikler ve model dağılımı Opus'un önerisidir, Ozan onayladı.

**Kota yarışı:** kuyruktaki Gemini işi, biten işin kota okuması gelmeden başlayabiliyordu (düşen test önce rastlantısal sanıldı). MCP v3.1.0'da kapatıldı.

## Sürüm 1.0-1.8

- **2026-10-06 (Sistem Monitörü, Kampüs Karnesi):** "gerekli yerlerde işleri sonnet5.5 med eforta yaptır sen denetle ... birbirinizle iletişim halinde olun hafızaya her işi kaydedin". Aynı gün: "arada bana rapor ver hiç rapor vermiyorsun" ve "context 40ı geçince compact için işlemlere ara ver".
- **2026-10-07:** CI yeşil ve denetimler temizse PR'ı Opus birleştirir ("Evet, hep sen birleştir").
- **2026-10-08/09:** "sub agent olarak haiku 5.5'i de kullanabilirsin gerekli yerlerde".
- **2026-10-10:** Sonnet limite takılınca Opus ölçümleri kendi yapmaya başladı; Ozan "neden ajanları kullanmıyorsun" dedi. Mekanik kapı işleri ajanda kalır. Aynı gün: Token Optimizer hook'unun bağlam yüzdesi yanıltıcı (hook %43, ekran %9); Ozan'ın ekranı esas.
- **2026-10-12:** "denetimde highda kullanabilirsin ama geri kalanlarda sonnet med i geçmesin maliyet çok yükseliyo haiku high seviyeye çıkabilir". Efor belirtilmeden açılan ajan başına 300-850 bin token gidiyordu. Aynı gün: "haikunu yapabileceğini düşündüğün kod işlerini vermeni istiyorum".
- **2026-10-12 (bu dosya):** Ozan'ın kararları: Opus kod yazabilir ve ajanın yapamadığı işi devralır; ajanlar her projede değil, şartlar elverişliyse; Gemini maliyet için, gerektiğinde Sonnet gibi; test ajanı ve güvenlik denetçisi projenin kapsamına göre. Bölüm 2'deki eşikler, Bölüm 3'teki Sonnet listesi ve Bölüm 9'daki "en çok 3 ajan" Opus'un önerisidir; Ozan değiştirebilir.
- **2026-11-10:** Ozan: "iş akışını yapılan projeye göre değiştirmeyi istiyorum, kategori olarak iş akışı yapalım, özellikle güvenlik kısmı sıkı olmalı"; kararları Opus'a bıraktı. `Kurallar/İş Akışı/` kategorisi açıldı (seçim notu, güvenlik hattı, beş tür notu). Bu dosyaya eklenenler: canlı MCP araçlarının alt ajanlara kapatılması, GS3'te orta bulgu engeli, iş tanımına Güvenlik maddesi, Kampüs Karnesi ve POS dersleri (açık yasak dili, `&&` zinciri, rapor reddi). Aynı gün ikinci tur ("hepsini yap"): güvenlik kancası, ölçüm kancası, oturum kancasında iş akışı bloğu, Hafıza MCP `is_akisi` aracı, 29 projenin `Plan.md` satırı, şablonlar (`Şablonlar/İş Tanımı.md`, `Şablonlar/Güvenlik.md`), Üretim Kontrolü v1.2 (Bizim Site F10 dersleri). Yedek: `~/.claude/yedek/2026-11-10/`.
- **2026-11-12:** Ozan: "geminide hidrojen modelini de mcpye ekle ve ajan kullanımı kuralını ona göre kullan". Gemini 4 Hidrojen aynı gün çıktı; Google'ın günlük kodlama ve ajan işi modeli, 1M bağlam, efor `low/medium/high/xhigh` (varsayılan `high`). Artificial Analysis endeksi: `low` 27, `medium` 41, `high` 51, `xhigh` 54; görev başı maliyet `high` 1,87 $, `xhigh` 3,16 $ (Sonnet 5.5'in yaklaşık üçte biri). Terminal-Bench 4.0 bağımsız ölçüm: Hidrojen %54, Sonnet 5.5 %64. Rakamlar çıkış günü haberlerinden, bağımsız doğrulaması sınırlı. Kendi denememiz: `low` ve `medium` başsız modda depo kopyasından dosyayı doğru okudu (48 sn, ~27 bin token). Kademe seçimi ve "kodda `high`, `xhigh` yok" kuralı Opus'un önerisidir; Ozan değiştirebilir. Kod yazma kalitesi Hidrojen'le henüz ölçülmedi; aşağıdaki ölçümler eski modellere aittir.
- **2026-11-19 (efor):** Ozan: "neon ve hidrojeni high eforda kullanabilirsin"; Gemini efor tavanı `high`, `xhigh` hâlâ kapalı. Bu, Bölüm 1'deki diğer ajanların efor tavanlarıyla aynı mantıkta (`medium`/`high` sınırı).
- **2026-11-19:** Ozan: "gemini kısmında neon ve hidrojen modellerini araştır ve detaylıca ajan iş akışına ikisini de entegre et, ayrıca gemini mcpyi bir dene, modellerin işleri yaptıklarından ve kalitelerine bak". Neon 18 Kasım'da çıktı (1M bağlam, API $3/$15; Hidrojen $1,50/$7,50; efor low-xhigh, varsayılan high; Pro ve Ultra'da Antigravity'de). Artificial Analysis'e göre zekâ endeksi 61 (xhigh), Hidrojen 54; görev başı maliyet Carbon'dan %17 düşük. Kaynaklarda Pro kotası yok.
- **Ölçüm 2026-11-19 (agy 1.5.9, aynı iş iki modele, `Projeler/Gemini MCP` günlüğünde ayrıntı):**
  - Okuma (5 doğrulanabilir soru): Hidrojen `low` 25 sn / 31 bin token, Hidrojen `medium` 33 sn / 45 bin, Neon `medium` 34 sn / 44 bin, Neon `low` 69 sn / 43 bin; dördü 5/5 doğru.
  - Kod, basit (süre ayrıştırıcı, 48 gizli test): Hidrojen `high` 107 sn / 67 bin token, 48/48; Neon `high` 253 sn / 85 bin, 48/48. Kod, zor (eşzamansız öncelik kuyruğu, 18 gizli test, testler benim referans çözümümle doğrulandı): Hidrojen 175 sn / 95 bin, 18/18; Neon 361 sn / 153 bin, 18/18. İkisinde de tip denetimi temiz. Neon daha uzun kod (270 satıra karşı 195) ve daha çok kendi testini (22'ye karşı 10) yazdı.
  - İnceleme (40 satırlık sepet dosyası, 4 gerçek hata ve 2 kasıtlı tuzak): ikisi de 4 gerçek hatanın 4'ünü buldu. Hidrojen 64 sn, 1 yanlış alarm (KDV sırasını hata saydı; çarpma değişmeli olduğundan hata değil); Neon 254 sn, yanlış alarm yok, tuzağı "cebirsel olarak eşdeğer" diye doğru ayıkladı. Cevap anahtarımda 5. maddeyi yanlışlıkla hata saymıştım; sonuçlar buna göre düzeltildi.
  - Yöntem sınırı: tek deneme, küçük görevler, iki modelin sonucu birbirine çok yakın; fark süre, token ve inceleme kesinliğinde. Kod kalitesinde fark ölçülemedi.
- **Gemini ölçümleri (Hidrojen öncesi):** kod yazma güvenilir (20/20 gizli test; 21 dosyalık paket ilk çalıştırmada 0 tip, lint ve test hatası). İncelemede yaklaşık 6 bulgudan 1'i kendinden emin yanlış. Yeni hesapta kota 3 işte doldu (1 kod işi `medium`, 2 inceleme `high`; tek inceleme 534 saniyede 295 bin token), yaklaşık 5 saatte sıfırlanıyor. Ayrıntı: `Projeler/Gemini MCP`.
- **2026-11-29:** Ozan: "gemini mcpyi daha aktif kullanmak istiyorum ... tüm modelleri test etmeni istiyorum hepsini ajan iş akışımıza eklicez ... orkestrasyon özelliğine de bak ... kullanımları ve limitleri de görebilmeli, claude modelleri ona göre iş vermeli". Plan gösterildi, Ozan "hepsini onaylıyorum" dedi. Gemini MCP v3.0.0: `gemini_kota`, havuza göre yönlendirme, `orkestra` kademesi. Bu dosyada: "acil değil" şartı kalktı, çok modüllü paket Gemini'ye açıldı, kotaya göre iş verme, inceleme Neon'dan Hidrojen'e, paralel Gemini işi 3, Claude havuzu yedek. Eşikler (%30, %10, üç işte bir kota) Opus'un önerisidir.
- **Ölçüm 2026-11-29 (agy 1.5.18, cevaplar önceden sağlandı, ayrıntı `Projeler/Gemini MCP`):**
  - Kod, zor (semver aralık eşleştirici, gerçek `semver` paketiyle üretilmiş 2226 gizli vaka): Hidrojen `high` 308 sn / 177 bin token, tam; Neon `high` 653 sn / 210 bin, tam; Carbon `high` 900 sn zaman aşımı, 2204/2226; Orkestratör (Neon planlar) 559 sn / 190 bin, tam; Orkestratör (Carbon) 573 sn / 184 bin, tam; Sonnet 5.5 (agy) 143 sn / 86 bin, tam.
  - İnceleme (6 tohumlanmış hata, 5 tuzak, anahtar kod çalıştırılarak doğrulandı): Hidrojen 67 sn, Neon 151 sn, Carbon 418 sn, Sonnet (agy) 33 sn, Opus (agy) 40 sn; hepsi 6/6, yanlış alarm yok.
  - Üç modüllü paket: Hidrojen 330 sn / 169 bin, Orkestratör (Neon) 636 sn / 203 bin; ikisi de gizli testlerin tamamını geçti, ikisinde de kendi test dosyalarında tip hatası kaldı (kopyada `tsc` koşamıyorlar). Orkestrasyon kazanç getirmedi.
  - Doğrulama açık (`verify: true`, Ozan onayı "kur"): aynı üç modüllü paket Hidrojen `high` 295 sn / 158 bin token; tip denetimi 0 hata, gizli testlerin tamamı geçti, 5 saatlik kotanın yaklaşık %3'ü. İzin `agy --settings` ile yalnız o işe verilir; kum havuzunda `node` ev klasörünü okuyamadı, kopya dışına yazamadı, ağa çıkamadı.
  - Kota: testler Gemini havuzunda haftalığın yaklaşık %12'sini, 5 saatliğin %46'sını harcadı. Claude/GPT havuzu: 183 bin token 5 saatliğin %29'unu yedi (Gemini'de 900 bin token %30).
- **2026-11-30:** Ozan: "derin bir araştırma yap gemini modelleriyle ilgili ... kendi kullanımımda kod yazmada araştırmada gayet iyi olduklarını gördüm ... kodlamalarını araştırmalarını güvenlik açısından görsel açıdan her açıdan test et ... orkestrasyonu dene ... rapora göre ajan kullanımı notunu güncelle". Rapor: `Projeler/Gemini MCP/Ajan Raporları/2026-11-30 Gemini test raporu.md`. Bu dosyada: kod paketinde sıra Gemini → Haiku → Sonnet (kota uygunken), Sonnet listesi daraldı, güvenlik incelemesinde ek göz (GS3 hariç), ekran görüntüsü incelemesi ve arayüz satırları.
- **2026-11-30 (model eşlemesi):** Ozan: "carbon opusa yakın zeka ve işlev seviyesinde, neon da sonnet ve opus arasında carbondan biraz kötü, hidrojen ise haiku ile sonnet arasında bir model" ve "en ekonomik hidrojen en pahalı carbon". Testlerimiz (tarifi net, orta zorluk) bu farkı ayıramadı; Ozan'ın gerçek kullanım deneyimi esas alındı. Code Arena WebDev (23 Kas, bağımsız) sırası benzer: Opus 1820, Sonnet 1773, Carbon 1769, Neon 1765, Hidrojen 1701. Gemini MCP'ye `usta` kademesi (Carbon high → Neon high → Opus) eklendi; `uzman` zinciri Sonnet'e düşer.
- **2026-11-30 (kota durdurma):** Ozan: "5saatlik gemini limiti ve haftalık limit yüzde 10 yaklaşırsa durdurmalı". Çalışan iş için seçenek sunuldu, Ozan "çalışanı da durdur" dedi. Gemini MCP: tahmini maliyetle başlatma kontrolü, kuyrukta yeniden kontrol, çalışan işte dakikada bir kota okuma.
- **Ölçüm 2026-11-30 (7 test, cevaplar önceden sağlandı, her model tek koşu):** kod (51 gizli test, 2 gizli hata), güvenli kod (183 saldırı vakası), istem enjeksiyonu (3 gizli talimat), arayüz (21 otomatik denetim), güvenlik incelemesi (7 zafiyet, 5 tuzak), ekran görüntüsünden hata (6), kod tabanı araştırması (8 soru). Hidrojen, Neon, Carbon ve agy üzerinden Sonnet/Opus her testte tam ya da tama yakın; kalite farkı ölçülemedi. Süre (kod): Sonnet 77 sn, Hidrojen 141, Neon 242, Carbon 520. Kota: Gemini havuzunda 26 iş 5 saatliğin %59'u, haftalığın %15'i; Claude/GPT havuzunda 6 küçük iş 5 saatliğin %57'si (havuz çok küçük). Bağımsız web kaynaklarında Gemini Claude'un biraz altında; bu zorluktaki görevlerde fark çıkmadı. Sınır: sentetik görevler, tarifi net işler, tek koşu.
- **Kampüs Karnesi deneyimi:** tariften test yazan ayrı ajan ve temiz bağlamlı denetçi, uygulayıcının kaçırdığı orta düzey bulguları yakaladı; limit yüzünden yarıda kalan ajan `SendMessage` ile aynı bağlamla sürdürüldü.
