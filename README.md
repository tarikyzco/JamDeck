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

**[Son sürümü indirin →](../../releases/latest)**

| Dosya | Ne için |
|---|---|
| `JamDeck-Setup-vX.Y.Z.exe` | **Önerilen** — klasik kurulum: Başlat menüsü + masaüstü kısayolu, kaldırıcı. Yönetici izni istemez. |
| `JamDeck-vX.Y.Z-win64.zip` | Taşınabilir (portable): bir klasöre açın, `JamDeck.exe` çalıştırın. USB'den bile çalışır. |

- Windows SmartScreen uyarısında: **Daha fazla bilgi → Yine de çalıştır** (uygulama imzasız).
- Setup, kurulumda tek seferlik yönetici onayıyla güvenlik duvarı iznini
  ayarlar — jam günü oylama/sayaç başlatırken izin penceresi çıkmaz.
- Sonrası otomatik: uygulama açılışta yeni sürümü bildirir, **İndir & Kur**
  dersiniz, kendini günceller — ayarlarınız ve oylar korunur (iki dağıtımda da).

**Gereksinimler:** Windows 10/11 (WebView2 — Windows 11'de hazır gelir).

## ✨ Özellikler

| | |
|---|---|
| 📥 **İndir & Hazırla** | itch.io jam arşivini tek tıkla indirir, zip/rar/7z/tar ve iç içe arşivleri açar, oyun adı + kapağı otomatik alır, bozuk teslimleri işaretler |
| 🎬 **Sunum** | Tam ekran sahne: oyun listesi + dev kapak + tek tık başlatma; süre dolunca otomatik kapatma, web (HTML5/WebGL) oyunlar dahil |
| 🗳️ **İnternet Oylaması** | Jüri / Seyirci / Ekip telefondan, **sabit bir public bağlantı/QR** üzerinden internetten oy verir (Tailscale Funnel, ücretsiz; sunucu 1000 eşzamanlı kişiyle yük testinden sıfır hatayla geçti, oylama ekranında canlı yük göstergesi var). Seyirci hiçbir şey kurmaz; organizatör ilk kullanımda bir kez Tailscale'e giriş yapar. Ağırlıklı kategoriler, tek kullanımlık erişim kodları, **canlı kod panosu** (kullanılan kod herkeste anında düşer) |
| 🏆 **Sonuçlar** | İlk 3 podyumu, grup kırılımları, paylaşılık PNG sonuç afişi + teknik .xlsx raporu |
| ⏱️ **Sayaç** | 48 saatlik jam sayacı: 8 stil (Neon, LED, Pixel, Glitch, HP-Bar…), 3 logo alanı, başlamaya 10 dk kala **her ekrandan otomatik tam ekran**, OBS Browser-Source desteği |
| 🎨 **Tema** | 16 hazır palet + tam renk/font/efekt özelleştirme; tema telefonlardaki oy sayfasına da yansır |
| 📋 **Teslim Kılavuzu** | Katılımcılara paylaşılan kurallar ekranı + 1080×1920 poster çıktısı; metinler uygulama içinden düzenlenebilir |
| 🔄 **Otomatik Güncelleme** | Uygulama yeni sürümü kendisi bulur, indirir, kurar |

## 📸 Ekran Görüntüleri

| Sunum sahnesi | Kurulum & temalar |
|---|---|
| ![Sunum](docs/sunum.png) | ![Temalar](docs/kurulum-temalar.png) |

| Oylama yönetimi | Telefonda oy verme | Canlı kod panosu |
|---|---|---|
| ![Oylama](docs/oylama.png) | ![Telefon](docs/telefon-oylama.png) | ![Kod panosu](docs/kod-panosu.png) |

| Sayaç (Pixel stili) | Sayaç kurulumu | Sonuçlar |
|---|---|---|
| ![Sayaç](docs/sayac-pixel.png) | ![Sayaç kurulum](docs/sayac-kurulum.png) | ![Sonuçlar](docs/sonuclar.png) |

## 📖 Kullanım Rehberi

Adım adım interaktif rehber: **[JamDeck Guide](JamDeck-Guide.html)**
(indirip tarayıcıda açın — tüm ekranlar, SSS ve ipuçları içinde).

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
okutur. Tek kullanımlık erişim kodları ve ağırlıklı kategoriler kullanılır; canlı
kod panosunda kullanılan kod herkeste anında düşer. Sunucu yerel yük testinde 1000 eşzamanlı bağlantıyı sıfır hatayla kaldırır; Funnel'ın gerçek sınırını `tools/funnel_load_test.py` ile kendi kurulumunda ölçebilirsin.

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
Windows 10/11 (WebView2, Windows 11'de hazır gelir). Telefon oy sayfaları
tarayıcısı olan her cihazda çalışır.

## 🔎 Anahtar Kelimeler

Game jam yazılımı · game jam oylama uygulaması · jam sayaç · 48 saat geri sayım
sayacı · jam sunum aracı · itch.io teslim indirici · telefondan internet oylaması
· QR kod oylama · Tailscale Funnel oylama · hackathon yönetim yazılımı · OBS geri
sayım browser source · game jam sonuç / puanlama · Windows game jam düzenleyici aracı.

## ℹ️

JamDeck **ücretsiz** ve **açık kaynaklı** ([GPL-3.0](LICENSE)) bir uygulamadır.
Sorun bildirimi ve öneriler için [Issues](../../issues) sayfasını kullanabilirsiniz.

© 2026 tarikyzco
