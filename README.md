<div align="right">

🇹🇷 **Türkçe** · [🇬🇧 English](README.en.md)

</div>

<p align="center"><img src="JamDeck.png" width="240" alt="JamDeck"></p>

# JamDeck

**Game jam'inizi tek dizüstünden yönetin.** JamDeck teslimleri itch.io'dan indirir,
oyunları sahnede sırayla açar, seyirciden ve jüriden telefonla oy toplar,
kazananları törenle açıklar ve jam sayacını mekan ekranına ya da yayına koyar.
Ücretsiz, açık kaynak, Windows için.

**[⬇️ JamDeck'i indirin](https://github.com/tarikyzco/JamDeck/releases/latest)** · [Rehber](JamDeck-Guide.html)

Bu uygulamayı **ACM Gazi** ve **Ayazjam** ekibi geliştirmiştir.

<p align="center"><img src="docs/tanitim.gif" width="820" alt="JamDeck beş adımda: itch.io'dan indirme, sahnede sunum, telefondan oylama, ödül töreni ve jam sayacı"></p>

> **[v3.5.0](https://github.com/tarikyzco/JamDeck/releases/tag/v3.5.0)** · Kurulum dosyası dört kat küçüldü (100 MB → 24 MB) ve telefondan oy verme, salon Wi-Fi'sindeki kısa bağlantı kopmalarında beklemeden kendini toparlıyor.

## ⬇️ İndir

**[Son sürümü indirin →](https://github.com/tarikyzco/JamDeck/releases/latest)** · güncel sürüm: **v3.5.0**

| Dosya | Ne için |
|---|---|
| [`JamDeck-Setup-v3.5.0.exe`](https://github.com/tarikyzco/JamDeck/releases/download/v3.5.0/JamDeck-Setup-v3.5.0.exe) | **Önerilen.** Klasik kurulum: Başlat menüsü ve masaüstü kısayolu, kaldırıcı. |
| [`JamDeck-v3.5.0-win64.zip`](https://github.com/tarikyzco/JamDeck/releases/download/v3.5.0/JamDeck-v3.5.0-win64.zip) | Taşınabilir: bir klasöre açın, `JamDeck.exe` çalıştırın. |

- **Gereksinim:** Windows 10/11 (WebView2; Windows 11'de hazır gelir).
- Uygulama imzasız olduğu için Windows SmartScreen uyarı verir: **Daha fazla bilgi → Yine de çalıştır**.
- Kurulum, tek seferlik yönetici onayıyla güvenlik duvarı iznini ayarlar; jam günü izin penceresi çıkmaz.
- Mevcut kullanıcılar uygulamanın içinden güncellenir (**Kurulum › Uygulama → Güncellemeleri denetle**). Ayarlar, oylar ve kodlar korunur; v2.x ayar dosyaları olduğu gibi açılır.

## Bir jam günü JamDeck ile

1. **Kurulum.** Jam adını, logosunu ve rengini seçin. Sağdaki önizleme sahnenin nasıl görüneceğini, seçtiğiniz sahne efektiyle birlikte canlı gösterir.
2. **İndir.** itch.io jam adresini verin. JamDeck teslimleri indirir, arşivleri açar, her oyunun adını, kapağını ve platformunu çıkarır. Açılamayan ya da çalıştırılamayacak teslimleri sebebiyle ayrı listeler.
3. **Sunum.** Oyunlar numaralı bir programda sıralanır. Sahneye geçince önce jam logonuzla bir açılış kartı görünür; **Sunumları başlat** dediğinizde ilk oyun gelir. Her oyun için süre, siz **Süreyi başlat**'a basınca işler.
4. **Oylama.** Seyirci ve jüri QR'ı okutup telefonundan oy verir; uygulama kurmaz. Sahneye çıkan oyun telefonlarda kendiliğinden açılır.
5. **Sonuçlar.** Sıralama sahneye yansır, ödül töreni sondan başa adım adım açıklar. Puanlar seyirciye gösterilmez; ayrıntılı döküm Excel raporundadır.
6. **Sayaç.** Jam süresince geri sayım ayrı bir pencerede, ikinci ekranda ya da OBS'te çalışır.

## 📱 Telefondan yönetim

Organizatör genelde sahnededir, dizüstü ise masada. v3.0.0 ile JamDeck'i kendi
telefonunuzdan yönetebilirsiniz:

- **Sunum:** sıradaki oyunu başlatın, süreyi başlatın, sunumu bitirin, sonraki oyuna geçin.
- **Oylama:** oylamayı başlatın, kapatıp sonuçlandırın, yeniden açın.
- **Ödül töreni:** dereceleri telefondan sırayla açıklayın.
- **Sayaç:** geri sayımı sahneye alın.

**Nasıl bağlanır.** Oylama ekranındaki **Telefondan yönetim** kartını açın ve QR'ı
telefonunuzla okutun. Telefonunuzda 4 haneli bir kod belirir; aynı kod masaüstünde
**Bağlanma istekleri** altında görünür ve siz **Onayla**yınca telefon bağlanır.

**Güvenlik.** Özellik varsayılan olarak kapalıdır. QR bir sır değildir, projektöre
yansısa da sorun olmaz: okutan her telefon yalnız bir istek gönderir, siz
onaylamadıkça hiçbir şey yapamaz. Onaylanmayan istek 2 dakikada düşer. Bağlı
cihazları tek tek çıkarabilir ya da hepsini çıkarıp bağlantıyı yenileyebilirsiniz.
Eşleştirme her uygulama açılışında yenilenir.

Telefonun bağlanabilmesi için oylama sunucusu çalışıyor ve internet adresi
(Tailscale Funnel) açık olmalıdır.

| Telefondan yönetim (bekleyen istek ve bağlı cihaz) |
|---|
| <img src="docs/telefon-yonetim.png" width="420" alt="Telefondan yönetim"> |

## ✨ Özellikler

### 📥 İndir ve hazırla
- itch.io jam arşivini indirir; zip, rar, 7z, tar ve iç içe arşivleri açar.
- Oyun içeriği hiçbir adımda silinmez: arşiv önce ayrı bir klasöre açılır, üzerine yazılmadan yerine taşınır.
- Sorunlu teslimler sebebiyle **Dikkat isteyen** kartında listelenir: exe yok, arşiv açılamadı, web dosyaları eksik, boş, Java/LÖVE kurulu değil, desteklenmeyen platform, indirme yarıda kaldı, dosya itch.io dışında.
- İsteğe bağlı **ham indirme yedeği:** büyük bir jam'i internete ve API anahtarına gerek kalmadan yeniden kurabilirsiniz.

### 🎬 Sunum
- Numaralı program; sıra sürükle-bırak ile değişir, karıştırılabilir. Numaralar listede, sahnede, oyun üstü şeritte ve telefonlarda aynıdır.
- **Açılış kartı:** sahneye ilk geçişte jam logosu ve "Sunumlar birazdan başlıyor" yazısı görünür; ilk oyun siz başlatana kadar seyirciye gösterilmez.
- **Süreyi başlat kapısı:** oyun yüklenirken süre işlemez; ortadaki düğmeye basılana kadar oyuna dokunulamaz.
- **Oyun üstü süre şeridi** ve süre dolunca kapatma ya da yalnız uyarı.
- **Atla · sonra sun**, **Yeniden sun** ve iki sunum arasında "Sıradaki" ara kartı.
- **Liste dışı bırak:** sorunlu bir oyunu programdan ve sonuçlardan çıkarın; istediğinizde geri alın. Oyları silinmez.
- **Platformlar:** Windows exe, web (HTML5/WebGL) oyunlar, Java (.jar) ve LÖVE (.love). Yalnız Linux/Mac/Android sürümü olan oyunlar işaretlenir; **Elle sunumu başlat** ile takım kendi bilgisayarından sunar, süre ve oylama aynı işler.
- Godot ve Unity oyunları tam ekrana zorlanır; sorun çıkaran oyun için tek tek kapatılabilir.

### 🗳️ Oylama
- Jüri, seyirci ve ekip telefondan oy verir (Tailscale Funnel, ücretsiz). **Tek QR:** herkes aynı kodu okutur, açılan menüden grubunu seçer.
- Grup başına erişim: açık, ortak PIN, tek kullanımlık kod ya da isim listesi. Canlı kod panosunda kullanılan kod herkeste anında düşer.
- Ağırlıklı kategoriler ve gruplar; "Tema Uyumu" gibi bir kategori çarpan olarak uygulanabilir; oyun başına ek puan.
- Oy veren kişi verdiği puanları "Senin pusulan" makbuzunda görür ve değiştirebilir.
- **Bağlantılar etkinlik boyunca aynı kalır:** uygulama yeniden başlasa da kimse QR'ı yeniden okutmaz.

### 🏆 Sonuçlar ve ödül töreni
- Sahneye yalnız sıralama yansır: İlk 3, İlk 5 ya da tümü. Eşit puanlı oyunlar aynı sırayı paylaşır (1, 2, 2, 4).
- **Ödül töreni:** her derece önce bir beklenti anıyla, sonra açıklamayla gelir; birinci için ayrı bir kutlama ve ardından kürsü görünümü. İsteğe bağlı **tören sesi**: dört paket, her derecede farklı efekt.
- PNG sonuç görseli ve grup/kategori kırılımlı teknik Excel raporu.

### ⏱️ Sayaç
- 16 stil: Numaratör, Sade, LED, Kayan kart, Terminal, Piksel, Glitch, Can barı, Kontur, Bilet, Mühür, Halka, İkili, Mekanik, Fiş ve Çetele.
- **Ayrı pencere:** sayaç sahnesi kendi penceresinde açılır; ikinci ekrana sürükleyin, <kbd>F11</kbd> ile bulunduğu ekranda tam ekran yapın.
- Üç logo alanı; her logonun boyutu ve konumu ayrı ayarlanır.
- OBS Browser Source olarak çalışır; başlamaya 10 dakika kala her ekrandan otomatik sahneye geçer.

### 🎨 Görünüm
- 19 hazır renk ön ayarı (vurgu + ikincil renk + açık/koyu) ya da kendi vurgu renginiz. Tema telefon oy sayfasına da yansır.
- **21 sahne efekti** (kar, yıldız, konfeti, havai fişek, spot ışıkları, oy pusulaları…) ya da **Yok**. Efektler yalnız sahneye yansıyan ekranlarda oynar.
- Jam adı ve slogan ayrı ayrı gizlenebilir (logonuz adı zaten taşıyorsa).

### Diğer
- 🌍 **7 dil:** Türkçe, English, Français, Deutsch, Español, Português, 日本語. Uygulama ve telefon sayfaları.
- 📋 **Teslim kılavuzu:** katılımcılara gönderilecek 1080×1920 afiş; metne tıklayıp değiştirirsiniz.
- 🔄 **Otomatik güncelleme** ve çevrimdışı için **Zip'ten güncelle**.

## 🆕 v3.5.0
- **Dört kat küçük kurulum.** Kurulum dosyası 100 MB'tan 24 MB'a, kurulu klasör 278 MB'tan 62 MB'a indi; pakete uygulamanın kullanmadığı kitaplıklar giriyordu. İndirme, kurulum ve güncelleme buna göre kısaldı.
- **Telefondan oylama kısa kopmalarda beklemez.** Ağın yuttuğu istek 8 saniyede iptal edilip yeniden denenir; gönderilemeyen oy hemen yeniden gönderilir, yine tam bir kez sayılır.
- Telefon kilitten ya da başka uygulamadan dönünce oy sayfası beklemeden tazelenir.
- Kod, PIN ya da isimle girişte geçici bağlantı hatası seçmene gösterilmeden yeniden denenir.

## 🆕 v3.1.1
- Oylama ekranındaki "Tek QR" etiketi dar sütunda kesiliyordu; kısaltıldı.
- Rehber ve ekran görüntüleri tek QR ve tören sesiyle güncellendi.
- Ödül töreninin açılışında jam logosu belirgin biçimde büyüdü; küçük logo dosyası da büyütülür.
- Sayaç ekranında logo boyutu %1000'e kadar ayarlanabilir (önceden %400).
- Sayaç ekranında kalan süre daha aşağı indirilebilir; alttaki ilerleme çubuğunun üstünde durur, üstüne binmez.
- Ödül töreni animasyonları elden geçti: adımlar arasında önceki kart düşerek çıkar, damgalar vuruş hissiyle iner, kürsü 3 → 2 → 1 sırayla kurulur, birincinin konfetisi dolu panelin üstünde de görünür.
- **Geçiş sesi.** Sunum sahnesinde sıradaki oyunun adı ekrana gelince kısa bir ses çalar; tören için seçilen paketi ve ses düzeyini kullanır, oyun oynanırken çalmaz. Kurulum → Sunum'dan kapatılabilir.
- Tek QR menüsü, o telefonun daha önce giriş yaptığı grupta kilit yerine "Bu telefonla giriş yapıldı" gösterir (kodun yeniden sorulmayacağı belli olur).

## 🆕 v3.1.0
- **Tek QR.** Jüri, seyirci ve ekip için ayrı ayrı kod yok: herkes aynı QR'ı okutur, telefonda açılan menüden grubunu seçer. Kod, PIN ya da isim isteyen gruplar menüde kilit işaretiyle görünür. Tek grup açıksa menü atlanır. Gruba özel bağlantılar Oylama ekranında kopyalanabilir durur.
- **Tören sesi.** Dört ses paketi (Bando, Atari 8-bit, Davul, Çan) ya da Sessiz; törene başlamadan önce seçilir ve "Dinle" ile denenir. Her derece kendi efektiyle açılır: sıra yükseldikçe nota yükselir, üçüncü, ikinci ve birinci ayrı ayrı büyür. Sesler uygulamada üretilir, dosya ya da internet gerekmez.
- **Telefon oy sayfasında jam logosu.** Logonuz oy sayfasının üst şeridinde ve rol menüsünde görünür.

## 🆕 v3.0.0: v2.2.1'den bu yana değişenler

**Öne çıkan: [telefondan yönetim](#-telefondan-yönetim).** Bunun dışında:

**Yeni tasarım**
- Bütün ekranlar yeniden tasarlandı ("Pusula"): numaralı program, oy pusulası ve mühür dili, gömülü Sora + Alfa Slab One yazı tipleri. Soldaki menü <kbd>Ctrl+B</kbd> ile daralır.
- Telefon oy sayfası, kod panosu, QR ekranı, sonuç ve tören ekranları, sonuç PNG'si, OBS sayfası ve oyun üstü sayaç aynı tasarıma geçti.

**Sunum**
- Yeni sahne görünümü: dev sıra numarası, oyun adı, takım, kırpılmadan çerçevelenen kapak.
- Sahne açılış kartı ve **Sunumları başlat** düğmesi.
- Süreyi başlat kapısı; kapı ve süre şeridi yüksek çözünürlüklü ekranlarda net çizilir.
- Sıra düzenleme, erteleme, yeniden sunma, ara kart.
- Sorunlu oyunu liste dışı bırakma.
- Java, LÖVE ve tek dosyalık web oyunları; başlatıcı seçme; elle sunum.
- Tam ekrana zorlama.

**İndirme**
- Baştan yazılan, veri kaybetmeyen çıkarma hattı ve sorun türleri.
- Ham indirme yedeği ve yedekten geri yükleme.
- itch.io API anahtarı artık komut satırında ve günlüklerde görünmez.

**Oylama ve sonuçlar**
- Oylamayı kapatıp sonuçlandırma ve yeniden açma.
- Telefonda oy makbuzu ve oyun seçici.
- İsim listesiyle giriş, ek puan, çarpan kategorisi.
- Etkinlik boyunca sabit kalan QR ve bağlantılar.
- Eşit puanlı oyunlar aynı sırayı paylaşır.
- Sonuç ekranı ve tören artık puan göstermez.
- Yeniden tasarlanan ödül töreni: beklenti, açıklama, kutlama, kürsü.

**Sayaç ve görünüm**
- 8 yeni sayaç stili (toplam 16), ayrı sayaç penceresi, logo boyut/konum ayarları.
- Efekt motoru yeniden yazıldı; 8 yeni sahne efekti (toplam 21).
- Efektler artık sunum masasında, sayaç önizlemesinde ve Kurulum önizlemesinde de görünür.
- Jam adını ve sloganı gizleme.

**Değişen davranışlar**
- **Varsayılana dön** itch.io API anahtarını ve oyun klasörünü korur.
- **Ayarları dışa aktar** dosyasına API anahtarı, oyun klasörü, PIN'ler ve isim listeleri girmez.
- **Oylamayı sıfırla** sunum durumunu da sıfırlar.
- Bütün grup ağırlıkları 0 iken oylama başlatılamaz.
- Köşe yuvarlaklığı, parıltı ve özel zemin renkleri gibi eski görünüm ayarları kaldırıldı; eski ayar dosyaları sorunsuz açılır.

Eksiksiz liste: [Releases](../../releases).

## 📸 Ekran görüntüleri

| Sunum: numaralı program | Sırayı düzenle |
|---|---|
| ![Sunum](docs/sunum.png) | ![Sırayı düzenle](docs/sira-duzenle.png) |

| Sahne | Ara kart: "Sıradaki" |
|---|---|
| ![Sahne](docs/sunum-sahne.png) | ![Ara kart](docs/ara-kart.png) |

| İndir ve hazırla | Kurulum ve renkler |
|---|---|
| ![İndir](docs/indir.png) | ![Kurulum](docs/kurulum-temalar.png) |

| Oylama yönetimi | Telefonda oy verme | Oy makbuzu | Canlı kod panosu |
|---|---|---|---|
| ![Oylama](docs/oylama.png) | ![Telefon](docs/telefon-oylama.png) | ![Makbuz](docs/telefon-makbuz.png) | ![Kod panosu](docs/kod-panosu.png) |

| Sayaç | Sayaç kurulumu |
|---|---|
| ![Sayaç](docs/sayac-sahne.png) | ![Sayaç kurulum](docs/sayac-kurulum.png) |

| Sonuçlar | Ödül töreni |
|---|---|
| ![Sonuçlar](docs/sonuclar.png) | ![Ödül töreni](docs/odul-toreni.png) |

Ekran görüntüleri uydurma demo verisiyle `node tools/capture_screens.mjs tr` komutuyla üretilir.

## 📖 Kullanım rehberi

Adım adım rehber: **[JamDeck Guide](JamDeck-Guide.html)** (indirip tarayıcıda açın; 7 dilde).

## ❓ Sık sorulanlar

**İnternet gerekir mi?**
Sunum ve sayaç çevrimdışı çalışır. Oylama, telefondan yönetim, teslim indirme ve güncellemeler internet ister.

**Seyirci bir şey kurar mı, hesap açar mı?**
Hayır. QR'ı okutur ve tarayıcıdan oy verir. Yalnız organizatör, oylama bağlantısını yayınlamak için bir kez ücretsiz Tailscale hesabıyla giriş yapar.

**Uygulama etkinlik ortasında yeniden başlarsa telefonlar QR'ı yeniden okutur mu?**
Hayır. Oylama ve kod panosu bağlantıları etkinlik boyunca aynı kalır. Yeni bağlantı yalnız **Tüm oyları sıfırla** ile üretilir. Telefondan yönetim eşleştirmesi ise güvenlik gereği her açılışta yenilenir.

**Sonuç ekranında puanlar neden yok?**
Sahneye yalnız sıralama yansır. Puanlar ve kırılımlar Sonuçlar ekranındaki **Teknik dosya (.xlsx)** raporundadır.

**Puanı eşit olan oyunlar?**
Aynı sırayı paylaşır ve sonraki sıra atlanır (1, 2, 2, 4). Törende birlikte açıklanırlar.

**Bir oyun çalışmıyorsa?**
Üç yol var: başka bir exe ile başlatmak (**Başlatıcı seç…**), takımın kendi bilgisayarından sunması (**Elle sunumu başlat**) ya da oyunu **liste dışı bırakmak**.

**Hangi oyunları başlatabilir?**
Windows exe, web (HTML5/WebGL), Java (.jar; Java kurulu olmalı) ve LÖVE (.love; LÖVE kurulu olmalı). Linux, Mac ve Android sürümleri tanınır ama bu bilgisayarda çalıştırılmaz.

**Projektörü nasıl bağlarım?**
Sunum sahnesi için dizüstünün ekranını aynalayın. Sayaç ise kendi penceresinde açılır; ikinci ekrana sürükleyip <kbd>F11</kbd> ile tam ekran yapabilirsiniz.

**Sayaç OBS'te kullanılabilir mi?**
Evet, Browser Source olarak; saydam zeminli sürümü de var.

**v2.x'ten geçince ayarlarım ne olur?**
Ayarlar, oylar ve kodlar korunur. Kaldırılan görünüm ayarları dosyada kalır ve sorun çıkarmaz; kaldırılan Neon ve Buz sayaç stilleri Numaratör'e geçer.

**Ayarlarımı başkasıyla paylaşabilir miyim?**
Evet. **Dışa aktar** dosyasına API anahtarı, oyun klasörü, PIN'ler ve isim listeleri girmez.

**Ücretsiz mi, açık kaynak mı?**
İkisi de. [GPL-3.0](LICENSE) lisanslıdır.

## ⚠️ Bilinen sınırlar

- Linux, Mac ve Android oyunları çalıştırılmaz; elle sunulur.
- .jar için Java, .love için LÖVE kurulu olmalıdır.
- Tam ekrana zorlama Unreal ve GameMaker oyunlarında yalnız pencereyi kenarlıksız yaymayı dener.
- Etkinlikten önce birkaç gerçek oyunla ve telefondan yönetimle bir prova yapmanızı öneririz.

## 🙏 Katkı

İsim listesiyle giriş, ek puan, Tema Uyumu çarpanı, telefonda oyun seçici ve
sayaç ayarları [fat1h-ozturk](https://github.com/fat1h-ozturk)'ün fork'undan
birleştirildi. Teşekkürler.

Sorun bildirimi ve öneriler için [Issues](../../issues) sayfasını kullanın.

## ℹ️ Lisans

JamDeck ücretsiz ve açık kaynaklıdır ([GPL-3.0](LICENSE)). Gömülü **Sora** ve
**Alfa Slab One** yazı tipleri SIL Open Font License 1.1 ile lisanslıdır
([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

<sub>Anahtar kelimeler: game jam yazılımı · game jam oylama uygulaması · jam sayacı · 48 saat geri sayım · jam sunum aracı · itch.io teslim indirici · QR kod oylama · hackathon yönetimi · OBS geri sayım.</sub>

© 2026 tarikyzco
