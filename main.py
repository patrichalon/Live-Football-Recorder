from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from browser_manager import BrowserManager
from recorder import Recorder, RecorderError

import os
# Project root directory
PROJECT_DIR = Path(__file__).resolve().parent

# Local FFmpeg directory
FFMPEG_DIR = PROJECT_DIR / "ffmpeg" / "bin"

# Validate FFmpeg installation
FFMPEG_EXE = FFMPEG_DIR / "ffmpeg.exe"

if not FFMPEG_EXE.is_file():
    raise FileNotFoundError(
        f"FFmpeg was not found at: {FFMPEG_EXE}"
    )

# Add local FFmpeg directory to this application's PATH
os.environ["PATH"] = (
    str(FFMPEG_DIR) + os.pathsep + os.environ.get("PATH", "")
)

APP_TITLE = "Football Recorder"


class FootballRecorderApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title(APP_TITLE)
        self.geometry("780x760")
        self.minsize(680, 660)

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
        self.browser_connected = False
        self.browser_operation_pending = False
        self.connected_mode: str | None = None
        self.browser_mode = tk.StringVar(value="launch")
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

        browser_mode = ctk.CTkFrame(self, corner_radius=14)
        browser_mode.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
        browser_mode.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            browser_mode,
            text="Browser mode",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=16, pady=(12, 6), sticky="w")

        self.launch_mode_button = ctk.CTkRadioButton(
            browser_mode,
            text="Launch a new browser",
            variable=self.browser_mode,
            value="launch",
            command=self._update_browser_mode,
        )
        self.launch_mode_button.grid(
            row=0, column=1, padx=10, pady=(12, 6), sticky="w"
        )
        self.connect_mode_button = ctk.CTkRadioButton(
            browser_mode,
            text="Connect to an existing browser",
            variable=self.browser_mode,
            value="connect",
            command=self._update_browser_mode,
        )
        self.connect_mode_button.grid(
            row=0, column=2, padx=(10, 16), pady=(12, 6), sticky="w"
        )

        self.connection_details = ctk.CTkFrame(
            browser_mode, fg_color="transparent"
        )
        self.connection_details.grid(
            row=1, column=0, columnspan=3, padx=16, pady=(0, 12), sticky="ew"
        )
        self.connection_details.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            self.connection_details, text="Debugging address or port"
        ).grid(row=0, column=0, padx=(0, 8), sticky="w")
        self.endpoint_entry = ctk.CTkEntry(
            self.connection_details, placeholder_text="127.0.0.1:9222"
        )
        self.endpoint_entry.insert(0, "127.0.0.1:9222")
        self.endpoint_entry.grid(row=0, column=1, sticky="ew")
        self.connection_help = ctk.CTkLabel(
            self.connection_details,
            text=(
                "Start Chrome with --remote-debugging-port=9222 before connecting. "
                "Keep the debugging endpoint local and trusted."
            ),
            text_color=("gray40", "gray65"),
            wraplength=690,
            justify="left",
        )
        self.connection_help.grid(
            row=1, column=0, columnspan=2, pady=(6, 0), sticky="w"
        )
        self.connection_details.grid_remove()

        website = ctk.CTkFrame(self, corner_radius=14)
        website.grid(row=2, column=0, padx=20, pady=8, sticky="ew")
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

        self.disconnect_button = ctk.CTkButton(
            website,
            text="Disconnect",
            command=self._disconnect_browser,
            width=120,
            fg_color="gray",
            hover_color="gray30",
            state="disabled",
        )
        self.disconnect_button.grid(row=1, column=2, padx=(0, 16), pady=(0, 10))

        settings = ctk.CTkFrame(self, corner_radius=14)
        settings.grid(row=3, column=0, padx=20, pady=8, sticky="ew")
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
        controls.grid(row=4, column=0, padx=20, pady=8, sticky="ew")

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
        status_frame.grid(row=5, column=0, padx=20, pady=(8, 20), sticky="nsew")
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
        note.grid(row=6, column=0, padx=22, pady=(0, 14), sticky="w")
        self._update_browser_mode()

    def _log(self, message: str) -> None:
        self.status_box.insert("end", message + "\n")
        self.status_box.see("end")

    def _update_browser_mode(self) -> None:
        connecting = self.browser_mode.get() == "connect"
        if connecting:
            self.connection_details.grid()
            self.open_button.configure(text="Connect to browser")
        else:
            self.connection_details.grid_remove()
            self.open_button.configure(text="Open browser")

        endpoint_state = (
            "normal"
            if connecting and not self.browser_connected and not self.browser_operation_pending
            else "disabled"
        )
        self.endpoint_entry.configure(state=endpoint_state)
        mode_state = (
            "disabled"
            if self.browser_connected or self.browser_operation_pending
            else "normal"
        )
        self.launch_mode_button.configure(state=mode_state)
        self.connect_mode_button.configure(state=mode_state)
        if self.browser_open:
            self.open_button.configure(text="Navigate")

    def _open_browser(self) -> None:
        url = self.url_entry.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showerror("Invalid URL", "Enter a URL beginning with http:// or https://.")
            return

        self.open_button.configure(state="disabled")
        self.browser_operation_pending = True
        self._update_browser_mode()
        if self.browser_open:
            self._log("Navigating the selected browser page...")
            self.browser_commands.put(("navigate", url))
        elif self.browser_mode.get() == "connect":
            self._log("Connecting to the existing Chrome browser...")
            self.browser_commands.put(
                ("connect", (self.endpoint_entry.get().strip(), url))
            )
        else:
            self._log("Launching Chromium...")
            self.browser_commands.put(("launch", url))

    def _disconnect_browser(self) -> None:
        if not self.browser_connected:
            return

        if self.connected_mode == "launch":
            title = "Close application browser"
            prompt = "Close the Chromium browser launched by this application?"
        else:
            title = "Disconnect from Chrome"
            prompt = "Disconnect from Chrome? The manually opened browser will stay open."
        if not messagebox.askyesno(title, prompt):
            return

        self.open_button.configure(state="disabled")
        self.disconnect_button.configure(state="disabled")
        if self.connected_mode == "launch":
            self._log("Closing the application browser...")
        else:
            self._log("Disconnecting; Chrome will remain open...")
        self.browser_commands.put(("close", self.connected_mode))

    def _show_page_picker(self, pages: list[str], url: str) -> None:
        picker = ctk.CTkToplevel(self)
        picker.title("Select a browser page")
        picker.geometry("620x190")
        picker.transient(self)
        picker.grab_set()

        ctk.CTkLabel(
            picker,
            text="Choose the Chrome page to use:",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(padx=18, pady=(18, 8), anchor="w")
        page_menu = ctk.CTkOptionMenu(picker, values=pages, width=570)
        page_menu.set(pages[0])
        page_menu.pack(padx=18, pady=6, fill="x")

        buttons = ctk.CTkFrame(picker, fg_color="transparent")
        buttons.pack(padx=18, pady=(8, 16), fill="x")

        def select_page() -> None:
            page_index = pages.index(page_menu.get())
            self._log("Using the selected Chrome page...")
            self.browser_commands.put(("select_page", (page_index, url)))
            picker.destroy()

        def cancel() -> None:
            picker.destroy()
            self.browser_commands.put(("close", "connect"))

        ctk.CTkButton(
            buttons, text="Use selected page", command=select_page
        ).pack(side="left")
        ctk.CTkButton(
            buttons,
            text="Cancel",
            command=cancel,
            fg_color="gray",
            hover_color="gray30",
        ).pack(side="right")
        picker.protocol("WM_DELETE_WINDOW", cancel)

    def _browser_worker(self) -> None:
        while True:
            command, payload = self.browser_commands.get()
            try:
                if command == "launch":
                    self.browser_manager.launch_browser(payload)
                    self.browser_events.put(
                        ("opened", ("launch", "Application-launched browser opened."))
                    )
                elif command == "connect":
                    endpoint, url = payload
                    pages = self.browser_manager.connect_to_existing_browser(endpoint)
                    if len(pages) == 1:
                        self.browser_manager.select_page(0, url)
                        self.browser_events.put(
                            ("opened", ("connect", "Connected to the existing Chrome page."))
                        )
                    else:
                        self.browser_events.put(
                            ("page_choices", (pages, url))
                        )
                elif command == "select_page":
                    page_index, url = payload
                    self.browser_manager.select_page(page_index, url)
                    self.browser_events.put(
                        ("opened", ("connect", "Connected to the selected Chrome page."))
                    )
                elif command == "navigate":
                    self.browser_manager.navigate(payload)
                    self.browser_events.put(("navigated", "Browser page navigated."))
                elif command == "close":
                    self.browser_manager.close()
                    if payload == "launch":
                        message = "Application-launched browser closed."
                    else:
                        message = "Disconnected from Chrome; its browser window remains open."
                    self.browser_events.put(("closed", message))
                elif command == "shutdown":
                    self.browser_manager.close()
                    return
            except Exception as exc:
                disconnected = command in ("select_page", "close", "shutdown")
                message = str(exc)
                if command == "select_page":
                    try:
                        self.browser_manager.close()
                    except Exception as close_error:
                        message += f"\nCould not clean up the browser connection: {close_error}"
                self.browser_events.put(("error", (message, disconnected)))
                if command == "shutdown":
                    return

    def _poll_browser_events(self) -> None:
        try:
            while True:
                event, data = self.browser_events.get_nowait()
                if event == "opened":
                    mode, message = data
                    self._log(message)
                    self.browser_operation_pending = False
                    self.browser_open = True
                    self.browser_connected = True
                    self.connected_mode = mode
                    self.start_button.configure(state="normal")
                    self.open_button.configure(state="normal", text="Navigate")
                    self.disconnect_button.configure(
                        state="normal",
                        text="Close browser" if mode == "launch" else "Disconnect",
                    )
                    self._update_browser_mode()
                elif event == "page_choices":
                    pages, url = data
                    self.browser_operation_pending = False
                    self.browser_connected = True
                    self.connected_mode = "connect"
                    self._log("Connected. Select which open Chrome page to use.")
                    self._show_page_picker(pages, url)
                elif event == "navigated":
                    self.browser_operation_pending = False
                    self._log(data)
                    self.open_button.configure(state="normal", text="Navigate")
                elif event == "closed":
                    self._log(data)
                    self.browser_operation_pending = False
                    self.browser_open = False
                    self.browser_connected = False
                    self.connected_mode = None
                    self.start_button.configure(state="disabled")
                    self.open_button.configure(state="normal")
                    self.disconnect_button.configure(state="disabled", text="Disconnect")
                    self._update_browser_mode()
                elif event == "error":
                    message, disconnected = data
                    self.browser_operation_pending = False
                    self._log(f"Browser error: {message}")
                    if disconnected:
                        self.browser_open = False
                        self.browser_connected = False
                        self.connected_mode = None
                        self.start_button.configure(state="disabled")
                        self.disconnect_button.configure(state="disabled")
                    self.open_button.configure(state="normal")
                    self._update_browser_mode()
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

        self.browser_commands.put(("shutdown", None))
        self.destroy()


if __name__ == "__main__":
    app = FootballRecorderApp()
    app.mainloop()
