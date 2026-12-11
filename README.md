<div align="right">

🇹🇷 **Türkçe** · [🇬🇧 English](README.en.md)

</div>

<p align="center"><img src="JamDeck.png" width="400" alt="JamDeck"></p>

# JamDeck

**Game jam'ler için hepsi-bir-arada masaüstü yönetim uygulaması** — oyunları
itch.io'dan indirir, sahnede sunar, internet üzerinden telefonlardan oylatır,
sonuçları açıklar ve 48 saatlik geri sayımı mekan ekranına yansıtır. Sunum ve
sayaç çevrimdışı çalışır; oylama, indirme ve güncellemeler internet ister. Her
jam'e göre özelleştirilir.

> **Kısaca:** Bir game jam (veya hackathon) düzenliyorsanız ve tek bir ücretsiz
> Windows programında **jam oylama uygulaması**, **jam sunum aracı**, **itch.io
> teslim indirici** ve büyük ekran / OBS için **48 saatlik geri sayım sayacı**
> istiyorsanız — JamDeck bunu yapar. Seyirci sadece QR okutup telefonundan oy
> verir (hiçbir şey kurmaz); organizatör sabit bir oylama bağlantısı yayınlamak
> için bir kez Tailscale'e ücretsiz giriş yapar.

## ⬇️ İndir

**[Son sürümü indirin →](../../releases/latest)** · güncel sürüm: **v3.0.0**

| Dosya | Ne için |
|---|---|
| [`JamDeck-Setup-v3.0.0.exe`](../../releases/download/v3.0.0/JamDeck-Setup-v3.0.0.exe) | **Önerilen** — klasik kurulum: Başlat menüsü + masaüstü kısayolu, kaldırıcı. Yönetici izni istemez. |
| [`JamDeck-v3.0.0-win64.zip`](../../releases/download/v3.0.0/JamDeck-v3.0.0-win64.zip) | Taşınabilir (portable): bir klasöre açın, `JamDeck.exe` çalıştırın. USB'den bile çalışır. |

- Windows SmartScreen uyarısında: **Daha fazla bilgi → Yine de çalıştır** (uygulama imzasız).
- Setup, kurulumda tek seferlik yönetici onayıyla güvenlik duvarı iznini
  ayarlar — jam günü oylama/sayaç başlatırken izin penceresi çıkmaz.
- Sonrası otomatik: uygulama açılışta yeni sürümü bildirir, **İndir ve kur**
  dersiniz, kendini günceller — ayarlarınız ve oylar korunur (iki dağıtımda da).
  v2.x'ten gelen ayar dosyaları v3.0.0'da olduğu gibi açılır.

