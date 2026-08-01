# SnapNarrate

> **Press one hotkey. Hear your screen read aloud. Every word highlighted in sync.**

SnapNarrate is an accessibility tool for Windows that captures the active window, extracts text or describes images, and narrates the content aloud — with each word highlighted in real time as it is spoken.

---

## Features

| Feature | Description |
|---|---|
| ⌨️ **Global Hotkey** | `Ctrl+Shift+Q` triggers capture from any app |
| 🔍 **OCR Text Mode** | Tesseract extracts text from browser, PDF, code editor, terminal, Word |
| 🖼️ **Image Mode** | Gemini / Claude vision AI describes diagrams, photos, charts |
| 🔊 **Natural TTS** | Microsoft Edge TTS voices with streaming word-boundary events |
| ✨ **Highlight Overlay** | Transparent overlay highlights each word/line in sync with audio |
| 🔒 **Privacy-first** | Faces are blurred **before** any image touches a cloud API |
| 🗂️ **System Tray** | Mode selector (Auto / Text / Image) + Quit |

---

## Privacy & Safety

- **Face blurring**: MediaPipe detects all faces in captured images. A Gaussian blur is applied to every detected face region **before** the image is sent to any vision API. The original, unblurred image is discarded and never transmitted.
- **No persistent storage**: Screenshots are held in memory only and discarded after narration.
- **API keys**: Stored locally in `.env`. Never committed to version control.
- **What is sent to APIs**: Only the text description request (text mode sends nothing; image mode sends a face-blurred PNG).

---

## Installation

### Prerequisites

1. **Python 3.11+** — [python.org](https://www.python.org/downloads/)
2. **Tesseract OCR** (required for text mode)
   ```
   winget install UB-Mannheim.TesseractOCR
   ```
   Or download from: https://github.com/UB-Mannheim/tesseract/wiki

3. **PortAudio** (required for sounddevice audio playback)
   - Included automatically via the `sounddevice` pip wheel on Windows

### Setup

```bash
git clone https://github.com/yourname/SnapNarrate.git
cd SnapNarrate

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
```

### Configure

```bash
copy .env.example .env
```

Edit `.env` and set:
- `TESSERACT_CMD` — path to `tesseract.exe` (default shown in file)
- `GEMINI_API_KEY` — get from [Google AI Studio](https://aistudio.google.com/)
- `VISION_PROVIDER` — `gemini` (default) or `claude`

---

## Usage

```bash
python main.py
```

- A tray icon appears in the system tray.
- Press **`Ctrl+Shift+Q`** while any window is focused.
- SnapNarrate captures the foreground window, classifies it, and starts narrating.
- Words light up in a yellow overlay as they are spoken.
- Press **`Ctrl+Shift+Q`** again to interrupt and re-capture.

### Tray Icon

- **Right-click** → select mode: Auto / Text / Image
- **Double-click** → see current status
- **Quit SnapNarrate** → exits cleanly

---

## Running Tests

```bash
pytest tests/ -v
```

Privacy tests in `tests/test_face_blur.py` verify:
1. `blur_faces()` returns a different image when a face is detected
2. The vision API only ever receives the blurred version, not the original

---

## Building the .exe

```bash
pip install pyinstaller
pyinstaller build/snapnarrate.spec
```

The output `dist/SnapNarrate.exe` is a standalone executable. Test it on a clean machine without Python installed to verify all dependencies are bundled.

> **Note**: Tesseract-OCR must still be installed separately on the target machine. Include install instructions in any distribution.

---

## Project Structure

```
SnapNarrate/
├── main.py                    # Entry point
├── core/
│   ├── hotkey_listener.py     # Ctrl+Shift+Q with debounce
│   ├── capture.py             # mss screen capture → PIL Image
│   └── orchestrator.py        # Pipeline coordinator
├── pipeline/
│   ├── ocr.py                 # Tesseract OCR
│   ├── content_classifier.py  # Text vs. image decision
│   ├── face_blur.py           # MediaPipe face detection + blur
│   ├── vision_describe.py     # Gemini / Claude vision API
│   └── page_composer.py       # Full-page reading order composition
├── tts/
│   └── speech_engine.py       # edge-tts + sounddevice playback
├── utils/
│   └── text_segment.py        # TextSegment dataclass + TTS alignment
├── overlay/
│   ├── overlay_window.py      # Transparent Qt highlight overlay
│   └── highlight_sync.py      # Timer loop: audio time → bbox highlight
├── tray/
│   └── tray_icon.py           # System tray icon + menu
├── tests/
│   └── test_face_blur.py      # Privacy unit tests
├── build/
│   └── snapnarrate.spec       # PyInstaller spec
└── assets/
    └── icon.png               # Tray icon
```

---

## Roadmap

- [ ] Multi-language TTS support
- [ ] Reading speed control in tray menu
- [ ] Whole-page scroll-and-read mode
- [ ] Local LLM option (no cloud API required)

---

## License

MIT License — see [LICENSE](LICENSE) for details.
