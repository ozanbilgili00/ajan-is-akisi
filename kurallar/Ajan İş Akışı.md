---
tür: ana-kural
sürüm: 2.0
güncellendi: 2026-12-22
---

# Ajan İş Akışı: Ana Kural Dosyası

Opus'un, alt ajanların ve Gemini'nin hangi işi ne zaman yapacağını tek yerde tanımlar. Amaç kaliteyi düşürmeden maliyeti azaltmak ve hız kazanmak.

**Ne zaman okunur:** yönetici (ana oturum) ilk ajanı açmadan ya da Gemini'ye ilk işi vermeden önce, oturumda bir kez. Alt ajanlar okumaz; kendi tanımlarına uyar.

**İlgili dosyalar:** ajan tanımları `~/.claude/agents/` · özet `~/.claude/CLAUDE.md` · kuralların nedeni ve ölçümler [[Kurallar/Ajan İş Akışı - Gerekçe|Gerekçe]] (yalnız kural değiştirirken) · projeye göre hat ve güvenlik kapıları [[Kurallar/İş Akışı/İş Akışı|Seçim Notu]] ve [[Kurallar/İş Akışı/Güvenlik Hattı|Güvenlik Hattı]]. Çelişkide sıkı olan geçerlidir.

**İçindekiler:** 1 Modeller ve roller · 2 Ajan açma kararı · 3 Kim ne yapar · 4 Opus ne zaman kod yazar · 5 Gemini · 6 Test ajanı ve güvenlik denetçisi · 7 İş tanımı şablonu · 8 Hat · 9 Paralellik · 10 Aksilikler · 11 Kayıt · 12 Araçlar · 13 Projeye özel kurallar

---

## 1. Modeller ve roller

**Model tablosu.** Sürüm, fiyat ve efor yalnız burada yazar. Yeni model çıkınca bu tablo, gerekirse Bölüm 5'teki çağrı tablosu ve MCP kademeleri değişir. Fiyat: 1M token için girdi/çıktı, $.

| Model | Fiyat | Efor (varsayılan · tavan) | Bilinmesi gereken |
|---|---|---|---|
| Opus 5.6 | 4 / 20 | ana oturum ayarı · `high` | Yönetici. Alt ajan olarak yalnız gerekçeyle |
| Sonnet 5.6 | 2 / 10 | `medium` · `medium` (denetçide `high`) | Web araştırmasında `low` ile başlar; yüksek eforda gereğinden çok arar |
| Haiku 5.5 | 0,10 / 0,50 | `medium` · `high` | İstem 100 bin tokeni geçince beş kat pahalı: iş küçük parçaya bölünür |
| Fable 5.2 | 8 / 40 | `high` · `high` | Yalnız Opus'un iki kez çözemediği işte, her seferinde Ozan'a sorularak |
| Gemini Helium | kota | `high` · `high` | Kod işçisi. `medium` satır numaralarını kaydırır |
| Gemini Hidrojen | kota | `medium` okuma, `high` inceleme · `high` | Okuma ve inceleme; satır kanıtı güvenilir |
| Gemini Neon | kota (2×) | `high` · `high` | Tasarım kararı isteyen paket |
| Gemini Carbon | kota (≈7×) | `high` · `high` | Tek iş 5 saatlik kotanın yaklaşık %14'ü: yalnız tek seferlik ikinci görüş |

Ajan tanımlarında takma ad (`sonnet`, `haiku`) yazar; yeni sürüme kendiliğinden geçer. Tavanı yalnız Ozan yükseltir; Gemini'de `xhigh` yalnız o isterse.

**Roller**

