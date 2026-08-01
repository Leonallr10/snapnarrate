# SnapNarrate

> **Press one hotkey. Hear your screen read aloud. Every word highlighted in sync.**

SnapNarrate is an accessibility tool for Windows that captures the active window, extracts text or describes images using Gemini Vision AI, and narrates the content aloud — with each word highlighted in real time as it is spoken.

---

## Features

| Feature | Description |
|---|---|
| ⌨️ **Global Hotkey** | `Ctrl+Shift+Q` triggers capture anywhere; press again while playing to stop |
| 🔑 **Secure Keyring** | API key is saved safely in Windows Credential Manager — no plain text secrets |
| 🔍 **OCR Text Mode** | Tesseract extracts text from browsers, PDFs, code editors, terminals, Word |
| 🖼️ **Image Mode** | Gemini 1.5 Flash vision AI describes diagrams, photos, and charts |
| 🔊 **Natural TTS** | Microsoft Edge TTS voices with streaming word-boundary timing |
| ✨ **Highlight Overlay** | Transparent overlay highlights each word/line in real-time sync |
| 🔒 **Privacy-First** | MediaPipe face detection blurs all face regions **before** sending to Gemini API |
| 🗂️ **System Tray** | Mode selector (Auto / Text / Image), Stop control, and Quit action |

---

## Quick Start (Standalone Executable)

1. **Install Tesseract OCR** (Required for text OCR mode):
   ```powershell
   winget install UB-Mannheim.TesseractOCR
   ```
2. **Download `SnapNarrate.exe`** from [Releases](https://github.com/yourname/SnapNarrate/releases).
3. **Run `SnapNarrate.exe`**:
   - On first run, it will prompt you securely in the console for your **Gemini API key**.
   - Your API key is encrypted and stored in **Windows Credential Manager**. Subsequent runs start instantly!
4. **Narrate your screen**:
   - Press **`Ctrl+Shift+Q`** anywhere to read the focused window.
   - Press **`Ctrl+Shift+Q`** again to stop speech at any time.

---

## CLI Options

```text
Usage: main.py [OPTIONS]

Options:
  --reset-key               Reset stored Gemini API key in Credential Manager and prompt for a new key.
  --mode [auto|text|image]  Default narration mode (Auto, Text, or Image).
  --voice TEXT              edge-tts voice (e.g., en-US-AriaNeural, en-US-GuyNeural).
  --admin                   Request Administrator privileges (for capturing elevated admin windows).
  --debug                   Enable verbose debug logging.
  --help                    Show this message and exit.
```

---

## Developer Setup

### Prerequisites

- **Python 3.11+** — [python.org](https://www.python.org/downloads/)
- **Tesseract OCR**: `winget install UB-Mannheim.TesseractOCR`

### Setup & Run

```bash
git clone https://github.com/yourname/SnapNarrate.git
cd SnapNarrate

python -m venv .venv
.\.venv\Scripts\activate

pip install -r requirements.txt

# Run application
python main.py
```

### Resetting API Key

To change your Gemini API key:
```bash
python main.py --reset-key
```

### Running Unit Tests

```bash
pytest tests/ -v
```

Privacy tests in `tests/test_face_blur.py` verify:
1. `blur_faces()` produces a blurred image when a face is detected.
2. The vision API only ever receives the blurred version, never the raw original.

---

## Building Standalone `.exe`

To package into a single standalone Windows executable:

```bash
pyinstaller build/snapnarrate.spec
```

The resulting executable is generated at `dist/SnapNarrate.exe`.

---

## Privacy & Safety

- **Face blurring**: MediaPipe detects all faces in captured images. A Gaussian blur is applied to every face region **before** the image is sent to the Gemini API. The original unblurred image is never transmitted.
- **No persistent image storage**: Screenshots exist in memory only and are discarded after narration.
- **Key security**: Stored in Windows Credential Manager via `keyring` (DPAPI encrypted). Never stored in plaintext files.

---

## License

MIT License — see [LICENSE](LICENSE) for details.
