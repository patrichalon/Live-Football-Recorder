from __future__ import annotations

import subprocess
import time
from datetime import datetime
from pathlib import Path


class RecorderError(RuntimeError):
    pass


class Recorder:
    """Captures the Windows desktop and optional DirectShow audio with FFmpeg."""

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None
        self._output_path: Path | None = None

    @staticmethod
    def _check_ffmpeg() -> None:
        try:
            subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                check=True,
                timeout=10,
            )
        except FileNotFoundError as exc:
            raise RecorderError(
                "FFmpeg was not found. Install FFmpeg and add it to PATH."
            ) from exc
        except (subprocess.SubprocessError, OSError) as exc:
            raise RecorderError(f"Could not run FFmpeg: {exc}") from exc

    @staticmethod
    def list_audio_devices() -> str:
        Recorder._check_ffmpeg()
        result = subprocess.run(
            [
                "ffmpeg",
                "-list_devices", "true",
                "-f", "dshow",
                "-i", "dummy",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        # FFmpeg writes the device list to stderr, including when listing succeeds.
        return result.stderr.strip()

    def start(
        self,
        output_dir: str | Path,
        fps: int = 30,
        audio_device: str | None = None,
    ) -> Path:
        if self.is_recording:
            raise RecorderError("A recording is already in progress.")

        if fps not in (24, 30, 60):
            raise RecorderError("FPS must be 24, 30, or 60.")

        self._check_ffmpeg()

        folder = Path(output_dir)
        folder.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_path = folder / f"football_{stamp}.mp4"

        command = [
            "ffmpeg",
            "-hide_banner",
            "-f", "gdigrab",
            "-framerate", str(fps),
            "-i", "desktop",
        ]

        if audio_device:
            command += [
                "-f", "dshow",
                "-i", f"audio={audio_device}",
            ]

        command += [
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
        ]

        if audio_device:
            command += [
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
            ]

        command += [
            "-movflags", "+faststart",
            "-y",
            str(output_path),
        ]

        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise RecorderError(f"Could not start FFmpeg: {exc}") from exc

        time.sleep(1.5)
        if self._process.poll() is not None:
            self._process = None
            raise RecorderError(
                "FFmpeg exited immediately. Check the audio device name "
                "and whether desktop capture is available."
            )

        self._output_path = output_path
        return output_path

    @property
    def is_recording(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def stop(self) -> Path:
        if self._process is None or self._output_path is None:
            raise RecorderError("There is no active recording.")

        process = self._process
        output_path = self._output_path

        try:
            if process.poll() is None:
                if process.stdin:
                    process.stdin.write(b"q\n")
                    process.stdin.flush()
                    process.stdin.close()
                process.wait(timeout=30)
        except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        finally:
            self._process = None
            self._output_path = None

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RecorderError(
                "FFmpeg did not produce a usable output file. "
                "Check the device configuration and FFmpeg output."
            )

        return output_path
