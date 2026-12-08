# Product

<!-- impeccable:product-schema 1 -->

> Not: Bu kayıt Tarık ile canlı bir görüşme yapılmadan, depo kanıtından (README, `frontend/index.html`,
> `backend/voter_page.py`, `backend/countdown_page.py`, `backend/overlay.py`, testler) ve görev
> brifinden çıkarıldı. **[çıkarım]** etiketli maddeler onay bekler.

## Platform

web

(Windows masaüstü uygulaması; arayüz pywebview + WebView2 içinde çalışan HTML/CSS/JS. Telefon oy
sayfası ve OBS geri sayım sayfası, uygulamanın yerel HTTP sunucusundan servis edilen düz web
sayfalarıdır. Yerel tasarım dili yok; hepsi web.)

## Users

- **Düzenleyici (birincil):** bir game jam'i ya da hackathon'u yöneten kişi ya da küçük ekip. Jam
  günü dizüstü bilgisayarı projektöre/sahne ekranına bağlıdır; aynı makineden hem kendi yönetim
  işlerini yapar hem seyircinin göreceği ekranı açar. Tek kişi, yoğun ve gergin bir günde, çoğu
  zaman ayakta ve konuşurken kullanır. **[çıkarım]** Teknik ama tasarımcı değil; jam'in kendi
  kimliğini (logo, renk) sahnede görmek ister.
- **Jüri:** genelde 3–10 kişi; PIN, tek kullanımlık kod ya da isimle giriş yapıp her oyuna
  kategori başına puan verir.
- **Seyirci:** salondaki ya da yayındaki onlarca–yüzlerce kişi; sahnedeki QR'ı okutur, hiçbir şey
  kurmadan telefon tarayıcısından oy verir. İlk kez görür, sabrı yoktur.
- **Ekip (katılımcılar):** jam'e oyun gönderen takımlar; kod/isimle girip diğer oyunlara oy verir.
- **Yayın izleyicisi:** OBS tarayıcı kaynağı üzerinden geri sayımı ve sonuçları yayında görür.

## Product Purpose

Bir game jam'in operasyon tarafının tamamını tek bir Windows programında yürütmek: itch.io jam
gönderilerini indirip açmak ve düzenlemek, oyunları sahnede sırayla başlatıp süreli sunmak,
telefonlardan ağırlıklı ve erişim kontrollü oy toplamak, sonuçları ve ödül törenini sahnede
açıklamak, mekân ekranında ve yayında 48 saatlik geri sayımı göstermek.

Başarı: düzenleyici jam günü başka bir araca (tablo, Google Form, ayrı sayaç sitesi) geçmez;
seyirci QR'dan 10 saniyede oy verir; sonuç açıklaması salonda bir "an" olur ve hata çıkmaz.

## Positioning

Game jam'in sahne akışını (oyun başlat → oy → açıkla) tek bir masaüstü programında, çevrimdışı
çalışan sunum ve sayaçla birlikte veren, jam'in kendi markasını her yüzeye taşıyan ücretsiz araç.
Oylama telefondan, kurulum gerektirmeden, sahnedeki oyunla canlı eşleşerek ilerler (sahnede yeni
oyun başlayınca telefonda otomatik belirir).

## Operating Context

- **Mekân:** karartılmış ya da yarı aydınlık salon/amfi, projektör ya da büyük TV. Projektörler
  kontrastı ezer, ince çizgileri ve koyu gri tonları yutar; arka sıradan okunabilirlik esastır.
- **Düzenleyicinin ekranı:** aynı dizüstü (1366×768'den 1920×1080'e). Çoğu yüzey ikinci ekrana
  tam ekran yansıtılır; yönetim ekranları ise düzenleyicinin kendi ekranında kalır. **[çıkarım]**
- **Seyircinin telefonu:** 360–430 px genişlik, çoğu zaman düşük parlaklık, salon karanlık, tek el,
  mobil veri ya da kalabalık Wi-Fi. Sayfa 2 sn'de bir sunucuyu yoklar.
- **Yayın:** OBS "Browser Source"; geri sayımın saydam arka planlı varyantı yayın overlay'idir.
- **Oyun üstü sayaç (overlay):** oyun tam ekran çalışırken köşede duran küçük tk penceresi; kalan
  sunum süresini gösterir.
