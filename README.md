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

- **Yeni arayüz ("Tabela"):** masaüstünün bütün ekranları, telefon oy sayfası,
  kod panosu, sonuçlar, ödül töreni, geri sayım ve OBS sayfası yeniden
  tasarlandı. Üst bant gezinme, vurgu renginde panel zemini, açık/koyu görünüm,
  gömülü Barlow yazı tipi (çevrimdışı çalışır).
- **İsim listesiyle giriş:** bir grup için katılımcı adlarını girersiniz;
  kişi oy sayfasına kendi adını yazarak girer.
- **Ek puan:** oylama sonucunun üstüne oyun başına ek puan ve not.
- **Sonuçlarda yalnız sıralama:** sahneye puan yansımaz; puanlar Excel raporunda.
- **Tema Uyumu çarpanı:** bir kategori ağırlığa girmek yerine sonucu çarpabilir.
- **Telefonda oyun seçici**, sayaçta **boyut/konum ve arka plan görseli** ayarları.

Ayrıntılı liste için sürüm notlarına bakın: [Releases](../../releases).

## ✨ Özellikler

| | |
|---|---|
| 📥 **İndir & Hazırla** | itch.io jam arşivini tek tıkla indirir, zip/rar/7z/tar ve iç içe arşivleri açar, oyun adı + kapağı otomatik alır, bozuk teslimleri işaretler |
| 🎬 **Sunum** | Tam ekran sahne: oyun listesi + dev kapak + tek tık başlatma; süre dolunca otomatik kapatma, web (HTML5/WebGL) oyunlar dahil |
| 🗳️ **İnternet Oylaması** | Jüri / Seyirci / Ekip telefondan, **sabit bir public bağlantı/QR** üzerinden internetten oy verir (Tailscale Funnel, ücretsiz; sunucu yerel yük testinde 1000 eşzamanlı bağlantıyı sıfır hatayla kaldırdı, oylama ekranında canlı yük göstergesi var). Seyirci hiçbir şey kurmaz; organizatör ilk kullanımda bir kez Tailscale'e giriş yapar. Tam sayı ağırlıklı kategoriler (bir kategori **çarpan** olabilir, ör. Tema Uyumu), grup başına erişim: açık, PIN, tek kullanımlık kod ya da **isim listesi**; **canlı kod panosu** (kullanılan kod herkeste anında düşer), telefonda oyun seçici, oyun başına **ek puan** |
| 🏆 **Sonuçlar** | Sahneye **yalnız sıralama** yansır (puanlar gizli): İlk 3 / İlk 5 / Tümü, sondan başa açılan **ödül töreni**, PNG sonuç görseli; puanlar ve grup/kategori kırılımları teknik .xlsx raporunda |
| ⏱️ **Sayaç** | 48 saatlik jam sayacı: 10 stil (yeni varsayılan **Tabela** + Neon, Minimal, LED, Flip, Terminal, Piksel, Glitch, Can barı, Buz), boyut/konum ayarı, arka plan görseli (karartma/parlaklık), 3 logo alanı, başlamaya 10 dk kala **her ekrandan otomatik tam ekran**, OBS Browser-Source desteği |
| 🎨 **Tasarım** | "Tabela" arayüzü: 19 hazır ön ayar (vurgu + ikincil renk + açık/koyu) ya da kendi vurgu renginiz; vurgu üstündeki yazı rengi okunurluğa göre otomatik seçilir; tema telefonlardaki oy sayfasına da yansır |
| 🌍 **7 dil** | Türkçe, English, Français, Deutsch, Español, Português, 日本語 — uygulama ve telefon oy sayfası |
| 📋 **Teslim Kılavuzu** | Katılımcılara paylaşılan kurallar ekranı + 1080×1920 poster çıktısı; metinler uygulama içinden düzenlenebilir |
| 🔄 **Otomatik Güncelleme** | Uygulama yeni sürümü kendisi bulur, indirir, kurar |

## 📸 Ekran Görüntüleri

| Sunum sahnesi | Kurulum & renkler |
|---|---|
| ![Sunum](docs/sunum.png) | ![Kurulum](docs/kurulum-temalar.png) |

| Oylama yönetimi | Telefonda oy verme | Canlı kod panosu |
|---|---|---|
| ![Oylama](docs/oylama.png) | ![Telefon](docs/telefon-oylama.png) | ![Kod panosu](docs/kod-panosu.png) |

| Sayaç (Tabela stili) | Sayaç kurulumu |
|---|---|
| ![Sayaç](docs/sayac-tabela.png) | ![Sayaç kurulum](docs/sayac-kurulum.png) |

| Sonuçlar | Ödül töreni |
|---|---|
| ![Sonuçlar](docs/sonuclar.png) | ![Ödül töreni](docs/odul-toreni.png) |

| İndir & hazırla |
|---|
| ![İndir](docs/indir.png) |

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

**Sonuç ekranında puanlar neden görünmüyor?**
v3.0.0'dan itibaren sahneye yalnız sıralama yansır; puanlar seyirciye
gösterilmez. Puanlar, grup ve kategori kırılımları Sonuçlar ekranındaki
**Teknik dosya (.xlsx)** raporundadır.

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
çıkarmazlar. Seçtiğiniz sayaç stili de korunur.

**Hesap gerekir mi?**
Seyirci için gerekmez. Organizatör ilk kullanımda ücretsiz bir Tailscale hesabı
oluşturur (tek seferlik giriş) ki JamDeck public oylama bağlantısını yayınlayabilsin.

**Sayaç OBS'te / yayında kullanılabilir mi?**
Evet. 48 saatlik sayacın 10 stili var, OBS Browser Source olarak çalışır ve
başlamaya 10 dk kala her ekranda otomatik tam ekran olur.

**Ücretsiz mi? Açık kaynak mı?**
Tamamen ücretsiz ve **açık kaynaklı** — [GPL-3.0](LICENSE) lisansıyla. Kullanabilir,
inceleyebilir ve değiştirebilirsiniz; türev çalışmalar da aynı lisansla açık kalır.

**Hangi platformlar destekleniyor?**
Windows 10/11 (WebView2, Windows 11'de hazır gelir). Telefon oy sayfaları
tarayıcısı olan her cihazda çalışır.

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

Arayüzde gömülü gelen **Barlow** yazı tipi SIL Open Font License 1.1 ile
lisanslıdır ([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

© 2026 tarikyzco
