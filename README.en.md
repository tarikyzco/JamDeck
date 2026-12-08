<div align="right">

[🇹🇷 Türkçe](README.md) · 🇬🇧 **English**

</div>

<p align="center"><img src="JamDeck.png" width="400" alt="JamDeck"></p>

# JamDeck

**All-in-one desktop toolkit for running game jams** — downloads builds from
itch.io, presents them on stage, runs weighted online voting from phones over
the internet, reveals results, and puts a themed 48-hour countdown on the venue
screen. The presentation and countdown run offline; voting, downloading and
updates use the internet. Customizable for any jam.

> **In plain terms:** if you are organizing or hosting a game jam (or a
> hackathon) and need a **game jam voting app**, a **jam presentation tool**, an
> **itch.io submission downloader**, and a big-screen / OBS **48-hour countdown
> timer** — all in one free Windows program — JamDeck does that. Voters just scan
> a QR code and vote from their phone (nothing to install); the organizer signs
> into Tailscale once to publish a stable, free voting link.

## ⬇️ Download

**[Get the latest release →](../../releases/latest)** · current version: **v3.0.0**

| File | What for |
|---|---|
| [`JamDeck-Setup-v3.0.0.exe`](../../releases/download/v3.0.0/JamDeck-Setup-v3.0.0.exe) | **Recommended** — classic installer: Start Menu + desktop shortcut, uninstaller. No admin rights needed. |
| [`JamDeck-v3.0.0-win64.zip`](../../releases/download/v3.0.0/JamDeck-v3.0.0-win64.zip) | Portable: extract to a folder and run `JamDeck.exe`. Even works from a USB stick. |

- On the Windows SmartScreen warning: **More info → Run anyway** (the app is unsigned).
- The installer configures the Windows Firewall permission with a single
  admin confirmation — no firewall popup when you start voting/countdown at the jam.
- Everything after that is automatic: on startup the app announces new
  versions; click **Download & Install** and it updates itself — your settings
  and votes are preserved (in both distributions). Settings files from v2.x
  open as they are in v3.0.0.

**Requirements:** Windows 10/11 (WebView2 — preinstalled on Windows 11).

## 🆕 What's in v3.0.0

- **New interface ("Tabela", Turkish for signboard):** every desktop screen, the phone voting page,
  the code board, results, the award ceremony, the countdown and the OBS page
  were redesigned. Top-band navigation, accent-colored panels, light/dark look,
  bundled Barlow font (works offline).
- **Name-list access:** enter the participants' names for a group; each person
  joins the voting page by typing their own name.
- **Bonus points:** extra points and a note per game on top of the voting result.
- **Results show ranking only:** no scores on the stage; scores are in the Excel report.
- **Theme Fit multiplier:** a category can multiply the result instead of being weighted.
- **Game picker on the phone**, plus **size/position and background image**
  settings for the countdown.

See the release notes for the full list: [Releases](../../releases).

## ✨ Features

| | |
|---|---|
| 📥 **Download & Prepare** | One-click itch.io jam archive download, extracts zip/rar/7z/tar and nested archives, pulls game name + cover automatically, flags broken submissions |
| 🎬 **Presentation** | Fullscreen stage: game list + giant cover + one-click launch; auto-close on time-up, web (HTML5/WebGL) games included |
| 🗳️ **Internet Voting** | Jury / Audience / Team vote from their phones over the internet via a **stable public link/QR** (Tailscale Funnel, free; in a local load test the server handled 1000 concurrent connections with zero errors, plus a live load indicator on the voting screen). Voters install nothing; the organizer signs into Tailscale once on first use. Whole-number category weights (a category can be a **multiplier**, e.g. Theme Fit), per-group access: open, PIN, single-use codes or a **name list**; **live code board** (used codes flip instantly for everyone), game picker on the phone, per-game **bonus points** |
| 🏆 **Results** | The stage shows **ranking only** (scores hidden): Top 3 / Top 5 / All, an **award ceremony** that reveals from last to first, PNG results visual; scores and group/category breakdowns are in the technical .xlsx report |
| ⏱️ **Countdown** | 48-hour jam timer: 10 styles (new default **Signboard** + Neon, Minimal, LED, Flip, Terminal, Pixel, Glitch, HP bar, Ice), size/position settings, background image (dim/brightness), 3 logo slots, **auto-fullscreen from any screen** 10 minutes before start, OBS Browser-Source support |
| 🎨 **Design** | "Tabela" interface: 19 presets (accent + secondary color + light/dark) or your own accent color; text on the accent switches to black or white automatically for legibility; the theme carries over to the phone voting page |
| 🌍 **7 languages** | Türkçe, English, Français, Deutsch, Español, Português, 日本語 — app and phone voting page |
| 📋 **Submission Guide** | Rules screen to share with participants + 1080×1920 poster export; texts editable in-app |
| 🔄 **Auto-Update** | The app finds, downloads and installs new versions by itself |

