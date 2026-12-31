# Football Recorder

A small Windows desktop application for recording authorized browser playback.
It uses Playwright to launch Chromium or connect to an existing Chrome session,
and FFmpeg to capture the desktop video and an optional Windows audio-capture
device.

## Project structure

```text
football_recorder/
├── main.py               # CustomTkinter GUI and application orchestration
├── browser_manager.py    # Persistent Chromium session and navigation
├── recorder.py           # FFmpeg desktop/audio recording lifecycle
├── ffmpeg/bin/ffmpeg.exe # Bundled FFmpeg executable
├── requirements.txt      # Python dependencies
└── README.md
```

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- The separately bundled FFmpeg executable at `ffmpeg/bin/ffmpeg.exe`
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
.\ffmpeg\bin\ffmpeg.exe -version
```

## Run

```powershell
py main.py
```

1. Choose a browser mode before opening the browser.
2. Enter the website URL and open or connect to the browser.
3. Log in if needed and navigate to the video.
4. Start playback manually if the website does not autoplay.
5. In the GUI, enter an audio device name if audio capture is desired.
6. Click **Start recording**.
7. Click **Stop and save** when you want to finish.

The recorder has no automatic duration limit. It records until the user presses
**Stop and save** or closes the application and confirms stopping.

## Browser modes

**Launch a new browser** starts an application-managed Chromium session using
the persistent `browser_profile` directory. Closing it from the application
closes that browser.

**Connect to an existing browser** attaches to an already running Chrome
instance through its Chrome DevTools Protocol (CDP) endpoint. Chrome must be
started with remote debugging enabled before connecting. For example, on
Windows, start Chrome from a terminal with:

```powershell
chrome.exe --remote-debugging-port=9222
```

If needed, enter the debugging address or port in the GUI; it defaults to
`127.0.0.1:9222`. When Chrome has multiple open pages, choose the page the
application should navigate. The application connects to that existing browser
session rather than launching another one. Using **Disconnect** disconnects the
application without closing your Chrome window.

Chrome's debugging endpoint grants powerful control over that browser session.
Keep it bound to the local machine and expose it only to trusted local
applications; do not expose the debugging port to the public network.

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

**FFmpeg not found:** Verify that `ffmpeg\bin\ffmpeg.exe` exists in the project
directory. It is bundled separately and is not installed through `requirements.txt`.

**No audio:** Select a valid DirectShow audio capture device using **List devices**.
A normal microphone may record room sound rather than system playback.

**Black video / protected playback:** Some protected playback systems intentionally
prevent capture. This application does not attempt to circumvent those protections.
