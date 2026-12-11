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

- **New interface ("Pusula", Turkish for compass/ballot):** a numbered lineup,
  ballot-and-stamp visuals, Sora + Alfa Slab One typefaces (bundled, work
  offline). The numbered menu on the left collapses to icons with <kbd>Ctrl+B</kbd>.
- **New stage:** a large lineup number (“/ 14”), game name, team and engine label;
  the cover is framed without cropping; the time and a single main button at the
  bottom. <kbd>←</kbd>/<kbd>→</kbd> move between games, <kbd>Esc</kbd> leaves. No
  separate window: the projector mirrors the laptop screen.
- **Start-the-timer gate:** the timer does not start when the game opens. While
  the game loads, “Game is opening…” is shown (<kbd>Esc</kbd> cancels); once it's
  ready, the game can't be used until someone presses **Start the timer** in the middle.
- **Force full screen:** Godot/Unity games get a fullscreen launch flag; otherwise
  the game window is stretched borderless over the screen. Toggle it with
  **Force games to full screen** in Setup › Presentation, or turn it off for a
  single misbehaving game with **Force full screen** on its sheet.
- **Lineup control:** **Edit order** (drag and drop, **Shuffle**, **Default order**);
  **Skip · present later** for a team that isn't ready; an “Up next” interlude
  card with the voting QR between two presentations.
- **Platforms:** Windows exe, web (HTML5/WebGL) games, Java (.jar) and LÖVE (.love).
  Linux/Mac/Android builds are recognized and marked as not running on this
  computer; for those, use **Choose launcher…** to point at another exe, or
  **Start manual presentation** (the team presents from its own computer; the
  timer and voting work the same). VR builds are labeled “VR · headset needed”
  and launched normally.
- **New extraction pipeline:** archives are first unpacked into a separate folder
  and moved without overwriting; game content is never deleted at any step.
  Problem submissions are listed with the reason (no exe, archive couldn't be
  extracted, web files missing, empty, Java/LÖVE not installed, unsupported
  platform). The Download screen shows the target folder path and an
  **Open Folder** button for folders that don't belong to the jam.
- **Stage effects** (snow, stars, matrix… or **None**) only play on screens meant
  for the projector: the presentation stage, QR screen, award ceremony, results
  stage and countdown. They never appear on the admin screens.
- **Close voting and finalize** closes voting; **Reopen voting** opens it again.
  No scores are shown on the results screen or in the ceremony.
- **Ballot receipt on the phone:** after voting, the voter sees their scores on a
  “Your ballot” receipt and can fix them with **Change my scores**.
- **Phone control:** an optional phone remote (off by default, turned on from the
  **Phone control** card on the Voting screen while the voting server runs) for
  presenting, voting, the ceremony and the countdown. When a phone scans the QR, it
  shows a 4-digit code on its own screen; the organizer finds the same code under
  **Connection requests** on the desktop and presses **Approve** (or **Reject**); an
  unapproved request expires after 2 minutes. Only approve the code shown on your own
  phone. No secret is shown on the desktop, so the QR may be projected. Connected
  devices can be removed one by one. Phones need the voting link's internet address
  (Tailscale Funnel) to reach the panel; without it the link only opens on this computer.
- **Performance:** scaled-down covers in the download list; games start faster
  because the timer-gate window is prepared in advance.
- **From the fork:** name-list access, per-game bonus points, the Theme Fit
  multiplier, a game picker on the phone, countdown size/position and background image.

Full list: [release notes (Turkish)](release/notlar-v3.0.0.md) · [Releases](../../releases).

## ✨ Features

| | |
|---|---|
| 📥 **Download & Prepare** | Downloads an itch.io jam archive; extracts zip/rar/7z/tar and nested archives, grabs game names and covers, classifies each game by platform, puts problem submissions on the **Needs attention** list with the reason |
| 🎬 **Presentation** | Numbered lineup, editable order, postpone/skip, interlude card; timer gate, on-game timer strip, force full screen; when time is up, close the game or only warn. Web games open in a kiosk browser |
| 🗳️ **Online voting** | Jury / Audience / Team vote from their phones over the internet through a **fixed public link/QR** (Tailscale Funnel, free; the server handled 1,000 concurrent connections with zero errors in a local load test). Voters install nothing; the organizer signs in to Tailscale once on first use. Integer-weighted categories (one category can be a **multiplier**), per-group access: open, PIN, one-time codes or a **name list**; **live code board**, game picker and ballot receipt on the phone, per-game **bonus points** |
| 🏆 **Results** | **Only the ranking** goes on stage: Top 3 / Top 5 / All, an **award ceremony** revealed from last to first, a PNG results image; scores and group/category breakdowns are in the technical .xlsx report |
| ⏱️ **Countdown** | 48-hour jam timer with 8 styles: Numerator (default), Plain, LED, Flip cards, Terminal, Pixel, Glitch, HP bar. Size/position, background image, 3 logo slots, **auto-fullscreen from any screen** 10 minutes before start, OBS Browser Source support |
| 🎨 **Look** | 19 color presets (accent + secondary color + light/dark) or your own accent color; text on the accent switches for legibility; the theme carries over to the phone voting page. 13 stage effects or none |
| 📱 **Phone control** | Optional phone remote for presenting, voting, results and the countdown |
| 🌍 **7 languages** | Türkçe, English, Français, Deutsch, Español, Português, 日本語 — app and phone voting page |
| 📋 **Submission guide** | A rules screen to share with participants + a 1080×1920 poster export; texts are editable in the app |
| 🔄 **Auto-update** | Setup › App: finds, downloads and installs new versions; **Update from Zip** for offline use |