- **Ritüel:** jam sonu sunum oturumu — her takım sırayla sahnede; oylar toplanır; düzenleyici
  "Sonuçlandır" der; tören 5.'den 1.'ye adım adım açıklanır, konfeti, alkış.

## Yüzeyler ve modları

| Yüzey | Nerede görülür | Mod |
|---|---|---|
| Kurulum (tema, renkler, marka, efekt, dil, güncelleme) | Düzenleyicinin ekranı | Operate |
| İndir + Hazırla (itch.io URL, API anahtarı, ilerleme, konsol) | Düzenleyicinin ekranı | Operate |
| Sunum (oyun listesi + seçili oyun + Başlat + süre) | Sahneye yansır, düzenleyici kullanır | Operate (sahnede okunur) |
| Oylama yönetimi (kategoriler, gruplar/erişim, sunucu/linkler, katılım, ek puan) | Düzenleyicinin ekranı | Operate |
| QR ekranı / kod panosu | Sahneye yansır | Experience-yakın gösterim; tek iş: okut |
| Sonuçlar (İlk 3/5/Tümü, PNG, xlsx) | Düzenleyici + sahne | Operate kabuğu, sahne görseli |
| Ödül töreni (adım adım açıklama) | Sahne, tam ekran | Experience |
| Geri sayım ayarları | Düzenleyicinin ekranı | Operate |
| Geri sayım sahnesi + OBS sayfası | Mekân ekranı, yayın | Experience (uzaktan okunur) |
| Kılavuz (teslim kuralları + 1080×1920 poster) | Katılımcılara paylaşılır | Read |
| Telefon oy sayfası (kapı: kod/PIN/isim; oylama; bekleme; kapalı; dolu) | Seyircinin telefonu | Operate (tek seferlik, ilk kez kullanan) |
| Oyun üstü sayaç (tk overlay) | Oyunun üstünde, sahnede | Operate (bir bakışta) |

## Capabilities and Constraints

- **Tema her yüzeye yansır:** düzenleyicinin seçtiği preset (bugün ~20: Studio, Frostbite, Ayaz,
  Ember, Synthwave, Forest, Royal, Mono, Ocean, Sunset, Cyber, Aurora, Blood Moon, Midnight,
  Studio Light, Daylight, Paper, Mint, Candy…) ya da özel renkleri (accent, accent-2, bg, yüzey,
  metin), köşe yarıçapı ve parıltı; masaüstü arayüze, telefon oy sayfasına, QR/kod panosuna, sonuç
  PNG'sine, tören ekranına ve geri sayım sayfasına taşınır. Tasarım herhangi bir vurgu rengiyle
  (açık sarıdan koyu mora) çalışmak zorundadır.
- **Açık ve koyu mod:** preset'ler moda göre işaretli; her yüzey ikisinde de okunur olmalı.
- **Logo:** jam'in logosu (PNG, şeffaf önerilir) yüklenmezse yer tutucu gösterilir; geri sayımda
  sol/orta/sağ 3 logo yuvası var. JamDeck'in kendi markası (piksel sandık-maskot + "JamDeck" piksel
  yazı, mor) aracın kimliğidir; jam'in kimliğinin önüne geçmez. **[çıkarım]**
- **Arka plan efektleri:** 14 canlı canvas efekti (kar, yağmur, yıldız alanı, parçacık ağı,
  küreler, matrix, aurora, konfeti, ateş böcekleri, gradyan, lowpoly, baloncuk, dalga, yok) +
  yoğunluk; arka plan görseli yüklenebilir.
- **Diller:** tr, en, fr, de, es, pt, ja — anında geçiş. Almanca/Fransızca etiketler Türkçeden
  %30–50 uzun olabilir; Japonca farklı satır kırılımı ister.
- **Çevrimdışı:** harici font, CDN, ağ isteği yok. Fontlar ya sistem fontu ya da uygulamaya
  gömülü/yerel dosya. Sunum ve sayaç internetsiz çalışır; oylama, indirme ve güncelleme internet
  kullanır (Tailscale Funnel ile sabit herkese açık link).
- **Çalışma zamanı:** WebView2 (Chromium) — modern CSS (color-mix, container queries, :has)
  kullanılabilir. Telefon sayfası eski Android/iOS tarayıcılarında da açılmalı.
