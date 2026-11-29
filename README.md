<p align="center"><img src="packaging/icon.png" width="96"></p>

# SubBridge

**Turn a video link or a video file into translated subtitles** — a desktop app for Windows.

[فارسی](README.fa.md)

1. Give it a YouTube (or other site) link, or drop a video file.
2. It uses the video's own subtitles when there are any; otherwise it transcribes the speech with **Whisper** on your GPU.
3. It translates the subtitles with a language model — automatically through an API, or for free by copy/pasting into a chat such as Claude or ChatGPT.
4. It makes the final video: subtitles as a selectable track, or burned into the picture with the font and colors you choose.

## Features

- **Link or file** — YouTube and the many sites yt-dlp supports, or any local video/audio file (MP4, MKV, MOV, AVI, WebM, MP3, WAV…).
- **Existing subtitles first** — human-made YouTube subtitles or a text subtitle track inside the file; speech recognition only when needed.
- **Fast, accurate speech recognition** — faster-whisper on NVIDIA GPUs, with a CPU fallback. Language detection samples the whole recording, not just the first 30 seconds. Stretches of speech that Whisper skips are found and transcribed again.
- **Subtitle-sized lines** with word-level timing.
- **Translation your way** — Claude API, any OpenAI-compatible API (OpenAI, OpenRouter, Gemini, a local Ollama…), or manual copy/paste with any chat.
- **Your own translation rules** per target language (terms, names, style), e.g. `machine learning → یادگیری ماشین`.
- **Quoted passages** (optional) — when a speaker reads a passage word for word from a published text (a book, a law…), it can be marked instead of translated and filled in with the official translation you paste, or automatically from your own reference file.
- **Edit after translating** — fix any line in a table, or paste corrected `N|text` lines, then make the video again.
- **Burned-in subtitles** with any installed font (including fonts installed only for your Windows user), text/box colors and opacity. Right-to-left text keeps its punctuation, numbers and brackets in place, and the font is checked before a long burn.
- **Persian font built in** — Persian subtitles use **Vazirmatn Medium** by default. It is included with SubBridge, so Persian displays correctly even on computers without a Persian font. Any other font can be chosen in Settings.
- **Bilingual subtitles** — original and translation together (burned in, or as one .srt), and the original as a second selectable track.
- **Tidy job list** — right-click to remove a video from the list or delete it with its files; or turn the list off in Settings.
- **English and Persian interface** (English by default; Persian in Settings, right-to-left). Target language selectable (default Persian).

## Install

Download `SubBridge-x.y.z-Windows-Setup.exe` from the [Releases](../../releases) page and run it (Windows 10/11, 64-bit;
no administrator rights needed).

The app is not code-signed yet, so Windows may show "Windows protected your PC": click *More info* → *Run anyway*.

Translated videos are saved in the `Videos` folder inside the installation folder (shortcut: Start menu →
*SubBridge Videos*); you can choose another folder in Settings. Uninstalling keeps them.

macOS and Linux versions are planned.

### First-time setup

On its first start SubBridge searches the whole computer **once** for what it needs and reuses whatever is already
there — wherever it is (another program's folder, a Python environment, a model cache). It then shows what was found
and downloads only what is missing, into its own folder (`%LOCALAPPDATA%\SubBridge`). After setup nothing is
installed again; yt-dlp is only updated when a link cannot be opened.

| Prerequisite | Download size if missing |
|---|---|
| ffmpeg / ffprobe (with libass) | ~150 MB |
| yt-dlp + deno (for links) | ~120 MB |
| NVIDIA cuBLAS + cuDNN for CUDA 12 (only with an NVIDIA GPU) | ~1.2 GB |
| Whisper model (large-v3 on capable NVIDIA GPUs, otherwise large-v3-turbo) | 1.6–3 GB |

Moved or deleted something? Settings → *Search for prerequisites again*.
Where YouTube, GitHub or Hugging Face are blocked, a VPN is needed for these downloads.

## Translation

**Manual (free):** SubBridge splits the subtitles into parts. Copy a part, paste it into a chat, paste the answer back.
The prompt already contains your rules and the output format.

**Automatic:** Settings → Translation → choose *Claude API* or *OpenAI-compatible API* and enter your key (stored in
Windows Credential Manager). For Ollama use the address `http://localhost:11434/v1` and no key.

**Rules:** menu *Translation rules* — one rule per line, kept per target language.

**Reference translations (optional):** Settings → Translation → *Reference translations* — a UTF-8 text file you keep on
your computer with one official translation per line, `REF|text` (for example `2:255|...`). Numbered references also
match ranges such as `39:1-3`. Passages that the model marks with a matching reference are filled in automatically.

**Quoted passages:** turn on in Settings → Translation. After translation, a table lists each marked passage with its
reference, time and original text. Paste the official translation; SubBridge places it on the right lines
(automatically with an API, or with one more copy/paste in manual mode).

## Speed (example)

A 40-minute video on an NVIDIA GTX 1660 Ti with the large-v3 model: about 14 minutes. Without an NVIDIA GPU the
faster large-v3-turbo model is used on the CPU.

## Build from source

```bash
pip install -e ".[dev]"
subbridge            # the app
subbridge-cli FILE   # command line: prepare a job and print where its subtitles are
pytest
pyinstaller packaging/subbridge.spec --noconfirm
iscc /DAppVersion=0.1.0 packaging\windows\installer.iss
```

The installer is built by GitHub Actions (`.github/workflows/release.yml`) on every push to `main` (draft release) or `v*` tag.

## Please use responsibly

Only download, translate and publish videos you have the right to. Respect copyright and the terms of service of the
sites you use.

## Credits

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [OpenAI Whisper](https://github.com/openai/whisper) ·
[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org) ([BtbN builds](https://github.com/BtbN/FFmpeg-Builds)) ·
[Deno](https://deno.com) · [PySide6](https://doc.qt.io/qtforpython/) ·
[Vazirmatn](https://github.com/rastikerdar/vazirmatn) font by Saber Rastikerdar (SIL Open Font License 1.1, included)

MIT License.
