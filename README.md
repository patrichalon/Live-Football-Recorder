# Football Recorder

A small Windows desktop application for recording authorized browser playback.
It uses Playwright to open a browser and FFmpeg to capture the desktop video
and an optional Windows audio-capture device.

## Project structure

```text
football_recorder/
├── main.py               # CustomTkinter GUI and application orchestration
├── browser_manager.py    # Persistent Chromium session and navigation
├── recorder.py           # FFmpeg desktop/audio recording lifecycle
├── requirements.txt      # Python dependencies
└── README.md
```

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- FFmpeg installed and available on PATH
- A Windows audio capture device if you want sound (for example, Stereo Mix
  or a suitable loopback capture device)

## Installation

Open PowerShell in this directory:

```powershell
py -m pip install -r requirements.txt
py -m playwright install chromium
```

Check FFmpeg:

```powershell
ffmpeg -version
```

## Run

```powershell
py main.py
```

1. Enter the website URL and click **Open browser**.
2. Log in if needed and navigate to the video.
3. Start playback manually if the website does not autoplay.
4. In the GUI, enter an audio device name if audio capture is desired.
5. Click **Start recording**.
6. Click **Stop and save** when you want to finish.

The recorder has no automatic duration limit. It records until the user presses
**Stop and save** or closes the application and confirms stopping.

## Audio device setup

Click **List devices** in the GUI. FFmpeg lists DirectShow devices in a dialog.
Copy the exact audio capture device name into the Audio device field.

Leave the field blank to record video without audio.

Audio capture availability and device names vary by Windows hardware and drivers.
If no suitable loopback/Stereo Mix device is available, configure an appropriate
Windows audio capture device first.

## Important limitations

- The recorder captures the desktop, not an isolated browser tab. Keep the
  video visible and avoid switching to unrelated windows.
- Desktop recording captures the display resolution and may use substantial
  disk space for long matches.
- Browser automation does not guarantee compatibility with every website.
- DRM or other protected playback may prevent recording. This application does
  not bypass DRM, access controls, or stream protections.
- Use only where you have permission to record and retain the content.

## Troubleshooting

**FFmpeg not found:** Install FFmpeg and add its `bin` directory to PATH, then
restart PowerShell.

**No audio:** Select a valid DirectShow audio capture device using **List devices**.
A normal microphone may record room sound rather than system playback.

**Black video / protected playback:** Some protected playback systems intentionally
prevent capture. This application does not attempt to circumvent those protections.
