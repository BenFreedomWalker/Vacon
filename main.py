import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


AUDIO_BITRATES = (16, 24, 32, 48, 64, 96, 128, 160, 192, 224, 256, 320)
VIDEO_BITRATE_PERCENTAGES = (10, 25, 50, 75, 100, 125, 150)
VIDEO_FORMATS = {"mp4", "mkv", "mov", "avi", "webm"}
AUDIO_INPUT_EXTENSIONS = {
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".opus", ".wma", ".aac"
}


class UltimateConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Ultimate Media Converter")
        self.root.geometry("1000x600")
        self.root.resizable(True, True)

        self.file_paths = []
        self.output_format = tk.StringVar(value="mp3")
        self.video_codec = tk.StringVar(value="libx264 (AVC)")
        self.audio_codec = tk.StringVar(value="aac")
        self.resolution = tk.StringVar(value="Original")
        self.advanced_mode = tk.BooleanVar(value=False)

        # Simple mode uses a bitrate-list index for audio and CRF for video.
        self.quality_linked = tk.IntVar(value=6)
        self.quality_video_percent = tk.IntVar(value=50)
        self.quality_audio_bitrate = tk.IntVar(value=128)

        self.bass_boost = tk.BooleanVar(value=False)
        self.cover_image_path = tk.StringVar(value="")
        self.log_queue = queue.Queue()
        self._snapping = False
        self._last_format_was_video = self.output_format.get() in VIDEO_FORMATS

        self.create_layout()
        self.root.after(100, self.process_log_queue)
        self.check_format_selection()
        self.update_labels()

    def create_layout(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="How to Use", command=self.show_help)
        help_menu.add_command(label="About Author", command=self.show_about)

        self.paned_window = tk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned_window.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.frame_left = tk.Frame(self.paned_window)
        self.paned_window.add(self.frame_left, minsize=400)

        frame_files = tk.LabelFrame(
            self.frame_left, text="File Selection", padx=5, pady=5
        )
        frame_files.pack(fill="x", padx=5, pady=2)
        tk.Button(
            frame_files, text="Select Media Files",
            command=self.select_files, bg="#dddddd"
        ).pack(fill="x")
        self.lbl_file_count = tk.Label(
            frame_files, text="No files selected", fg="blue",
            font=("Arial", 8)
        )
        self.lbl_file_count.pack(pady=2)

        frame_settings = tk.LabelFrame(
            self.frame_left, text="Conversion Settings", padx=5, pady=5
        )
        frame_settings.pack(fill="x", padx=5, pady=2)

        tk.Label(frame_settings, text="Format:").grid(
            row=0, column=0, sticky="w"
        )
        self.format_cb = ttk.Combobox(
            frame_settings, textvariable=self.output_format,
            values=[
                "mp3", "ogg", "opus", "wav", "m4a", "flac",
                "webm", "mp4", "mkv", "mov", "avi"
            ],
            state="readonly", width=12
        )
        self.format_cb.grid(row=0, column=1, sticky="w", padx=2)
        self.format_cb.bind("<<ComboboxSelected>>", self.on_format_change)

        self.frame_video_codec = tk.Frame(frame_settings)
        self.frame_video_codec.grid(
            row=1, column=0, columnspan=2, sticky="ew"
        )
        tk.Label(self.frame_video_codec, text="V.Codec:").pack(side="left")
        self.codec_cb = ttk.Combobox(
            self.frame_video_codec, textvariable=self.video_codec,
            values=[
                "libx264 (AVC)", "libx265 (HEVC)",
                "libaom-av1 (AV1)", "libsvtav1 (SVT-AV1)", "libvpx-vp9"
            ],
            state="readonly", width=15
        )
        self.codec_cb.pack(side="left", padx=2)

        self.frame_audio_codec = tk.Frame(frame_settings)
        self.frame_audio_codec.grid(
            row=2, column=0, columnspan=2, sticky="ew"
        )
        tk.Label(self.frame_audio_codec, text="A.Codec:").pack(side="left")
        self.acodec_cb = ttk.Combobox(
            self.frame_audio_codec, textvariable=self.audio_codec,
            values=[
                "aac", "libmp3lame (MP3)", "libopus (Opus)",
                "libvorbis (Ogg)", "flac"
            ],
            state="readonly", width=15
        )
        self.acodec_cb.pack(side="left", padx=2)

        self.frame_res = tk.Frame(frame_settings)
        self.frame_res.grid(
            row=3, column=0, columnspan=2, sticky="ew"
        )
        tk.Label(self.frame_res, text="Res:").pack(side="left")
        self.res_cb = ttk.Combobox(
            self.frame_res, textvariable=self.resolution,
            values=["Original", "4K", "1080p", "720p", "480p", "360p"],
            state="readonly", width=12
        )
        self.res_cb.pack(side="left", padx=2)

        self.frame_cover = tk.Frame(frame_settings)
        self.frame_cover.grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=2
        )
        self.btn_cover = tk.Button(
            self.frame_cover, text="Cover Img",
            command=self.select_cover_image, state="disabled",
            font=("Arial", 8)
        )
        self.btn_cover.pack(side="left", fill="x", expand=True)
        self.lbl_cover = tk.Label(
            self.frame_cover, text="None", fg="gray", font=("Arial", 7)
        )
        self.lbl_cover.pack(side="left", padx=2)

        frame_quality = tk.LabelFrame(
            self.frame_left, text="Quality Control", padx=5, pady=5
        )
        frame_quality.pack(fill="x", padx=5, pady=2)
        tk.Checkbutton(
            frame_quality, text="Advanced Mode (Bitrate %)",
            variable=self.advanced_mode, command=self.toggle_advanced,
            font=("Arial", 8)
        ).pack(anchor="w")

        self.frame_simple = tk.Frame(frame_quality)
        self.frame_simple.pack(fill="x")
        self.lbl_simple_title = tk.Label(
            self.frame_simple, text="Audio Bitrate:"
        )
        self.lbl_simple_title.pack(side="left")
        self.slider_simple = tk.Scale(
            self.frame_simple, from_=0, to=len(AUDIO_BITRATES) - 1,
            orient="horizontal", variable=self.quality_linked,
            length=150, showvalue=0, command=self.on_simple_slider
        )
        self.slider_simple.pack(side="left", padx=2)
        self.lbl_simple_info = tk.Label(
            self.frame_simple, text="128k", fg="gray", width=7
        )
        self.lbl_simple_info.pack(side="left")

        self.frame_advanced = tk.Frame(frame_quality)

        f_vid = tk.Frame(self.frame_advanced)
        f_vid.pack(fill="x")
        tk.Label(f_vid, text="V.Bitrate %:").pack(side="left")
        self.slider_vid = tk.Scale(
            f_vid, from_=10, to=150, resolution=1,
            orient="horizontal", variable=self.quality_video_percent,
            length=100, showvalue=0, command=self.on_video_percent_change
        )
        self.slider_vid.pack(side="left", padx=2)
        self.lbl_vid_info = tk.Label(
            f_vid, text="50%", fg="darkgreen", width=6
        )
        self.lbl_vid_info.pack(side="left")

        f_aud = tk.Frame(self.frame_advanced)
        f_aud.pack(fill="x", pady=2)
        tk.Label(f_aud, text="A.Bitrate:").pack(side="left")
        self.slider_aud = tk.Scale(
            f_aud, from_=16, to=320, resolution=1,
            orient="horizontal", variable=self.quality_audio_bitrate,
            length=100, showvalue=0, command=self.on_audio_bitrate_change
        )
        self.slider_aud.pack(side="left", padx=2)
        self.lbl_aud_info = tk.Label(
            f_aud, text="128k", fg="darkgreen", width=6
        )
        self.lbl_aud_info.pack(side="left")

        frame_other = tk.LabelFrame(
            self.frame_left, text="Audio Filters", padx=5, pady=5
        )
        frame_other.pack(fill="x", padx=5, pady=2)
        tk.Checkbutton(
            frame_other, text="Bass Boost", variable=self.bass_boost,
            font=("Arial", 8)
        ).pack(anchor="w")

        frame_action = tk.Frame(self.frame_left, padx=5, pady=5)
        frame_action.pack(fill="x")
        self.btn_convert = tk.Button(
            frame_action, text="Start Conversion",
            command=self.start_conversion, bg="#4CAF50", fg="white",
            font=("Arial", 10, "bold")
        )
        self.btn_convert.pack(fill="x")
        self.progress = ttk.Progressbar(
            frame_action, orient="horizontal", mode="determinate"
        )
        self.progress.pack(fill="x", pady=(5, 0))
        self.status_label = tk.Label(
            frame_action, text="Ready", font=("Arial", 8)
        )
        self.status_label.pack(pady=2)

        self.frame_right = tk.Frame(self.paned_window)
        self.paned_window.add(self.frame_right, minsize=300)
        frame_log = tk.LabelFrame(
            self.frame_right, text="FFmpeg Output Log", padx=5, pady=5
        )
        frame_log.pack(fill="both", expand=True)
        self.log_text = scrolledtext.ScrolledText(
            frame_log, state="disabled", font=("Consolas", 8)
        )
        self.log_text.pack(fill="both", expand=True)

    @staticmethod
    def nearest_value(value, choices):
        return min(choices, key=lambda item: abs(item - value))

    def on_simple_slider(self, value):
        if self._snapping:
            return
        if self.output_format.get() not in VIDEO_FORMATS:
            index = self.nearest_value(
                int(float(value)), range(len(AUDIO_BITRATES))
            )
            if index != self.quality_linked.get():
                self._snapping = True
                self.quality_linked.set(index)
                self.slider_simple.set(index)
                self._snapping = False
        self.update_labels()

    def on_audio_bitrate_change(self, value):
        if self._snapping:
            return
        snapped = self.nearest_value(int(float(value)), AUDIO_BITRATES)
        if snapped != self.quality_audio_bitrate.get():
            self._snapping = True
            self.quality_audio_bitrate.set(snapped)
            self.slider_aud.set(snapped)
            self._snapping = False
        self.update_labels()

    def on_video_percent_change(self, value):
        if self._snapping:
            return
        snapped = self.nearest_value(
            int(float(value)), VIDEO_BITRATE_PERCENTAGES
        )
        if snapped != self.quality_video_percent.get():
            self._snapping = True
            self.quality_video_percent.set(snapped)
            self.slider_vid.set(snapped)
            self._snapping = False
        self.update_labels()

    def show_help(self):
        help_win = tk.Toplevel(self.root)
        help_win.title("Help")
        help_win.geometry("600x500")
        txt = scrolledtext.ScrolledText(
            help_win, wrap=tk.WORD, font=("Arial", 9)
        )
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        txt.insert(tk.END, """ULTIMATE MEDIA CONVERTER - HELP

WHAT THIS TOOL CAN DO:
1. Video to Audio: Extract sound from videos.
2. Audio to Audio: Convert between audio formats.
3. Video to Video: Convert containers and codecs, including SVT-AV1.
4. Audio to Video: Create a video using a cover image or black screen.

HOW TO USE:
1. Select one or more media files.
2. Choose the output format and, for video, codecs and resolution.
3. For audio-to-video conversion, optionally select a cover image.
4. Choose Simple or Advanced quality mode and start conversion.

QUALITY CONTROL:

SIMPLE MODE:
- Audio output: choose from standard bitrates, from 16 kbps to 320 kbps.
- Video output: the slider controls CRF (51 = lower quality, 18 = higher quality).

ADVANCED MODE:
- Video bitrate: percentage of the source bitrate, snapped to
  10%, 25%, 50%, 75%, 100%, 125%, or 150%.
- Audio bitrate: snapped to standard values:
  16, 24, 32, 48, 64, 96, 128, 160, 192, 224, 256, or 320 kbps.

AUDIO FILTER:
- Bass Boost applies a bass enhancement filter.
""")
        txt.config(state="disabled")

    def show_about(self):
        messagebox.showinfo(
            "About", "Ultimate Media Converter V4.1\nCreated by AI Assistant"
        )

    def toggle_advanced(self):
        if self.advanced_mode.get():
            self.frame_simple.pack_forget()
            self.frame_advanced.pack(fill="x")
        else:
            self.frame_advanced.pack_forget()
            self.frame_simple.pack(fill="x")
        self.update_labels()

    def update_labels(self, event=None):
        if self.advanced_mode.get():
            self.lbl_vid_info.config(
                text=f"{self.quality_video_percent.get()}%"
            )
            self.lbl_aud_info.config(
                text=f"{self.quality_audio_bitrate.get()}k"
            )
            return

        if self.output_format.get() not in VIDEO_FORMATS:
            index = max(0, min(
                len(AUDIO_BITRATES) - 1, self.quality_linked.get()
            ))
            self.lbl_simple_title.config(text="Audio Bitrate:")
            self.lbl_simple_info.config(
                text=f"{AUDIO_BITRATES[index]}k"
            )
        else:
            crf = int(51 - (self.quality_linked.get() / 100) * 33)
            self.lbl_simple_title.config(text="Video CRF:")
            self.lbl_simple_info.config(text=str(crf))

    def on_format_change(self, event=None):
        is_video = self.output_format.get() in VIDEO_FORMATS
        if is_video != self._last_format_was_video:
            self.quality_linked.set(80 if is_video else 6)
        self._last_format_was_video = is_video
        self.check_format_selection()
        self.update_labels()

    def check_format_selection(self):
        fmt = self.output_format.get()
        if fmt in VIDEO_FORMATS:
            self.frame_video_codec.grid(
                row=1, column=0, columnspan=2, sticky="ew"
            )
            self.frame_audio_codec.grid(
                row=2, column=0, columnspan=2, sticky="ew"
            )
            self.frame_res.grid(
                row=3, column=0, columnspan=2, sticky="ew"
            )
            self.btn_cover.config(state="normal")
            if fmt == "webm":
                self.video_codec.set("libvpx-vp9")
                self.audio_codec.set("libopus (Opus)")
            else:
                self.video_codec.set("libx264 (AVC)")
                self.audio_codec.set("aac")
            self.slider_simple.config(
                from_=0, to=100, resolution=1
            )
            if self.quality_linked.get() > 100:
                self.quality_linked.set(80)
        else:
            self.frame_video_codec.grid_forget()
            self.frame_audio_codec.grid_forget()
            self.frame_res.grid_forget()
            self.btn_cover.config(state="disabled")
            self.cover_image_path.set("")
            self.lbl_cover.config(text="None")
            self.slider_simple.config(
                from_=0, to=len(AUDIO_BITRATES) - 1, resolution=1
            )
            self.quality_linked.set(6)

    def select_cover_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Cover Image",
            filetypes=[
                ("Images", "*.jpg *.jpeg *.png *.bmp"),
                ("All", "*.*")
            ]
        )
        if file_path:
            self.cover_image_path.set(file_path)
            self.lbl_cover.config(
                text=os.path.basename(file_path)[:10] + "...",
                fg="green"
            )

    def append_log(self, message):
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

    def process_log_queue(self):
        try:
            while True:
                self.append_log(self.log_queue.get_nowait())
        except queue.Empty:
            pass
        self.root.after(100, self.process_log_queue)

    def select_files(self):
        files = filedialog.askopenfilenames(
            title="Select Files",
            filetypes=[
                ("Media", "*.mp4 *.mkv *.mp3 *.wav *.avi *.mov *.flac *.ogg"),
                ("All", "*.*")
            ]
        )
        if files:
            self.file_paths = list(files)
            self.lbl_file_count.config(
                text=f"{len(self.file_paths)} files"
            )

    def get_resolution_scale(self):
        return {
            "Original": None,
            "4K": "3840:2160",
            "1080p": "1920:1080",
            "720p": "1280:720",
            "480p": "854:480",
            "360p": "640:360"
        }.get(self.resolution.get())

    def get_source_video_bitrate(self, filepath):
        try:
            cmd = [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=bit_rate",
                "-of", "default=noprint_wrappers=1:nokey=1", filepath
            ]
            result = subprocess.run(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, check=False
            )
            if result.stdout.strip():
                return int(result.stdout.strip())
        except (OSError, ValueError):
            pass
        return None

    def get_simple_audio_bitrate(self):
        index = max(0, min(
            len(AUDIO_BITRATES) - 1, self.quality_linked.get()
        ))
        return AUDIO_BITRATES[index]

    def get_ffmpeg_command(self, input_path, output_path):
        fmt = self.output_format.get().lower()
        cmd = ["ffmpeg", "-y"]
        input_ext = os.path.splitext(input_path)[1].lower()
        is_audio_input = input_ext in AUDIO_INPUT_EXTENSIONS

        if fmt in VIDEO_FORMATS:
            cover = self.cover_image_path.get()
            if is_audio_input:
                if cover and os.path.exists(cover):
                    cmd.extend(["-loop", "1", "-i", cover])
                else:
                    cmd.extend([
                        "-f", "lavfi", "-i",
                        "color=c=black:s=1920x1080:d=600"
                    ])
                cmd.extend(["-i", input_path, "-map", "0:v", "-map", "1:a", "-shortest"])
            else:
                cmd.extend(["-i", input_path, "-map", "0"])

            codec_name = self.video_codec.get().split(" ")[0]
            cmd.extend(["-c:v", codec_name])
            if codec_name == "libsvtav1":
                # SVT-AV1 uses numeric presets (0 = slowest, 13 = fastest).
                cmd.extend(["-preset", "8"])
            else:
                cmd.extend(["-preset", "fast"])

            if self.advanced_mode.get():
                percent = self.quality_video_percent.get()
                source_bitrate = self.get_source_video_bitrate(input_path)
                if source_bitrate:
                    target = max(1, int(source_bitrate * percent / 100) // 1000)
                    cmd.extend(["-b:v", f"{target}k"])
                else:
                    cmd.extend(["-b:v", "5000k"])
            else:
                value = self.quality_linked.get()
                crf = int(51 - (value / 100) * 33)
                cmd.extend(["-crf", str(crf)])

            scale = self.get_resolution_scale()
            if scale:
                cmd.extend(["-vf", f"scale={scale}"])

            audio_codec = self.audio_codec.get().split(" ")[0]
            bitrate = (
                self.quality_audio_bitrate.get()
                if self.advanced_mode.get()
                else self.get_simple_audio_bitrate()
            )
            if self.bass_boost.get():
                cmd.extend(["-af", "bass=g=10"])
            cmd.extend(["-c:a", audio_codec, "-b:a", f"{bitrate}k"])
            if fmt == "mp4":
                cmd.extend(["-movflags", "+faststart"])
        else:
            cmd.extend(["-i", input_path])
            if self.bass_boost.get():
                cmd.extend(["-af", "bass=g=10"])

            bitrate = (
                self.quality_audio_bitrate.get()
                if self.advanced_mode.get()
                else self.get_simple_audio_bitrate()
            )

            audio_codec = {
                "mp3": "libmp3lame",
                "ogg": "libvorbis",
                "opus": "libopus",
                "m4a": "aac",
                "flac": "flac",
                "wav": "pcm_s16le"
            }.get(fmt, "libmp3lame")

            if fmt in {"flac", "wav"}:
                cmd.extend(["-codec:a", audio_codec])
            else:
                cmd.extend([
                    "-codec:a", audio_codec, "-b:a", f"{bitrate}k"
                ])

        cmd.append(output_path)
        return cmd

    def start_conversion(self):
        if not self.file_paths:
            messagebox.showwarning(
                "No Files", "Please select files first."
            )
            return

        self.btn_convert.config(state="disabled")
        self.progress.config(value=0)
        self.log_text.config(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state="disabled")

        # Snapshot the selected files; settings remain available to the
        # existing command builder while the worker processes the batch.
        files = list(self.file_paths)
        threading.Thread(
            target=self.process_files, args=(files,), daemon=True
        ).start()

    def process_files(self, files):
        total_files = len(files)
        success_count = 0

        for index, input_file in enumerate(files):
            self.log_queue.put(f"--- {os.path.basename(input_file)} ---")
            self.root.after(
                0,
                lambda name=os.path.basename(input_file):
                    self.status_label.config(text=f"Processing {name}...")
            )
            output_file = (
                os.path.splitext(input_file)[0]
                + "." + self.output_format.get()
            )
            try:
                command = self.get_ffmpeg_command(input_file, output_file)
                process = subprocess.Popen(
                    command, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, universal_newlines=True,
                    bufsize=1
                )
                if process.stdout:
                    for line in process.stdout:
                        if any(term in line for term in (
                            "Duration", "time=", "Error"
                        )):
                            self.log_queue.put(line.strip())
                process.wait()
                if process.returncode == 0:
                    success_count += 1
                else:
                    self.log_queue.put(
                        f"FFmpeg exited with code {process.returncode}"
                    )
            except Exception as error:
                self.log_queue.put(f"Error: {error}")

            progress_value = int(((index + 1) / total_files) * 100)
            self.root.after(
                0, lambda value=progress_value:
                    self.progress.config(value=value)
            )

        self.root.after(
            0, lambda count=success_count, total=total_files:
                self.finish_conversion(count, total)
        )

    def finish_conversion(self, success_count, total_files):
        self.status_label.config(text="Done")
        self.btn_convert.config(state="normal")
        messagebox.showinfo(
            "Done",
            f"Converted {success_count}/{total_files} files."
        )


if __name__ == "__main__":
    root = tk.Tk()
    app = UltimateConverterApp(root)
    root.mainloop()