## 📸 Screenshots

| Present: numbered lineup | Edit order |
|---|---|
| ![Present](docs/sunum-en.png) | ![Edit order](docs/sira-duzenle-en.png) |

| Stage: waiting for the timer gate | Interlude card: “Up next” |
|---|---|
| ![Stage](docs/sunum-sahne-en.png) | ![Interlude](docs/ara-kart-en.png) |

| Download & prepare | Setup & colors |
|---|---|
| ![Download](docs/indir-en.png) | ![Setup](docs/kurulum-temalar-en.png) |

| Voting admin | Voting on a phone | Ballot receipt | Live code board |
|---|---|---|---|
| ![Voting](docs/oylama-en.png) | ![Phone](docs/telefon-oylama-en.png) | ![Receipt](docs/telefon-makbuz-en.png) | ![Code board](docs/kod-panosu-en.png) |

| Countdown (Numerator) | Countdown setup |
|---|---|
| ![Countdown](docs/sayac-sahne-en.png) | ![Countdown setup](docs/sayac-kurulum-en.png) |

| Results | Award ceremony |
|---|---|
| ![Results](docs/sonuclar-en.png) | ![Award ceremony](docs/odul-toreni-en.png) |

| Phone control (a pending request and a connected device) |
|---|
| <img src="docs/telefon-yonetim-en.png" width="420" alt="Phone control"> |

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

**If the app restarts mid-event, do phones have to rescan the QR?**
No. The voting and code-board links stay the same for the whole event; when the
app or the voting server restarts, the same links are used again. New links are
created only by **Reset all votes** (a new event). Phone remote pairing is still
renewed on every start for security.

**What if every weight is 0?**
With every group weight at 0 every game would score 0, so voting can't be
started; the reason is shown next to the button. Raise one group's weight to
start.

**Why doesn't the results screen show scores?**
Since v3.0.0 the stage shows only the ranking; scores are not shown to the
audience. Scores and group/category breakdowns are in the **Technical file
(.xlsx)** report on the Results screen.

**What about games with equal scores?**
They share a place (1, 2, 2, 4 — the next place is skipped). Equality is decided
on the rounded score shown in Excel, so two games that look identical never get
different places. The results screen, stage, PNG, Excel and the award ceremony
show the same places; in the ceremony tied games are revealed together in the
same step. The organizer's results screen shows a tie note.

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
they stay in the file and cause no problems. Removed countdown styles (Neon, Ice)
switch to Numerator on start; the other styles are kept.

**What do "Reset to defaults" and settings export keep?**
**Reset to defaults** in Setup keeps the itch.io API key and the games folder;
every other setting returns to its default. A settings file saved with **Export**
is meant for sharing: the API key, games folder, group PINs and the people on
name lists are not written to it. Importing such a file (or an older file that
still contains them) leaves this computer's key, folder, PINs and name lists as
they are.

**Can I extract a big jam again without downloading it again?**
Yes. Turn on **Keep a backup of downloaded archives** on the Download screen (off by
default). When the download finishes, before anything is extracted, every game folder is
copied as itch-dl left it to `<games folder>-yedek` next to the games folder; its location
and size are shown on screen. The backup resumes where it stopped and a second run copies
nothing again. **Restore from backup** replaces the backed-up games' folders with the raw
copies and extracts them again, with no internet and no API key. Games not in the backup,
votes and the presentation order are not touched. If the disk is full the backup stops
with a clear error and nothing is extracted (the downloaded games stay as they are).

**Do I need an account?**
Voters don't. The organizer creates a free Tailscale account on first use (a
one-time sign-in) so JamDeck can publish the public voting link.

**Can the countdown be used in OBS / on a stream?**
Yes. The 48-hour timer has 8 styles and works as an OBS Browser Source, and it
auto-goes fullscreen on any screen 10 minutes before the start.

**Is it free? Is it open source?**
It is completely free and **open source** under the [GPL-3.0](LICENSE) license.
You can use, study and modify it; derivative works stay open under the same license.

**What platforms are supported?**
JamDeck runs on Windows 10/11 (WebView2, preinstalled on Windows 11). The phone
voting pages work on any device with a browser.

**Which games can it launch?**
Windows exe, web (HTML5/WebGL) games, Java (.jar; Java must be installed) and
LÖVE (.love; LÖVE must be installed). Games that only uploaded a Linux, Mac or
Android build are recognized but not run on this computer: the team presents
from its own machine (**Start manual presentation**), and the timer and voting
work the same.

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

The bundled **Sora** and **Alfa Slab One** typefaces are licensed under the SIL Open Font License 1.1
([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

© 2026 tarikyzco