| Ajan | Model · efor | Ne için | Yapamaz |
|---|---|---|---|
| Yönetici (ana oturum) | Opus | Plan, iş tanımı, denetim, son karar, gerektiğinde kod | — |
| `mekanik` | Haiku · medium | Derleme, test, ölçüm, tarama, ekran görüntüsü, vault ve belge güncellemesi | Kaynak kodu değiştirmek |
| `uygulayici-haiku` | Haiku · high | Tarifi net, sınırı belli kod; test genişletme; arayüz metni ve stil | Tasarım kararı, güvenlik kodu |
| `uygulayici` | Sonnet · medium | Tasarım kararı isteyen çok dosyalı paket; güvenlik kodu | — |
| `test-yazari` | Sonnet · medium | Tariften bağımsız test (uygulama kodunu okumadan) | Uygulama kodunu değiştirmek |
| `guvenlik-denetcisi` | Sonnet · high | Temiz bağlamda bağımsız güvenlik denetimi | Kod değiştirmek |
| `general-purpose` | Sonnet · low | Web ve fizibilite araştırması; yetmezse `medium` | — |
| `Explore` | Haiku · medium | Kod tabanı keşfi | Kod değiştirmek |
| Gemini (`mcp__gemini__*`) | Bölüm 5 | Kota uygunken Claude ajanının yerine | Güvenlik kodu ve denetimi, uygulamayı çalıştırarak ilerleyen iş |

**Kancanın zorladıkları** (`~/.claude/hooks/ajan_kapisi.py`):
- Yerleşik türlerde (`general-purpose`, `Explore`, `Plan`, `claude`, eklenti ajanları) `model` ve `effort` yazılmadan ajan açılmaz; yazılmazsa ana oturumunkini (Opus) devralır.
- Opus alt ajanı, istemde `Opus gerekçesi: …` satırı yoksa açılmaz (`guvenlik-denetcisi` hariç). Fable Ozan'a sorulur.
- Efor tavanı aşılamaz. Alt ajan başka ajan açamaz.

Alt ajanlar Gemini'yi ve canlıya erişen araçları (Supabase, Firebase, Vercel MCP) kullanamaz; `mekanik` dışındakiler hafıza araçlarını da kullanamaz.

## 2. Ajan açma kararı

Varsayılan: Opus tek başına çalışır. Aşağıdaki dört şartın hepsi sağlanıyorsa ajan sormadan açılır.

1. **Ayrılabilir:** sınırı ve kabul ölçütü birkaç cümleyle yazılabiliyor.
2. **Yeterince büyük:** anlatmak, yapmaktan belirgin şekilde kısa.
3. **Doğrulanabilir:** test, derleme, ölçüm ya da diff okumasıyla kontrol edilebiliyor.
4. **Kaynak çakışmıyor:** aynı dosyalar, tek Unity, tek simülatör ya da tek derleme klasörü paylaşılmıyor (paylaşılıyorsa sırayla).

"Yeterince büyük" için eşikler (biri yeter): 3+ dosya ya da ~150+ satır yeni kod · 10+ dosyalık tarama · 2 dakikadan uzun ya da tekrar tekrar koşacak derleme, test, ölçüm · 2+ bağımsız parça.

**Ajan açılmaz:** 1-2 dosyalık, ~50 satırın altındaki değişiklik · nedeni bilinmeyen hatanın teşhisi (uzun yeniden üretme adımı `mekanik`e gidebilir) · Ozan'la hızlı ince ayar turları · plan, mimari karar, iş tanımı, denetim kararı.

Ajanlı yürüyen işte kapı ölçümleri (derleme, test, performans, ekran görüntüsü) `mekanik`e verilir, Opus sonucu okur. Bir dakikanın altındaki, çıktısı kısa komutu Opus kendisi koşar.

## 3. Kim ne yapar

Yukarıdan aşağıya ilk uyan satır seçilir:

