<div align="right">

[🇹🇷 Türkçe](README.md) · 🇬🇧 **English**

</div>

<p align="center"><img src="JamDeck.png" width="240" alt="JamDeck"></p>

# JamDeck

**Run your game jam from one laptop.** JamDeck imports the entries from itch.io,
opens the games on stage one by one, collects votes from the audience and the jury
on their phones, reveals the winners in a ceremony, and puts the jam countdown on
the venue screen or the stream. Free, open source, for Windows.

**[⬇️ Download JamDeck](https://github.com/tarikyzco/JamDeck/releases/latest)** · [Guide](JamDeck-Guide.html)

Developed by the **ACM Gazi** and **Ayazjam** team.

<p align="center"><img src="docs/tanitim-en.gif" width="820" alt="JamDeck in five steps: itch.io import, stage presentation, phone voting, award ceremony and jam countdown"></p>

> **[v3.5.0](https://github.com/tarikyzco/JamDeck/releases/tag/v3.5.0)** · The installer is four times smaller (100 MB → 24 MB), and phone voting now recovers from short connection drops on venue Wi-Fi without making voters wait.

## ⬇️ Download

**[Get the latest release →](https://github.com/tarikyzco/JamDeck/releases/latest)** · current version: **v3.5.0**

| File | What for |
|---|---|
| [`JamDeck-Setup-v3.5.0.exe`](https://github.com/tarikyzco/JamDeck/releases/download/v3.5.0/JamDeck-Setup-v3.5.0.exe) | **Recommended.** Classic installer: Start menu and desktop shortcut, uninstaller. |
| [`JamDeck-v3.5.0-win64.zip`](https://github.com/tarikyzco/JamDeck/releases/download/v3.5.0/JamDeck-v3.5.0-win64.zip) | Portable: unzip to a folder and run `JamDeck.exe`. |

- **Requires:** Windows 10/11 (WebView2; preinstalled on Windows 11).
- The app is unsigned, so Windows SmartScreen warns: **More info → Run anyway**.
- The installer sets the firewall permission with a one-time admin prompt, so no permission dialog appears on jam day.
- Existing users update from inside the app (**Setup › App → Check for updates**). Settings, votes and codes are kept; v2.x settings files open as they are.

## A jam day with JamDeck

1. **Setup.** Pick the jam name, logo and colour. The preview on the right shows how the stage will look, live, with the stage effect you chose.
2. **Download.** Give it the itch.io jam address. JamDeck downloads the submissions, extracts the archives, and reads each game's name, cover and platform. Submissions that cannot be opened or run are listed separately with the reason.
3. **Present.** Games line up in a numbered programme. When you go on stage, an opening card with your jam logo appears first; the first game arrives when you press **Start presentations**. For each game the clock runs once you press **Start the timer**.
4. **Voting.** The audience and the jury scan a QR code and vote from their phones; nothing to install. The game on stage opens on the phones by itself.
5. **Results.** The ranking goes on stage and the award ceremony reveals it step by step, from last to first. Scores are not shown to the audience; the full breakdown is in the Excel report.
6. **Countdown.** During the jam the countdown runs in its own window, on a second screen or in OBS.

## 📱 Phone control

The organizer is usually on stage while the laptop sits on a desk. With v3.0.0
you can drive JamDeck from your own phone:

- **Presentations:** start the next game, start the timer, finish, move on.
- **Voting:** start it, close and finalise it, reopen it.
- **Award ceremony:** reveal the places one by one from the phone.
- **Countdown:** put the countdown on stage.

**How to connect.** Turn on the **Phone control** card on the Voting screen and
scan the QR with your phone. Your phone shows a 4-digit code; the same code
appears on the desktop under **Connection requests**, and the phone connects when
you press **Approve**.

**Security.** The feature is off by default. The QR is not a secret and may be
projected: any phone that scans it only sends a request and can do nothing until
you approve it. Unapproved requests expire after 2 minutes. You can remove
connected devices one by one, or remove them all and renew the link. Pairing is
renewed every time the app starts.

The phone can connect while the voting server is running and its internet address
(Tailscale Funnel) is on.

| Phone control (pending request and connected device) |
|---|
| <img src="docs/telefon-yonetim-en.png" width="420" alt="Phone control"> |

## ✨ Features

### 📥 Download and prepare
- Downloads the itch.io jam archive; extracts zip, rar, 7z, tar and nested archives.
- Game content is never deleted at any step: an archive is extracted to a separate folder first and moved into place without overwriting.
- Problem submissions are listed with the reason on the **Needs attention** card: no exe, archive could not be opened, web files missing, empty, Java/LÖVE not installed, unsupported platform, download interrupted, file hosted outside itch.io.
- Optional **raw download backup:** rebuild a large jam without the internet or the API key.

### 🎬 Presentation
- Numbered programme; reorder by drag and drop, or shuffle. Numbers are the same in the list, on stage, on the in-game strip and on the phones.
- **Opening card:** when you first go on stage the jam logo and "Presentations start soon" are shown; the first game is not revealed to the audience until you start.
- **Start-timer gate:** the clock does not run while the game loads, and the game cannot be touched until the button in the middle is pressed.
- **In-game timer strip**, and either close the game or only warn when time is up.
- **Skip · present later**, **Present again**, and an "Up next" card between two presentations.
- **Leave off the list:** take a problem game out of the programme and the results; bring it back whenever you like. Its votes are kept.
- **Platforms:** Windows exe, web (HTML5/WebGL) games, Java (.jar) and LÖVE (.love). Games with only a Linux/Mac/Android build are flagged; with **Start manual presentation** the team presents from their own computer while the timer and the voting work the same.
- Godot and Unity games are forced to full screen; this can be turned off per game.

### 🗳️ Voting
- Jury, audience and crew vote from their phones (Tailscale Funnel, free). **One QR:** everyone scans the same code and picks their group from the menu that opens.
- Access per group: open, shared PIN, single-use code, or a name list. On the live code board a used code disappears for everyone at once.
- Weighted categories and groups; a category such as "Theme fit" can be applied as a multiplier; bonus points per game.
- A voter sees the scores they gave on a "Your ballot" receipt and can change them.
- **Links stay the same for the whole event:** nobody rescans the QR even if the app restarts.

### 🏆 Results and award ceremony
- Only the ranking goes on stage: Top 3, Top 5 or all. Games with equal scores share a place (1, 2, 2, 4).
- **Award ceremony:** each place comes with a build-up and then the reveal; the winner gets its own celebration, followed by a podium view. Optional **ceremony sound**: four packs, a different effect for each place.
- PNG results image and a technical Excel report with group and category breakdowns.

### ⏱️ Countdown
- 16 styles: Numerator, Plain, LED, Flip cards, Terminal, Pixel, Glitch, HP bar, Outline, Ticket, Stamp, Rings, Binary, Odometer, Receipt and Tally.
- **Own window:** the countdown stage opens in its own window; drag it to a second screen and press <kbd>F11</kbd> for full screen on that screen.
- Three logo slots; size and position are set per logo.
- Works as an OBS Browser Source; ten minutes before the start it takes over the stage from any screen.

### 🎨 Look
- 19 colour presets (accent + secondary + light/dark) or your own accent colour. The theme carries over to the phone voting page.
- **21 stage effects** (snow, stars, confetti, fireworks, spotlights, ballots…) or **None**. Effects play only on the screens that go on stage.
- The jam name and the tagline can each be hidden (useful when your logo already carries the name).

### More
- 🌍 **7 languages:** Türkçe, English, Français, Deutsch, Español, Português, 日本語. App and phone pages.
- 📋 **Submission guide:** a 1080×1920 poster to send to participants; click the text to edit it.
- 🔄 **Automatic updates**, plus **Update from zip** for offline machines.

## 🆕 v3.5.0
- **Four times smaller install.** The installer went from 100 MB to 24 MB and the installed folder from 278 MB to 62 MB; the bundle used to carry libraries the app never uses. Download, install and update are shorter accordingly.
- **Phone voting does not stall on short drops.** A request swallowed by the network is cancelled after 8 seconds and retried; an undelivered vote is resent at once and still counted exactly once.
- The voting page refreshes immediately when the phone returns from lock or another app.
- At code, PIN or name entry, a transient connection error is retried without showing it to the voter.

## 🆕 v3.1.1
- The "One QR" label on the Voting screen was cut off in its narrow column; it is shorter now.
- Guide and screenshots updated for the single QR and ceremony sound.
- The jam logo on the award ceremony's opening screen is clearly larger; small logo files are scaled up too.
- Countdown logos can be sized up to 1000% (was 400%).
- The countdown clock can be moved further down; it stops just above the progress bar instead of covering it.
- Award ceremony animations reworked: the previous card drops out between steps, stamps land with impact, the podium builds 3 → 2 → 1, and the winner's confetti stays visible on the filled panel.
- **Transition sound.** A short sound plays when the next game's name appears on the presentation stage; it uses the pack and volume chosen for the ceremony and never plays over a running game. Can be turned off in Setup → Presentation.
- The one-QR menu shows "Already signed in on this phone" instead of a lock for groups that phone has already entered.

## 🆕 v3.1.0
- **One QR.** No separate codes for jury, audience and crew: everyone scans the same QR and picks their group from a menu on the phone. Groups that need a code, PIN or name show a lock in the menu. With a single open group the menu is skipped. Per-group links can still be copied from the Voting screen.
- **Ceremony sound.** Four sound packs (Brass band, Arcade 8-bit, Drums, Chimes) or Silent; pick one before the ceremony and try it with "Listen". Every place opens with its own effect: the note rises as the rank rises, and third, second and first each get bigger. Sounds are generated in the app, no files or internet needed.
- **Jam logo on the phone ballot.** Your logo appears in the ballot's top bar and in the role menu.

## 🆕 v3.0.0: what changed since v2.2.1

**Headline: [phone control](#-phone-control).** Beyond that:

**New design**
- Every screen was redesigned ("Pusula"): numbered programme, ballot and stamp language, embedded Sora + Alfa Slab One typefaces. The left menu collapses with <kbd>Ctrl+B</kbd>.
- The phone voting page, code board, QR screen, results and ceremony screens, results PNG, OBS page and in-game timer moved to the same design.

**Presentation**
- New stage view: huge running number, game name, team, cover framed without cropping.
- Stage opening card with a **Start presentations** button.
- Start-timer gate; the gate and the timer strip are drawn sharp on high-DPI screens.
- Reordering, skipping, presenting again, the "Up next" card.
- Leaving a problem game off the list.
- Java, LÖVE and single-file web games; choosing a launcher; manual presentation.
- Forcing full screen.

**Download**
- A rewritten extraction pipeline that cannot lose data, with problem types.
- Raw download backup and restore from backup.
- The itch.io API key no longer appears on the command line or in logs.

**Voting and results**
- Close-and-finalise voting, and reopening it.
- Ballot receipt and game picker on the phone.
- Name-list access, bonus points, multiplier category.
- QR codes and links that stay fixed for the whole event.
- Games with equal scores share a place.
- The results screen and the ceremony no longer show scores.
- Redesigned award ceremony: build-up, reveal, celebration, podium.

**Countdown and look**
- 8 new countdown styles (16 in total), the separate countdown window, logo size/position settings.
- The effects engine was rewritten; 8 new stage effects (21 in total).
- Effects now also show on the presentation desk, the countdown preview and the Setup preview.
- Hiding the jam name and the tagline.

**Changed behaviour**
- **Reset to defaults** keeps the itch.io API key and the games folder.
- **Export settings** leaves out the API key, the games folder, PINs and name lists.
- **Reset voting** also resets the presentation state.
- Voting cannot be started while every group weight is 0.
- Old look settings such as corner radius, glow and custom background colours were removed; old settings files open without trouble.

Full list: [Releases](../../releases).

## 📸 Screenshots

| Presentation: numbered programme | Edit order |
|---|---|
| ![Presentation](docs/sunum-en.png) | ![Edit order](docs/sira-duzenle-en.png) |

| Stage | "Up next" card |
|---|---|
| ![Stage](docs/sunum-sahne-en.png) | ![Up next](docs/ara-kart-en.png) |

| Download and prepare | Setup and colours |
|---|---|
| ![Download](docs/indir-en.png) | ![Setup](docs/kurulum-temalar-en.png) |

| Voting management | Voting on the phone | Ballot receipt | Live code board |
|---|---|---|---|
| ![Voting](docs/oylama-en.png) | ![Phone](docs/telefon-oylama-en.png) | ![Receipt](docs/telefon-makbuz-en.png) | ![Code board](docs/kod-panosu-en.png) |

| Countdown | Countdown setup |
|---|---|
| ![Countdown](docs/sayac-sahne-en.png) | ![Countdown setup](docs/sayac-kurulum-en.png) |

| Results | Award ceremony |
|---|---|
| ![Results](docs/sonuclar-en.png) | ![Award ceremony](docs/odul-toreni-en.png) |

Screenshots are generated from made-up demo data with `node tools/capture_screens.mjs en`.

## 📖 User guide

Step-by-step guide: **[JamDeck Guide](JamDeck-Guide.html)** (download and open in a browser; 7 languages).

## ❓ FAQ

**Does it need the internet?**
Presentations and the countdown work offline. Voting, phone control, downloading submissions and updates need the internet.

**Does the audience install anything or create an account?**
No. They scan the QR and vote in the browser. Only the organizer signs in once with a free Tailscale account so the voting link can be published.

**If the app restarts mid-event, do phones have to rescan the QR?**
No. The voting and code-board links stay the same for the whole event. New links are created only by **Reset all votes**. Phone-control pairing, for security, is renewed on every start.

**Why are there no scores on the results screen?**
Only the ranking goes on stage. Scores and breakdowns are in the **Technical file (.xlsx)** report on the Results screen.

**What about games with equal scores?**
They share a place and the next place is skipped (1, 2, 2, 4). In the ceremony they are revealed together.

**What if a game does not run?**
Three ways out: start it with another exe (**Choose launcher…**), let the team present from their own computer (**Start manual presentation**), or **leave it off the list**.

**Which games can it start?**
Windows exe, web (HTML5/WebGL), Java (.jar; Java must be installed) and LÖVE (.love; LÖVE must be installed). Linux, Mac and Android builds are recognised but not run on this computer.

**How do I connect the projector?**
Mirror the laptop screen for the presentation stage. The countdown opens in its own window; drag it to the second screen and press <kbd>F11</kbd> for full screen.

**Can the countdown be used in OBS?**
Yes, as a Browser Source; there is a transparent-background version too.

**What happens to my settings when I come from v2.x?**
Settings, votes and codes are kept. Removed look settings stay in the file and do no harm; the removed Neon and Ice countdown styles fall back to Numerator.

**Can I share my settings with someone else?**
Yes. The **Export** file leaves out the API key, the games folder, PINs and name lists.

**Is it free? Open source?**
Both. It is licensed under [GPL-3.0](LICENSE).

## ⚠️ Known limits

- Linux, Mac and Android games are not run; they are presented manually.
- Java must be installed for .jar and LÖVE for .love.
- For Unreal and GameMaker games, forcing full screen only tries to stretch the window borderless.
- We recommend a rehearsal with a few real games and with phone control before the event.

## 🙏 Credits

Name-list access, bonus points, the Theme fit multiplier, the phone game picker
and the countdown settings were merged from
[fat1h-ozturk](https://github.com/fat1h-ozturk)'s fork. Thank you.

Use [Issues](../../issues) for bug reports and suggestions.

## ℹ️ Licence

JamDeck is free and open source ([GPL-3.0](LICENSE)). The embedded **Sora** and
**Alfa Slab One** typefaces are licensed under the SIL Open Font License 1.1
([frontend/fonts/OFL.txt](frontend/fonts/OFL.txt)).

<sub>Keywords: game jam software · game jam voting app · jam timer · 48 hour countdown · jam presentation tool · itch.io submission downloader · QR code voting · hackathon management · OBS countdown.</sub>

© 2026 tarikyzco