**Gereksinimler:** Windows 10/11 (WebView2 — Windows 11'de hazır gelir).

## 🆕 v3.0.0'da neler var

- **Yeni arayüz ("Pusula"):** numaralı program, oy pusulası/mühür dili, Sora +
  Alfa Slab One yazı tipleri (gömülü, çevrimdışı çalışır). Soldaki numaralı menü
  <kbd>Ctrl+B</kbd> ile yalnız ikonlara daralır.
- **Yeni sahne:** dev sıra numarası (“/ 14”), oyun adı, takım ve motor etiketi;
  kapak kırpılmadan çerçevelenir; altta süre ve tek ana düğme. <kbd>←</kbd>/<kbd>→</kbd>
  oyunlar arasında gezer, <kbd>Esc</kbd> çıkar. Ayrı pencere yok: projektör
  dizüstünün ekranını aynalar.
- **Süreyi başlat kapısı:** oyun açılınca süre kendiliğinden başlamaz. Yüklenirken
  “Oyun açılıyor…” görünür (<kbd>Esc</kbd> iptal eder); hazır olunca ortadaki
  **Süreyi başlat**'a basılana kadar oyuna dokunulamaz.
- **Tam ekrana zorlama:** Godot/Unity oyunlarına tam ekran bayrağı verilir,
  gerekirse oyun penceresi kenarlıksız ekrana yayılır. Kurulum › Sunum'daki
  **Oyunları tam ekrana zorla** ile açılıp kapanır; sorun çıkaran oyun için
  oyun kâğıdındaki **Tam ekrana zorlama** ile tek tek kapatılır.
- **Sıra yönetimi:** **Sırayı düzenle** (sürükle-bırak, karıştır, varsayılan
  sıra); hazır olmayan takım için **Atla · sonra sun**; iki sunum arasında
  “Sıradaki” ara kartı ve oylama QR'ı.
- **Platformlar:** Windows exe, web (HTML5/WebGL) oyunlar, Java (.jar) ve LÖVE
  (.love). Linux/Mac/Android yapıları tanınır ve “bu bilgisayarda çalışmaz”
  diye işaretlenir; bunlar için **Başlatıcı seç…** ile başka bir exe ya da
  **Elle sunumu başlat** (takım kendi bilgisayarından sunar, süre ve oylama aynı
  işler). VR yapıları “VR · başlık gerekir” etiketiyle normal başlatılır.
- **Yeni çıkarma hattı:** arşivler önce ayrı bir klasöre açılır, üzerine yazmadan
  taşınır; oyun içeriği hiçbir adımda silinmez. Sorunlu teslimler sebebiyle
  listelenir (exe yok, arşiv açılamadı, web dosyaları eksik, boş, Java/LÖVE
  kurulu değil, desteklenmeyen platform). İndir ekranında hedef klasör yolu,
  jam'e ait olmayan klasörler için **Klasörü aç**.
- **Sahne efektleri** (kar, yıldız, matrix… ya da **Yok**) yalnız sahneye
  yansıyan ekranlarda oynar: sunum sahnesi, QR, ödül töreni, sonuç sahnesi ve
  sayaç. Yönetim ekranlarında görünmez.
- **Oylamayı kapat ve sonuçlandır** oylamayı kapatır; **Oylamayı yeniden aç** ile
  geri açılır. Sonuç ekranında ve törende puan gösterilmez.
- **Telefonda oy makbuzu:** oy gönderen kişi verdiği puanları “Senin pusulan”
  makbuzunda görür, **Puanlarımı değiştir** ile düzeltebilir.
- **Telefondan yönetim:** Oylama ekranındaki **Telefondan yönetim** kartıyla açılan
  (varsayılan kapalı, oylama sunucusu çalışırken) telefon kumandası: sunum, oylama,
  tören ve sayaç. Telefon QR'ı okutunca kendi ekranında 4 haneli bir kod görür;
  organizatör masaüstünde **Bağlanma istekleri** altında aynı kodu görüp **Onayla**r
  (ya da **Reddet**er); onaylanmayan istek 2 dakikada düşer. Yalnız kendi telefonunda
  gördüğün kodu onayla. Masaüstünde sır gösterilmez, bu yüzden QR projektöre yansısa
  da olur. Bağlı cihazlar tek tek **Çıkar**ılabilir. Telefondan erişim için oylama
  bağlantısının internet adresi (Tailscale Funnel) açık olmalı; yoksa bağlantı yalnız
  bu bilgisayarda açılır.
- **Performans:** indirme listesinde küçültülmüş kapaklar; süre kapısı penceresi
  önceden hazırlandığı için oyun başlatma daha hızlı.
- **Fork'tan gelenler:** isim listesiyle giriş, oyun başına ek puan, Tema Uyumu
  çarpanı, telefonda oyun seçici, sayaçta boyut/konum ve arka plan görseli.

Ayrıntılı liste: [sürüm notları](release/notlar-v3.0.0.md) · [Releases](../../releases).

## ✨ Özellikler

| | |
|---|---|
| 📥 **İndir ve hazırla** | itch.io jam arşivini indirir; zip/rar/7z/tar ve iç içe arşivleri açar, oyun adı ve kapağını alır, oyunu platformuna göre sınıflandırır, sorunlu teslimleri sebebiyle **Dikkat isteyen** listesine koyar |
| 🎬 **Sunum** | Numaralı program, düzenlenebilir sıra, ertele/atla, ara kart; süre kapısı, oyun üstü sayaç şeridi, tam ekrana zorlama; süre dolunca oyunu kapatma ya da yalnız uyarı. Web oyunlar kiosk tarayıcıda açılır |
| 🗳️ **İnternet oylaması** | Jüri / Seyirci / Ekip telefondan, **sabit bir public bağlantı/QR** üzerinden oy verir (Tailscale Funnel, ücretsiz; sunucu yerel yük testinde 1000 eşzamanlı bağlantıyı sıfır hatayla kaldırdı). Seyirci hiçbir şey kurmaz; organizatör ilk kullanımda bir kez Tailscale'e giriş yapar. Tam sayı ağırlıklı kategoriler (bir kategori **çarpan** olabilir), grup başına erişim: açık, PIN, tek kullanımlık kod ya da **isim listesi**; **canlı kod panosu**, telefonda oyun seçici ve oy makbuzu, oyun başına **ek puan** |
| 🏆 **Sonuçlar** | Sahneye **yalnız sıralama** yansır: İlk 3 / İlk 5 / Tümü, sondan başa açılan **ödül töreni**, PNG sonuç görseli; puanlar ve grup/kategori kırılımları teknik .xlsx raporunda |
| ⏱️ **Sayaç** | 48 saatlik jam sayacı, 8 stil: Numaratör (varsayılan), Sade, LED, Kayan kart, Terminal, Piksel, Glitch, Can barı. Boyut/konum, arka plan görseli, 3 logo alanı, başlamaya 10 dk kala **her ekrandan otomatik tam ekran**, OBS Browser Source desteği |
| 🎨 **Görünüm** | 19 hazır renk ön ayarı (vurgu + ikincil renk + açık/koyu) ya da kendi vurgu renginiz; vurgu üstündeki yazı rengi okunurluğa göre seçilir; tema telefon oy sayfasına da yansır. 13 sahne efekti ya da hiç |
| 📱 **Telefondan yönetim** | İsteğe bağlı telefon kumandası: sunum, oylama, sonuçlar, sayaç |
| 🌍 **7 dil** | Türkçe, English, Français, Deutsch, Español, Português, 日本語 — uygulama ve telefon oy sayfası |
| 📋 **Teslim kılavuzu** | Katılımcılara gönderilen 1080×1920 teslim afişi: metne tıklayıp değiştirirsin, afiş anında güncellenir |
| 🔄 **Otomatik güncelleme** | Kurulum › Uygulama: yeni sürümü bulur, indirir, kurar; çevrimdışı için **Zip'ten güncelle** |

## 📸 Ekran Görüntüleri

| Sunum: numaralı program | Sırayı düzenle |
|---|---|
| ![Sunum](docs/sunum.png) | ![Sırayı düzenle](docs/sira-duzenle.png) |

| Sahne: süre kapısını bekliyor | Ara kart: “Sıradaki” |
|---|---|
| ![Sahne](docs/sunum-sahne.png) | ![Ara kart](docs/ara-kart.png) |

| İndir ve hazırla | Kurulum ve renkler |
|---|---|
| ![İndir](docs/indir.png) | ![Kurulum](docs/kurulum-temalar.png) |

| Oylama yönetimi | Telefonda oy verme | Oy makbuzu | Canlı kod panosu |
|---|---|---|---|
| ![Oylama](docs/oylama.png) | ![Telefon](docs/telefon-oylama.png) | ![Makbuz](docs/telefon-makbuz.png) | ![Kod panosu](docs/kod-panosu.png) |

| Sayaç (Numaratör) | Sayaç kurulumu |
|---|---|
| ![Sayaç](docs/sayac-sahne.png) | ![Sayaç kurulum](docs/sayac-kurulum.png) |

| Sonuçlar | Ödül töreni |
|---|---|
| ![Sonuçlar](docs/sonuclar.png) | ![Ödül töreni](docs/odul-toreni.png) |

| Telefondan yönetim (bekleyen istek ve bağlı cihaz) |
|---|
| <img src="docs/telefon-yonetim.png" width="420" alt="Telefondan yönetim"> |

Ekran görüntüleri uydurma demo verisiyle `node tools/capture_screens.mjs tr`
komutuyla üretilir.

## 📖 Kullanım Rehberi

Adım adım interaktif rehber: **[JamDeck Guide](JamDeck-Guide.html)**
(indirip tarayıcıda açın — 7 dilde; tüm ekranlar, SSS ve ipuçları içinde).

## ❓ Sık Sorulanlar

**JamDeck nedir?**
Bir game jam'in tüm operasyonel tarafını yürüten ücretsiz Windows masaüstü
uygulaması: itch.io'dan teslimleri indirir, sahnede sunar, internet üzerinden
telefonlardan ağırlıklı oy toplar, sonuçları açıklar ve mekan/yayın ekranına
temalı 48 saatlik geri sayım koyar.

**Kimler için?**
Game jam ve hackathon düzenleyenler, üniversite oyun geliştirme toplulukları ve
etkinlik sunucuları — sayaç, oylama formu ve sunumu ayrı ayrı kurmak yerine tek
araç isteyenler.

**İnternet gerekir mi?**
Sunum ve sayaç tamamen çevrimdışı çalışır. Oylama internet üzerinden (Tailscale
Funnel ile yayınlanan public bağlantı) yürür; teslim indirme ve uygulama
güncellemeleri de internet ister.

**Oylama nasıl çalışır?**
Jüri, seyirci ve ekip telefonlarının tarayıcısından oy verir — seyirci için
uygulama kurmaya gerek yok. Organizatör bir kez Tailscale'e ücretsiz giriş yapar,
böylece uygulama sabit bir public oylama bağlantısı yayınlar; seyirci sadece QR
okutur. Her grup için erişim seçilir: açık, ortak PIN, tek kullanımlık kod ya
da isim listesi (kişi kendi adını yazarak girer). Canlı kod panosunda kullanılan
kod herkeste anında düşer. Sunucu yerel yük testinde 1000 eşzamanlı bağlantıyı sıfır hatayla kaldırır; Funnel'ın gerçek sınırını `tools/funnel_load_test.py` ile kendi kurulumunda ölçebilirsin.

**Uygulama etkinlik ortasında yeniden başlarsa telefonlar QR'ı yeniden okutmalı mı?**
Hayır. Oylama ve kod panosu bağlantıları etkinlik boyunca aynı kalır; uygulama ya
da oylama sunucusu yeniden başlasa da aynı bağlantılar kullanılır. Yeni bağlantı
yalnız **Tüm oyları sıfırla** ile üretilir (yeni etkinlik). Telefondan yönetim
eşleştirmesi ise güvenlik gereği her açılışta yenidir.

**Ağırlıkların hepsi 0 olursa?**
Tüm grupların ağırlığı 0 iken her oyun 0 puan alacağından oylama başlatılamaz;
düğmenin yanında sebebi yazar. Bir grubun ağırlığını artırınca başlar.

**Sonuç ekranında puanlar neden görünmüyor?**
v3.0.0'dan itibaren sahneye yalnız sıralama yansır; puanlar seyirciye
gösterilmez. Puanlar, grup ve kategori kırılımları Sonuçlar ekranındaki
**Teknik dosya (.xlsx)** raporundadır.

**Puanı eşit olan oyunlar?**
Aynı sırayı paylaşır (1, 2, 2, 4 — sonraki sıra atlanır). Eşitlik, Excel'de
gösterilen yuvarlanmış puana göre belirlenir; aynı görünen iki oyun farklı sıra
almaz. Sonuç ekranı, sahne, PNG, Excel ve ödül töreni aynı sırayı gösterir;
törende eşit oyunlar aynı adımda birlikte açıklanır. Organizatörün sonuç ekranında
eşitlik notu çıkar.

**Ek puan nedir?**
Oylama ekranından bir oyuna oylama sonucunun üstüne eklenen puan (100
üzerinden sonuca eklenir, isteğe bağlı not ile). Oy verenler görmez; sıralamaya
ve Excel raporuna yansır.

**Hangi diller var?**
Uygulama ve telefon oy sayfası 7 dilde: Türkçe, İngilizce, Fransızca, Almanca,
İspanyolca, Portekizce ve Japonca. Oy veren kişi dili telefonda kendisi değiştirebilir.

**v2.x'ten geçince ayarlarım ne olur?**
Ayar dosyası, oylar ve kodlar korunur. Yeni tasarımda karşılığı olmayan eski
ayarlar (köşe yuvarlaklığı, parıltı, zemin/yüzey/metin özel renkleri, ad/slogan
boyutu, arka plan görseli) artık Kurulum'da görünmez; dosyada kalırlar, sorun
çıkarmazlar. Kaldırılan sayaç stilleri (Neon, Buz) açılışta
Numaratör'e geçer; diğer stiller korunur.

**Varsayılana dön ve ayar dışa aktarma neyi korur?**
Kurulum'daki **Varsayılana dön** itch.io API anahtarını ve oyun klasörünü korur;
diğer bütün ayarlar varsayılana döner. **Dışa aktar** ile kaydedilen ayar dosyası
paylaşmak içindir: API anahtarı, oyun klasörü, grup PIN'leri ve isim listesindeki
kişiler dosyaya girmez. Böyle bir dosyayı (ya da bunları hâlâ içeren eski bir
dosyayı) içe aktarınca bu bilgisayardaki anahtar, klasör, PIN ve isim listeleri
olduğu gibi kalır.

**Büyük bir jam'i yeniden indirmeden tekrar açabilir miyim?**
Evet. İndir ekranında **İndirilen arşivlerin yedeğini tut** anahtarını açın (varsayılan
kapalı). İndirme bitince, arşivler açılmadan önce her oyun klasörü itch-dl'ın bıraktığı
haliyle oyun klasörünün yanındaki `<oyun klasörü>-yedek` klasörüne kopyalanır; konumu ve
boyutu ekranda görünür. Yedek kaldığı yerden sürer, ikinci çalıştırma yeniden kopyalamaz.
**Yedekten geri yükle**, yedekteki oyunların klasörlerini ham kopyayla değiştirip
arşivleri yeniden açar; internet ve API anahtarı gerekmez. Yedekte olmayan oyunlara,
oylara ve sunum sırasına dokunulmaz. Diskte yer yoksa yedek açık bir hatayla durur ve
arşivler açılmaz (indirilenler yerinde kalır).

**Hesap gerekir mi?**
Seyirci için gerekmez. Organizatör ilk kullanımda ücretsiz bir Tailscale hesabı
oluşturur (tek seferlik giriş) ki JamDeck public oylama bağlantısını yayınlayabilsin.

**Sayaç OBS'te / yayında kullanılabilir mi?**
Evet. 48 saatlik sayacın 8 stili var, OBS Browser Source olarak çalışır ve
başlamaya 10 dk kala her ekranda otomatik tam ekran olur.

**Ücretsiz mi? Açık kaynak mı?**
Tamamen ücretsiz ve **açık kaynaklı** — [GPL-3.0](LICENSE) lisansıyla. Kullanabilir,
inceleyebilir ve değiştirebilirsiniz; türev çalışmalar da aynı lisansla açık kalır.

**Hangi platformlar destekleniyor?**
JamDeck Windows 10/11'de çalışır (WebView2, Windows 11'de hazır gelir). Telefon
oy sayfaları tarayıcısı olan her cihazda çalışır.

