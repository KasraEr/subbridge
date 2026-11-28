<p align="center"><img src="packaging/icon.png" width="96"></p>

# SubBridge

**Turn a video link or a video file into translated subtitles** — on Windows and macOS.

[فارسی](README.fa.md)

1. Give it a YouTube (or other site) link, or drop a video file.
2. It uses the video's own subtitles when there are any; otherwise it transcribes the speech with **Whisper** on your GPU.
3. It translates the subtitles with a language model — automatically through an API, or for free by copy/pasting into a chat such as Claude or ChatGPT.
4. It makes the final video: subtitles as a selectable track, or burned into the picture with the font and colors you choose.

## Features

- **Link or file** — YouTube and the many sites yt-dlp supports, or any local video/audio file (MP4, MKV, MOV, AVI, WebM, MP3, WAV…).
- **Uses existing subtitles first** — human-made YouTube subtitles or a text subtitle track inside the file; speech recognition only when needed.
- **Fast, accurate speech recognition** — faster-whisper on NVIDIA GPUs, MLX on Apple Silicon Macs, CPU fallback everywhere. Language detection samples the whole recording, not just the first 30 seconds.
- **Subtitle-sized lines** with word-level timing.
- **Translation your way** — Claude API, any OpenAI-compatible API (OpenAI, OpenRouter, Gemini, a local Ollama…), or manual copy/paste with any chat.
- **Your own translation rules** per target language (terms, names, style), e.g. `righteous → پرهیزکار`.
- **Recited scripture is kept for official translations** — when a speaker reads a verse word for word, it is marked instead of translated, listed with its reference, and filled in with the official translation you paste. Paraphrases are translated normally.
- **Burned-in subtitles** with any installed font (including fonts installed only for your user on Windows), text/box colors and opacity.
- **Persian and English interface**, right-to-left aware. Target language selectable (default Persian).

## Install

Download the latest release from the [Releases](../../releases) page:

| System | File |
|---|---|
| Windows 10/11 (64-bit) | `SubBridge-x.y.z-Windows-Setup.exe` |
| macOS, Apple Silicon (M1–M4) | `SubBridge-x.y.z-macOS-arm64.dmg` |
| macOS, Intel | `SubBridge-x.y.z-macOS-x86_64.dmg` |

The app is not code-signed yet, so the first launch shows a warning:
- **Windows:** "Windows protected your PC" → *More info* → *Run anyway*.
- **macOS:** right-click SubBridge.app → *Open* → *Open*, or run `xattr -dr com.apple.quarantine /Applications/SubBridge.app`.

### First run

On the first start of a job SubBridge checks for its helper tools and downloads what is missing into its own folder
(`%LOCALAPPDATA%\SubBridge` on Windows, `~/Library/Application Support/SubBridge` on macOS) — nothing is installed system-wide:

| Tool | Size | When |
|---|---|---|
| ffmpeg / ffprobe | ~100 MB | always (unless already installed with libass) |
| yt-dlp + deno | ~150 MB | for links (yt-dlp updates itself once a day) |
| NVIDIA cuBLAS + cuDNN | ~1.2 GB | only with an NVIDIA GPU |
| Whisper model | 1.5–3 GB | the first time speech recognition is needed (an existing Hugging Face cache is reused) |

In regions where YouTube, GitHub or Hugging Face are blocked, a VPN is needed for downloads.

## Translation

**Manual (free):** SubBridge splits the subtitles into parts. Copy a part, paste it into a chat, paste the answer back, done.
The prompt already contains your rules and the output format.

**Automatic:** Settings → Translation → choose *Claude API* or *OpenAI-compatible API* and enter your key (stored in the
system keychain). For Ollama use the address `http://localhost:11434/v1` and no key.

**Rules:** menu *Translation rules* — one rule per line, kept per target language.

**Recited verses:** after translation, a table lists each recited passage with its reference, time and original text.
Paste the official translation; SubBridge places it on the right lines (automatically with an API, or with one more
copy/paste in manual mode). You can also let the model translate them instead.

## Speed (examples)

| Hardware | 40-minute video |
|---|---|
| NVIDIA GTX 1660 Ti, large-v3 | ~14 min |
| Apple M-series, MLX large-v3 | ~5–10 min |
| CPU only, large-v3-turbo | ~30–60 min |

## Build from source

```bash
pip install -e ".[dev]"
subbridge            # the app
subbridge-cli URL    # command line: prepare a job and print where its subtitles are
pytest
pyinstaller packaging/subbridge.spec --noconfirm   # app bundle in dist/
```

Releases are built by GitHub Actions (`.github/workflows/release.yml`) when a `v*` tag is pushed.

## Please use responsibly

Only download, translate and publish videos you have the right to. Respect copyright and the terms of service of the
sites you use.

## Credits

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [mlx-whisper](https://github.com/ml-explore/mlx-examples) ·
[OpenAI Whisper](https://github.com/openai/whisper) · [yt-dlp](https://github.com/yt-dlp/yt-dlp) ·
[FFmpeg](https://ffmpeg.org) ([BtbN builds](https://github.com/BtbN/FFmpeg-Builds), [evermeet.cx](https://evermeet.cx/ffmpeg/)) ·
[Deno](https://deno.com) · [PySide6](https://doc.qt.io/qtforpython/)

MIT License.