- **Oylama işlevleri:** kategoriler (aç/kapa, ad, ağırlık, "son çarpan"), ölçek 5 ya da 10; gruplar
  Jüri/Seyirci/Ekip (aç/kapa, ağırlık, erişim: Açık/PIN/Kodlar/İsim, limit, kod adedi); kod panosu
  (kullanılan kodlar canlı düşer); katılım sayıları (skorlar sonuçlandırılana kadar gizli); ek puan
  (admin); Sonuçlandır / Sıfırla; 1000 eşzamanlı kişi yük testi; canlı yük göstergesi.
- **Sonuç işlevleri:** İlk 3 / İlk 5 / Tümü; grup başına ortalama çubukları; PNG poster; .xlsx
  teknik dosya; tam ekran; tören (sıralı açıklama).
- **Geri sayım:** başlangıç zamanı + süre (48 sa); 8+ stil (Neon, Minimal, LED, Flip, Terminal,
  Pixel, Glitch, HP-Bar…); başlamaya 10 dk kala her ekrandan otomatik tam ekran; OBS tarayıcı
  kaynağı, LAN paylaşımı opsiyonel.
- **Sunum:** oyun listesi (ara), kapak (4:3, kırpmadan), takım adı, motor/web etiketi, bozuk
  işareti, Sunumu Başlat, EXE değiştir (1/3), düzenle, süre (dk); süre dolunca oyunu kapatır.

## Brand Commitments

- Ürün adı: **JamDeck**. Maskot: mor piksel oy sandığı, içinden kalpli oy pusulası çıkıyor
  (`JamDeck.png`, `tasarim/assets/JamDeck maskot.png`). **[çıkarım]** Maskot korunur; arayüzün
  geri kalanının piksel-sanat olması gerekmez.
- Düzenleyicinin teması/vurgu rengi/logosu ürünün en sevilen özelliği; yeniden tasarım bunu
  daraltamaz (önceki tasarım brifi, `tasarim/design-prompt.md`).
- Kullanıcı (Tarık) mevcut görünümü "çok AI işi gibi" buluyor; eski görünüm anti-referanstır
  (`tasarim/yeniden/anti-referans.md`).

## Evidence on Hand

- Ekran görüntüleri: `docs/*.png` (v2 dönemi), `tests/_cer_*.png` (tören).
- Maskot ve logo: `JamDeck.png`, `JamDeck.ico`.
- Gerçek jam örneği: "Ayaz" preset'i AyazJam görsellerinden ölçülmüş (buz mavisi). **[çıkarım:
  Tarık'ın kendi jam'i]**
- Yok: gerçek kullanıcı yorumu, kullanım istatistiği, müşteri listesi. Maketlerdeki oyun/takım
  adları ve oy sayıları uydurma örnek veridir.

## Product Principles

1. **Sahne önce gelir.** Seyircinin gördüğü her yüzey arka sıradan, projektörde, karanlık salonda
   okunur olmalı; süs okunabilirliği asla yemez.
2. **Jam'in kimliği, aracın değil.** Düzenleyicinin rengi ve logosu sahnenin sahibidir; JamDeck
   kendi imzasını kenarda tutar.
3. **Gergin günde sıfır sürpriz.** Yönetim ekranları durumu (sunucu açık mı, kaç oy geldi, sonuçlar
   gizli mi) bir bakışta söyler; geri alınamaz işlemler ayrık ve açıkça işaretli.
4. **Telefon on saniyede oy verir.** Kurulum yok, okuma yok, tek elle, karanlıkta.
5. **Her şey çevrimdışı ve her dilde ayakta kalır.**

## Accessibility & Inclusion

- Projektör ve karanlık salon için yüksek kontrast: gövde metni ≥4.5:1, sahne metni çok daha
  yüksek hedeflenir; herhangi bir düzenleyici vurgu rengi üstünde metin rengi otomatik
  türetilmeli (`--accent-ink`).
- Telefon dokunma hedefleri ≥44 px; puan seçimi yalnız renge dayanmaz (sayı + dolu/boş).
- Grup renkleri (Jüri/Seyirci/Ekip) yalnız renkle ayrışmaz; etiket/harf taşır.
- `prefers-reduced-motion`: konfeti/efektler kısılır.