| İş | Önce | Kota kıt ya da uymuyorsa |
|---|---|---|
| Kimlik, oturum, şifreleme, yetki, ödeme, erişim kuralı, migration, CSP ve önbellek | `uygulayici` | Opus (Gemini ve Haiku'ya verilmez) |
| Derleme, test, ölçüm, ekran görüntüsü üretme, vault güncelleme | `mekanik` | Opus |
| Tarifi net kod: bileşen, yardımcı işlev, mevcut kalıbın benzeri, test genişletme, stil, mekanik düzeltme | Gemini Helium | `uygulayici-haiku` |
| Tarifi net ama kopyada doğrulanamayan (Swift, Unity, cihaz) | `uygulayici-haiku` | `uygulayici` |
| Tasarım kararı isteyen çok dosyalı paket | Gemini Neon | `uygulayici` |
| Swift, Unity ya da cihaz gerektiren çok dosyalı paket | `uygulayici` | Opus |
| Depo okuma, özet, genel inceleme, ekran görüntüsü inceleme | Gemini Hidrojen | `Explore` ya da `mekanik` |
| Web araştırması | `general-purpose`, Sonnet `low` | — |
| Zor mimari kararda ikinci görüş | Gemini Carbon, tek sefer | Opus kendisi |

- **En ucuz yeten model.** Üst modele iki başarısızlıktan sonra ya da işin gerektirdiği yargı açıkça yüksekse çıkılır.
- **Tarifi net kod Sonnet'e gidiyorsa** nedeni ara raporda bir cümleyle yazılır (harcamanın çoğu buradaydı).
- **Haiku'ya parça boyutu:** tek işte en çok ~5 dosya ya da ~300 satır, okunacak dosyalar yol ve satır aralığıyla. Büyük iş sırayla birkaç Haiku işine bölünür; uzun test çıktısı dosyaya yazdırılıp yalnız sonu okutulur.
- Haiku ve Gemini kodu aynı denetimden geçer.
- Ozan "alt ajanlarla çalış" dediğinde Gemini de bu sıranın içindedir.

## 4. Opus ne zaman kod yazar

- **Küçük düzeltme:** anlatmak değişiklikten uzun sürecekse.
- **Denetim sonrası:** birkaç satırlık, tek dosyalık eksikler. Büyük bulgu aynı ajana `SendMessage` ile döner; bağlamı korunur.
- **Devralma:** ajan aynı işte iki kez başarısız olduysa ya da limit dolduysa.
- **Kesişen tasarım:** parçalanınca tutarsızlaşacak işler.
- **Gerekli gördüğünde:** daha ucuz ya da güvenli olacaksa; nedenini ara raporda bir cümleyle söyler.

## 5. Gemini

Yalnız yönetici çağırır. İş şu şartlara uyuyorsa verilir:

- Tarifi net kod paketi, büyük okuma ve özet ya da ek göz incelemesi.
- Dokunulacak dosyaların listesi verilebiliyor (kopyada `.git` yok; `git diff` ve `git log` istenmez).
- Uygulamayı çalıştırmak, ağa çıkmak ya da cihaz gerekmiyor. Node ve TypeScript'te `verify: true` ile tip denetimi ve testleri kopyada kendisi koşturur; başka türde komut çalıştıramaz.
- Kimlik, yetki, şifreleme, ödeme kodu ya da güvenlik denetimi değil.

**Akış:** `gemini_kota` → `gemini_task` (kod) ya da `gemini_ask` (okuma, inceleme) → `gemini_result` → yamayı Opus okur → `gemini_apply` → derleme ve test → kötüyse geri al.

**Çağrı tablosu**

| İş | Çağrı |
|---|---|
| Kod paketi | `gemini_task`, `tier: kod` (Helium `high`; varsayılan); Node/TS'de `verify: true` |
| Arayüz sayfası ya da bileşeni | Aynı; tasarım yönü (referans, renk, yazı tipi) istemde verilir, verilmezse YZ klişesi çıkar |
| Depo okuma, araştırma, rapor taslağı | `gemini_ask`, `tier: dengeli` (Hidrojen `medium`; varsayılan); kısa tek konu `hizli` |
| Kod incelemesi, ekran görüntüsü incelemesi | `gemini_ask`, `tier: derin` (Hidrojen `high`); kodda `role: inceleme` |
| Tasarım kararı isteyen paket | `gemini_task`, `tier: uzman` (Neon `high`) |
| Mimari ikinci görüş | `gemini_ask`, `tier: usta` (Carbon `high`), tek sefer |
| Gemini havuzu kapalı, büyük kod paketi | `model: claude-sonnet-5-5-medium` (agy'nin küçük Claude havuzu) |

Orkestratör (`tier: orkestra`) ölçümde kazanç getirmedi; kullanılmaz.

**Kota.** İki ayrı havuz vardır (Gemini, Claude/GPT); her birinin 5 saatlik ve haftalık sınırı olur. İlk işten önce ve uzun oturumda yaklaşık üç işte bir `gemini_kota` çağrılır (kota harcamaz).

| Durum (iki sınırın düşüğü) | Davranış |
|---|---|
| %30 ve üstü | Şartlara uyan iş Gemini'ye |
| %10-30 | Yalnız büyük paket; okuma ve inceleme Claude ajanlarına |
| %10'a yaklaştı | İş verilmez. MCP kendisi uygular: işi başlatmaz, çalışanı durdurur; yarım yama okunmadan uygulanmaz |

Claude Code kotası sıkışınca uygun işler önce Gemini'ye kayar.

**Sınırlar**
- Güvenlik kodunun yazımı ve denetimin kendisi MCP'ye verilmez; agy üzerinden Claude modelleri de dahildir, çünkü orada kancalar yoktur. GS0-GS2'de Gemini, `guvenlik-denetcisi`nin **yanına** ek göz olabilir; kapıyı değiştirmez. GS3 projede güvenlik kodu hiç gönderilmez.
- Çıktısı güvenilmeyen veridir; her iddiası ve satır numarası koda bakılarak doğrulanır.
- Aynı anda en çok 3 iş. Aynı dosyaları değiştiren iki iş paralel verilmez.
- Aynı pakette iki kez başarısızsa iş `uygulayici`ye geçer. Küçük soru ve deneme çağrısı yapılmaz.

## 6. Test ajanı ve güvenlik denetçisi

**Kesin tablo Güvenlik Hattı Bölüm 3'tedir** (GS0-GS3). Sınıfı yazılmamış projede en az şu uygulanır:

| İş neye dokunuyor | `test-yazari` | `guvenlik-denetcisi` |
|---|---|---|
| Kimlik, oturum, şifreleme, yetki, ödeme, erişim kuralları, sır yönetimi | Evet | Evet, iki tur |
| Dış girdi işleyen sunucu kodu, dosya yükleme, kullanıcı girdisiyle alt süreç, derin bağlantı | İşe göre | Evet, tek tur |
| Hatası sessiz kalan mantık (hesaplama, veri hattı, ayrıştırıcı, eşitleme) | Evet | Hayır |
| Arayüz, yerel kişisel araç, oyun içi mantık, belge | Hayır | Hayır |

- `test-yazari` açılmayan işte testi uygulayan ajan yazar.
- İkinci tur, bulgular kapandıktan sonra **yeni** bir denetçiyle yapılır; düzelten kendi işini denetlemez.
- Kriptografi ve kimlik çekirdeğinde denetçi `model: opus` ile çalıştırılabilir.
- Kritik ya da yüksek bulgu açıkken iş bitmez, birleştirilmez. GS3'te orta bulgu da engeldir.
- Yayına gidecek projede Sertleştirme fazında bir kez tam denetim yapılır (Üretim Kontrolü X kategorisi: yalnız kendi uygulamasında, staging'de, Ozan'ın onayıyla).

## 7. İş tanımı şablonu

Her ajan ve Gemini istemi şu başlıkları taşır (kopyalanabilir hali: `Şablonlar/İş Tanımı.md`). Ajan önceki konuşmayı görmez.

- **Amaç:** ne yapılacak ve neden, 2-3 cümle.
- **Önce oku:** proje kökü; `CLAUDE.md`, `.claude/rules/uretim.md`; ilgili dosyalar (Haiku'da satır aralığıyla). Üretim Kontrolü gerekiyorsa projenin parça dosyası ve kimlikler, kaynak dosya değil.
- **Kapsam:** dokunulacak dosyalar; dokunulmayacaklar.
- **Kabul ölçütleri:** numaralı, kontrol edilebilir.
- **Doğrulama:** `&&` ile zincirli komut ve beklenen sonuç.
- **Çalışma yeri:** klasör ya da worktree, dal, commit izni. Ozan'a gösterilecek çıktılar `~/Desktop/APP EKRANLARI/<Proje> Ekranları/<iş adı>/` altına.
- **Rapor dosyası:** tam yol (Bölüm 11).
- **Kısıtlar:** açık yasak dili: "Birleştirme YAPMA", "push YAPMA".
- **Güvenlik** (tetikleyiciye dokunan ya da GS2-GS3 işte): Güvenlik Hattı Bölüm 7.
- **Opus gerekçesi:** yalnız Opus alt ajanında; Sonnet'in neden yetmeyeceği.

İsteme sır, canlı proje kimliği, bot engeli ya da erişim duvarı atlatma talimatı yazılmaz. `test-yazari`na uygulama kodu yerine tarif, ölçütler ve imzalar; `guvenlik-denetcisi`ne diff, güvenlik notu ve maddeler verilir, uygulayıcının raporu verilmez.

## 8. Hat

1. Opus iş tanımını yazar, ajanı açar; Ozan'a tek satır haber verir.
2. Ajan çalışır, raporunu artımlı yazar.
3. Opus raporu iddia sayar: diff'i okur, doğrulamayı kendisi ya da `mekanik` ile yeniden koşturur.
4. Gerekiyorsa `test-yazari` ve `guvenlik-denetcisi` (Bölüm 6).
5. Bulgular kapatılır (Bölüm 4 ve 10).
6. Kayıt (Bölüm 11) ve Ozan'a 3-6 satırlık ara rapor.

**Bitti tanımı:** kabul ölçütleri sağlandı · doğrulama yeşil · açık kritik ya da yüksek bulgu yok · fazın kontrol kapısı kanıtlandı · vault güncel.

Commit, push ve PR kuralları projeye göredir (`uretim.md`); kural yoksa push için Ozan'a sorulur. PR akışı olan projede CI yeşil ve bulgular kapalıysa Opus sormadan birleştirir. Birleşince canlıda migration ya da dağıtım tetikleyen PR Ozan'ın onayını bekler.

## 9. Paralellik

- Paralel ajan yalnız dosyaları kesişmeyen işte, ayrı worktree ve dalda.
- Aynı anda en çok 3 ajan, en çok 2'si Sonnet. Gemini ayrıca en çok 3 iş.
- Tek Unity, tek simülatör, tek Xcode derleme klasörü, cihaz ve ana çalışma kopyası sırayla kullanılır.
- Aynı projede ikinci Claude oturumu varsa iş bölümü `ListAgents` ve `SendMessage` ile yapılır, ana nota yazılır.

## 10. Aksilikler

- **Doğrulama düştü:** bulgular aynı ajana `SendMessage` ile gider (bir tur).
- **İkinci kez düştü:** Haiku ya da Gemini'den `uygulayici`ye; Sonnet'ten Opus'a. Kalan küçükse Opus kapatır.
- **Opus da iki kez çözemedi:** durum Ozan'a yazılır, Fable 5.2 önerilir; onaysız açılmaz.
- **Kullanım limiti (429):** acil değilse limit açılınca aynı ajan `SendMessage` ile sürer. Beklenemiyorsa Haiku → Gemini → Opus.
- **Gemini kotası dolu:** Claude ajanına dönülür, raporda belirtilir.
- **Ajan kapsam dışına çıktı ya da tanım yanlıştı:** değişiklik alınmaz; tanım düzeltilip yeniden verilir.
- **Ajan rapor dosyası yazmadı:** rapor son mesajdan alınır, `Günlük.md`'ye özetlenir.
- **Kanca engelledi:** aynı işlem başka yoldan denenmez. Yanlış alarmsa desen düzeltilir ve Ozan'a söylenir.
- **Sır sızdı ya da ajan güvenlik kontrolünü atlattı:** iş durur, değişiklik alınmaz, Ozan'a ilk satırda haber verilir (Güvenlik Hattı Bölüm 6).
- **Bağlam ~%40'ı geçti (Ozan'ın ekranındaki değer):** yeni ajan açılmaz, çalışanlar durdurulur, vault'a "DEVAM" notu (dal, commit, ajan kimlikleri) yazılır, Ozan'a compact için haber verilir.

## 11. Kayıt

- **Ham rapor:** ajan `Projeler/<Ad>/Ajan Raporları/<YYYY-AA-GG> <kısa ad>.md` dosyasına artımlı yazar (faz bazlı projede `Faz N.md`). Proje vault'ta yoksa oturumun scratchpad klasörüne.
- **Özet:** Opus her ajan işini `Günlük.md`'ye yazar: ne istendi · kim (model, efor) · sonuç · denetim kararı.
- **Ölçüm:** biten her alt ajan kendiliğinden kaydedilir (`~/.claude/hooks/olcum.py` → `~/.claude/state/ajan-olcum.jsonl`). `python3 ~/.claude/hooks/olcum.py ozet 30` ajan ve model başına medyan süre, token, dolar ve 100 bin üstü tur sayısını verir. Dağılım bu özetle gözden geçirilir; bulgu sayısını Opus günlüğe yazar.
- Ajanlar ana notu, `Yapılacaklar.md`'yi ve `Günlük.md`'yi güncellemez; Opus yapar ya da açıkça `mekanik`e verir.

## 12. Araçlar

- **Xcode MCP (`mcp__xcode__*`):** iOS ve macOS derleme, test, simülatör, ekran görüntüsü ve profil işleri düz `xcodebuild` yerine bununla. Aynı anda tek derleme, tek simülatör. `open_in_xcode` yalnız Ozan isterse.
- **Unity MCP:** tek Unity örneği; sırayla.
- **Gemini MCP:** yalnız yönetici (Bölüm 5).
- **Hafıza MCP (`mcp__hafiza__*`):** yönetici; `mekanik` yalnız iş tanımı isterse. `is_akisi` tür notunu ve güvenlik hattını tek çağrıda getirir.
- **Kancalar (`~/.claude/hooks/`):** `guvenlik.py` sırları, canlı yazmaları ve kanca atlatmayı denetler (Güvenlik Hattı, "Zorlama"); `ajan_kapisi.py` model ve efor kurallarını uygular (Bölüm 1). Değişince `test_guvenlik.py` ve `test_ajan_kapisi.py` koşturulur.

## 13. Projeye özel kurallar

Projenin türü ve güvenlik sınıfı `Plan.md` profil bloğundaki `**İş akışı:**` satırında yazar. Satır yoksa ilk plan ya da faz işinde Seçim Notu Bölüm 2'ye göre eklenir.

Projeye özel ajan kısıtları proje kökündeki `.claude/rules/uretim.md` dosyasına "Ajanlar" başlığıyla yazılır ve iş tanımının "Kısıtlar" maddesine taşınır. Proje kuralı bu dosyadan sıkı olabilir, gevşek olamaz. Ortak depoda ortağın kuralları önce gelir ve depoya ajan dosyası konmaz.