**Hangi oyunları başlatabilir?**
Windows exe, web (HTML5/WebGL) oyunlar, Java (.jar; Java kurulu olmalı) ve LÖVE
(.love; LÖVE kurulu olmalı). Yalnız Linux, Mac ya da Android sürümü yüklenmiş
oyunlar tanınır ama bu bilgisayarda çalıştırılmaz: takım kendi bilgisayarından
sunar (**Elle sunumu başlat**), süre ve oylama aynı işler.

## 🔎 Anahtar Kelimeler

Game jam yazılımı · game jam oylama uygulaması · jam sayaç · 48 saat geri sayım
sayacı · jam sunum aracı · itch.io teslim indirici · telefondan internet oylaması
· QR kod oylama · Tailscale Funnel oylama · hackathon yönetim yazılımı · OBS geri
sayım browser source · game jam sonuç / puanlama · Windows game jam düzenleyici aracı.

## 🙏 Katkı

v3.0.0'daki isim listesiyle giriş, ek puan, Tema Uyumu çarpanı, telefonda oyun
seçici ve sayaç ayarları gibi özellikler
[fat1h-ozturk](https://github.com/fat1h-ozturk)'ün fork'undan birleştirildi —
teşekkürler.

## ℹ️

JamDeck **ücretsiz** ve **açık kaynaklı** ([GPL-3.0](LICENSE)) bir uygulamadır.
Sorun bildirimi ve öneriler için [Issues](../../issues) sayfasını kullanabilirsiniz.

Arayüzde gömülü gelen **Sora** ve **Alfa Slab One** yazı tipleri SIL Open Font
License 1.1 ile lisanslıdır ([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

© 2026 tarikyzco
