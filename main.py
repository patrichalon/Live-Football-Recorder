from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from browser_manager import BrowserManager
from recorder import Recorder, RecorderError


APP_TITLE = "Football Recorder"


class FootballRecorderApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title(APP_TITLE)
        self.geometry("760x590")
        self.minsize(680, 520)

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.browser_manager = BrowserManager()
        self.recorder = Recorder()
        self.browser_commands: queue.Queue = queue.Queue()
        self.browser_events: queue.Queue = queue.Queue()
        self.browser_thread = threading.Thread(
            target=self._browser_worker,
            daemon=True,
        )
        self.browser_thread.start()

        self.browser_open = False
        self.recording = False
        self.output_dir = Path("recordings").resolve()

        self._build_ui()
        self._poll_browser_events()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self, corner_radius=14)
        header.grid(row=0, column=0, padx=20, pady=(20, 12), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Football Recorder",
            font=ctk.CTkFont(size=25, weight="bold"),
        ).grid(row=0, column=0, padx=18, pady=(16, 2), sticky="w")

        ctk.CTkLabel(
            header,
            text="Record authorized browser playback with desktop audio.",
            text_color=("gray35", "gray70"),
        ).grid(row=1, column=0, padx=18, pady=(0, 16), sticky="w")

        website = ctk.CTkFrame(self, corner_radius=14)
        website.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
        website.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            website, text="Website URL",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=16, pady=(14, 4), sticky="w")

        self.url_entry = ctk.CTkEntry(
            website,
            placeholder_text="https://example.com/video",
            height=38,
        )
        self.url_entry.grid(row=1, column=0, padx=16, pady=(0, 10), sticky="ew")

        self.open_button = ctk.CTkButton(
            website,
            text="Open browser",
            command=self._open_browser,
            width=140,
        )
        self.open_button.grid(row=1, column=1, padx=(0, 16), pady=(0, 10))

        settings = ctk.CTkFrame(self, corner_radius=14)
        settings.grid(row=2, column=0, padx=20, pady=8, sticky="ew")
        settings.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            settings, text="Recording settings",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, columnspan=3, padx=16, pady=(14, 8), sticky="w")

        ctk.CTkLabel(settings, text="Audio device").grid(
            row=1, column=0, padx=16, pady=6, sticky="w"
        )
        self.audio_entry = ctk.CTkEntry(
            settings,
            placeholder_text='Exact FFmpeg device name, e.g. audio="Stereo Mix"',
        )
        self.audio_entry.grid(row=1, column=1, padx=8, pady=6, sticky="ew")

        self.devices_button = ctk.CTkButton(
            settings,
            text="List devices",
            command=self._list_audio_devices,
            width=110,
            fg_color="gray",
            hover_color="gray30",
        )
        self.devices_button.grid(row=1, column=2, padx=(8, 16), pady=6)

        ctk.CTkLabel(settings, text="Save folder").grid(
            row=2, column=0, padx=16, pady=6, sticky="w"
        )
        self.folder_label = ctk.CTkLabel(
            settings,
            text=str(self.output_dir),
            anchor="w",
            text_color=("gray35", "gray70"),
        )
        self.folder_label.grid(row=2, column=1, padx=8, pady=6, sticky="ew")

        ctk.CTkButton(
            settings,
            text="Browse",
            command=self._choose_folder,
            width=110,
            fg_color="gray",
            hover_color="gray30",
        ).grid(row=2, column=2, padx=(8, 16), pady=6)

        ctk.CTkLabel(settings, text="FPS").grid(
            row=3, column=0, padx=16, pady=(6, 14), sticky="w"
        )
        self.fps_menu = ctk.CTkOptionMenu(
            settings,
            values=["24", "30", "60"],
            width=100,
        )
        self.fps_menu.set("30")
        self.fps_menu.grid(row=3, column=1, padx=8, pady=(6, 14), sticky="w")

        controls = ctk.CTkFrame(self, corner_radius=14)
        controls.grid(row=3, column=0, padx=20, pady=8, sticky="ew")

        self.start_button = ctk.CTkButton(
            controls,
            text="Start recording",
            command=self._start_recording,
            height=42,
            state="disabled",
        )
        self.start_button.grid(row=0, column=0, padx=16, pady=16, sticky="ew")

        self.stop_button = ctk.CTkButton(
            controls,
            text="Stop and save",
            command=self._stop_recording,
            height=42,
            fg_color="#b33a3a",
            hover_color="#8f2929",
            state="disabled",
        )
        self.stop_button.grid(row=0, column=1, padx=16, pady=16, sticky="ew")

        controls.grid_columnconfigure((0, 1), weight=1)

        status_frame = ctk.CTkFrame(self, corner_radius=14)
        status_frame.grid(row=4, column=0, padx=20, pady=(8, 20), sticky="nsew")
        status_frame.grid_columnconfigure(0, weight=1)
        status_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            status_frame,
            text="Status",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=16, pady=(14, 6), sticky="w")

        self.status_box = ctk.CTkTextbox(status_frame, height=105, wrap="word")
        self.status_box.grid(row=1, column=0, padx=16, pady=(0, 14), sticky="nsew")
        self._log("Ready. Enter a website URL and open the browser.")

        note = ctk.CTkLabel(
            self,
            text="Recording captures the desktop. Keep the video visible; protected playback may not be recordable.",
            text_color=("gray40", "gray65"),
            wraplength=700,
        )
        note.grid(row=5, column=0, padx=22, pady=(0, 14), sticky="w")

    def _log(self, message: str) -> None:
        self.status_box.insert("end", message + "\n")
        self.status_box.see("end")

    def _open_browser(self) -> None:
        url = self.url_entry.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showerror("Invalid URL", "Enter a URL beginning with http:// or https://.")
            return

        self.open_button.configure(state="disabled")
        self._log("Opening Chromium...")
        self.browser_commands.put(("open", url))

    def _browser_worker(self) -> None:
        while True:
            command, payload = self.browser_commands.get()
            try:
                if command == "open":
                    self.browser_manager.open(payload)
                    self.browser_events.put(("opened", "Browser opened. Log in and start the video manually if needed."))
                elif command == "close":
                    self.browser_manager.close()
                    self.browser_events.put(("closed", "Browser closed."))
                    return
            except Exception as exc:
                self.browser_events.put(("error", str(exc)))

    def _poll_browser_events(self) -> None:
        try:
            while True:
                event, message = self.browser_events.get_nowait()
                self._log(message)
                if event == "opened":
                    self.browser_open = True
                    self.start_button.configure(state="normal")
                    self.open_button.configure(state="normal", text="Browser opened")
                elif event == "error":
                    self.open_button.configure(state="normal", text="Open browser")
                    messagebox.showerror("Browser error", message)
        except queue.Empty:
            pass

        if self.winfo_exists():
            self.after(250, self._poll_browser_events)

    def _list_audio_devices(self) -> None:
        try:
            devices = Recorder.list_audio_devices()
            messagebox.showinfo(
                "FFmpeg audio devices",
                devices or "No device listing was returned. Check FFmpeg installation.",
            )
        except RecorderError as exc:
            messagebox.showerror("FFmpeg error", str(exc))

    def _choose_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=str(self.output_dir))
        if selected:
            self.output_dir = Path(selected)
            self.folder_label.configure(text=str(self.output_dir))

    def _start_recording(self) -> None:
        if not self.browser_open:
            messagebox.showwarning("Browser not open", "Open the browser first.")
            return

        audio_device = self.audio_entry.get().strip() or None
        try:
            output_path = self.recorder.start(
                output_dir=self.output_dir,
                fps=int(self.fps_menu.get()),
                audio_device=audio_device,
            )
        except RecorderError as exc:
            messagebox.showerror("Recording error", str(exc))
            self._log(f"Recording failed: {exc}")
            return

        self.recording = True
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self._log(f"Recording started: {output_path}")
        self._log("Recording continues until you press Stop and save.")

    def _stop_recording(self) -> None:
        if not self.recording:
            return

        try:
            output_path = self.recorder.stop()
            self._log(f"Recording saved: {output_path}")
            messagebox.showinfo("Recording saved", f"Saved video:\n{output_path}")
        except RecorderError as exc:
            messagebox.showerror("Stop error", str(exc))
            self._log(f"Stop error: {exc}")
        finally:
            self.recording = False
            self.stop_button.configure(state="disabled")
            if self.browser_open:
                self.start_button.configure(state="normal")

    def _on_close(self) -> None:
        if self.recording:
            if not messagebox.askyesno(
                "Recording in progress",
                "Stop the recording and close the application?",
            ):
                return
            try:
                saved = self.recorder.stop()
                self._log(f"Recording saved: {saved}")
            except RecorderError as exc:
                messagebox.showerror("Recording error", str(exc))

        self.browser_commands.put(("close", None))
        self.destroy()


if __name__ == "__main__":
    app = FootballRecorderApp()
    app.mainloop()