## 📸 Screenshots

| Presentation stage | Setup & colors |
|---|---|
| ![Presentation](docs/sunum-en.png) | ![Setup](docs/kurulum-temalar-en.png) |

| Voting admin | Voting on a phone | Live code board |
|---|---|---|
| ![Voting](docs/oylama-en.png) | ![Phone](docs/telefon-oylama-en.png) | ![Code board](docs/kod-panosu-en.png) |

| Countdown (Signboard style) | Countdown setup |
|---|---|
| ![Countdown](docs/sayac-tabela-en.png) | ![Countdown setup](docs/sayac-kurulum-en.png) |

| Results | Award ceremony |
|---|---|
| ![Results](docs/sonuclar-en.png) | ![Award ceremony](docs/odul-toreni-en.png) |

| Download & prepare |
|---|
| ![Download](docs/indir-en.png) |

Screenshots are generated with made-up demo data by
`node tools/capture_screens.mjs en`.

## 📖 User Guide

Step-by-step interactive guide: **[JamDeck Guide](JamDeck-Guide.html)**
(download and open in a browser — available in 7 languages).

## ❓ FAQ

**What is JamDeck?**
A free Windows desktop app that runs the whole operational side of a game jam:
downloading submissions from itch.io, presenting them on stage, collecting
weighted votes from phones over the internet, revealing results, and showing a
themed 48-hour countdown on the venue/stream screen.

**Who is it for?**
Game jam and hackathon organizers, university game-dev clubs, and event hosts
who want one tool instead of stitching together a timer, a voting form, and a
slideshow.

**Does it need the internet?**
The presentation and the countdown run fully offline. Voting runs over the
internet (a public link served through Tailscale Funnel), and downloading
submissions / app updates also use the internet.

**How does the voting work?**
Jury, audience, and team members vote from their phones through their browser —
no app install for voters. The organizer signs into Tailscale once (free) so the
app can publish a stable public voting link; voters just scan a QR code. Each
group gets its own access mode: open, a shared PIN, single-use codes, or a name
list (people join by typing their own name). A live code board makes used codes
drop for everyone instantly. In local load tests the server handles 1000 concurrent connections with zero errors; measure the real Funnel limit on your setup with `tools/funnel_load_test.py`.

**Why doesn't the results screen show scores?**
Since v3.0.0 the stage shows only the ranking; scores are not shown to the
audience. Scores and group/category breakdowns are in the **Technical file
(.xlsx)** report on the Results screen.

**What are bonus points?**
Points you add to a game on the Voting screen on top of its voting result
(added to the result out of 100, with an optional note). Voters don't see them;
they count in the ranking and the Excel report.

**Which languages are available?**
The app and the phone voting page come in 7 languages: Turkish, English,
French, German, Spanish, Portuguese and Japanese. Voters can switch the
language on their phone.

**What happens to my settings when I move from v2.x?**
Your settings file, votes and codes are kept. Old settings that have no
counterpart in the new design (corner rounding, glow, custom background/surface/
text colors, name/tagline size, background image) no longer appear in Setup;
they stay in the file and cause no problems. Your chosen countdown style is kept.

**Do I need an account?**
Voters don't. The organizer creates a free Tailscale account on first use (a
one-time sign-in) so JamDeck can publish the public voting link.

**Can the countdown be used in OBS / on a stream?**
Yes. The 48-hour timer has 10 styles and works as an OBS Browser Source, and it
auto-goes fullscreen on any screen 10 minutes before the start.

**Is it free? Is it open source?**
It is completely free and **open source** under the [GPL-3.0](LICENSE) license.
You can use, study and modify it; derivative works stay open under the same license.

**What platforms are supported?**
Windows 10/11 (WebView2, preinstalled on Windows 11). The phone voting pages
work on any device with a browser.

## 🔎 Keywords

Game jam software · game jam voting app · game jam timer · 48-hour countdown
timer · jam presentation tool · itch.io submission downloader · online voting
from phones · QR code voting · Tailscale Funnel voting · hackathon management
software · OBS countdown browser source · game jam results / scoring · Windows
game jam organizer tool.

## 🙏 Contributions

Several v3.0.0 features — name-list access, bonus points, the Theme Fit
multiplier, the game picker on the phone and the countdown settings — were
merged from [fat1h-ozturk](https://github.com/fat1h-ozturk)'s fork. Thank you.

## ℹ️

JamDeck is a **free**, **open-source** ([GPL-3.0](LICENSE)) application.
Use the [Issues](../../issues) page for bug reports and suggestions.

The bundled **Barlow** typeface is licensed under the SIL Open Font License 1.1
([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

© 2026 tarikyzco
