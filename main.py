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
        self.output_directory = tk.StringVar(value="")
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

        frame_output = tk.Frame(frame_files)
        frame_output.pack(fill="x", pady=(4, 0))
        tk.Label(frame_output, text="Save to:").pack(side="left")
        self.lbl_output_directory = tk.Label(
            frame_output, text="Same as source", fg="gray",
            font=("Arial", 8), anchor="w"
        )
        self.lbl_output_directory.pack(
            side="left", fill="x", expand=True, padx=4
        )
        tk.Button(
            frame_output, text="Choose...", command=self.select_output_directory
        ).pack(side="right")
        tk.Button(
            frame_output, text="Clear", command=self.clear_output_directory
        ).pack(side="right", padx=(0, 3))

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
2. Optionally choose a separate output directory; otherwise files are
   saved beside their source files.
3. Choose the output format and, for video, codecs and resolution.
4. For audio-to-video conversion, optionally select a cover image.
5. Choose Simple or Advanced quality mode and start conversion.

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

    def select_output_directory(self):
        directory = filedialog.askdirectory(
            title="Choose Output Directory",
            mustexist=True
        )
        if directory:
            self.output_directory.set(directory)
            self.lbl_output_directory.config(
                text=directory, fg="green"
            )

    def clear_output_directory(self):
        self.output_directory.set("")
        self.lbl_output_directory.config(
            text="Same as source", fg="gray"
        )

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
                event = self.log_queue.get_nowait()
                kind = event[0]
                if kind == "log":
                    self.append_log(event[1])
                elif kind == "status":
                    self.status_label.config(text=event[1])
                elif kind == "progress":
                    self.progress.config(value=event[1])
                elif kind == "finished":
                    self.finish_conversion(event[1], event[2])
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

    @staticmethod
    def get_resolution_scale(resolution):
        return {
            "Original": None,
            "4K": "3840:2160",
            "1080p": "1920:1080",
            "720p": "1280:720",
            "480p": "854:480",
            "360p": "640:360"
        }.get(resolution)

    def get_source_video_bitrate(self, filepath):
        # Prefer the video stream bitrate, then container bitrate. If both
        # are absent, estimate from file size and duration.
        probes = [
            ["-select_streams", "v:0", "-show_entries", "stream=bit_rate"],
            ["-show_entries", "format=bit_rate"]
        ]
        for options in probes:
            try:
                result = subprocess.run(
                    ["ffprobe", "-v", "error", *options,
                     "-of", "default=noprint_wrappers=1:nokey=1", filepath],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, check=False
                )
                value = result.stdout.strip()
                if value and value.isdigit() and int(value) > 0:
                    return int(value)
            except OSError:
                break
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of",
                 "default=noprint_wrappers=1:nokey=1", filepath],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, check=False
            )
            duration = float(result.stdout.strip())
            if duration > 0:
                return int(os.path.getsize(filepath) * 8 / duration)
        except (OSError, ValueError):
            pass
        return None

    @staticmethod
    def get_simple_audio_bitrate(settings):
        index = max(0, min(
            len(AUDIO_BITRATES) - 1, settings["quality_linked"]
        ))
        return AUDIO_BITRATES[index]

    def get_ffmpeg_command(self, input_path, output_path, settings):
        fmt = settings["output_format"].lower()
        cmd = ["ffmpeg", "-y"]
        input_ext = os.path.splitext(input_path)[1].lower()
        is_audio_input = input_ext in AUDIO_INPUT_EXTENSIONS

        if fmt in VIDEO_FORMATS:
            cover = settings["cover_image_path"]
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
                cmd.extend(["-i", input_path, "-map", "0:v?", "-map", "0:a?"])

            codec_name = settings["video_codec"].split(" ")[0]
            cmd.extend(["-c:v", codec_name])
            if codec_name in {"libx264", "libx265"}:
                cmd.extend(["-preset", "fast"])
            elif codec_name == "libsvtav1":
                # SVT-AV1 uses numeric presets (0 = slowest, 13 = fastest).
                cmd.extend(["-preset", "8"])
            elif codec_name == "libaom-av1":
                cmd.extend(["-cpu-used", "6"])
            elif codec_name == "libvpx-vp9":
                cmd.extend(["-deadline", "good", "-cpu-used", "4"])

            if settings["advanced_mode"]:
                percent = settings["quality_video_percent"]
                source_bitrate = self.get_source_video_bitrate(input_path)
                if source_bitrate:
                    target = max(1, int(source_bitrate * percent / 100) // 1000)
                    cmd.extend(["-b:v", f"{target}k"])
                else:
                    # Use a conservative fallback only when ffprobe cannot
                    # determine any usable source bitrate.
                    cmd.extend(["-b:v", "5000k"])
            else:
                value = settings["quality_linked"]
                crf = int(51 - (value / 100) * 33)
                cmd.extend(["-crf", str(crf)])

            scale = self.get_resolution_scale(settings["resolution"])
            if scale:
                width, height = scale.split(":")
                video_filter = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
                )
                cmd.extend(["-vf", video_filter])

            audio_codec = settings["audio_codec"].split(" ")[0]
            bitrate = (
                settings["quality_audio_bitrate"]
                if settings["advanced_mode"]
                else self.get_simple_audio_bitrate(settings)
            )
            if settings["bass_boost"]:
                cmd.extend(["-af", "bass=g=10"])
            cmd.extend(["-c:a", audio_codec, "-b:a", f"{bitrate}k"])
            if fmt == "mp4":
                cmd.extend(["-movflags", "+faststart"])
        else:
            cmd.extend(["-i", input_path])
            if settings["bass_boost"]:
                cmd.extend(["-af", "bass=g=10"])

            bitrate = (
                settings["quality_audio_bitrate"]
                if settings["advanced_mode"]
                else self.get_simple_audio_bitrate(settings)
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

        settings = {
            "output_format": self.output_format.get(),
            "video_codec": self.video_codec.get(),
            "audio_codec": self.audio_codec.get(),
            "resolution": self.resolution.get(),
            "advanced_mode": self.advanced_mode.get(),
            "quality_linked": self.quality_linked.get(),
            "quality_video_percent": self.quality_video_percent.get(),
            "quality_audio_bitrate": self.quality_audio_bitrate.get(),
            "bass_boost": self.bass_boost.get(),
            "cover_image_path": self.cover_image_path.get(),
            "output_directory": self.output_directory.get(),
        }
        validation_error = self.validate_settings(settings)
        if validation_error:
            messagebox.showerror("Incompatible settings", validation_error)
            return

        self.btn_convert.config(state="disabled")
        self.progress.config(value=0)
        self.log_text.config(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state="disabled")

        output_directory = settings["output_directory"]
        if output_directory and not os.path.isdir(output_directory):
            messagebox.showerror(
                "Invalid output directory",
                "The selected output directory no longer exists."
            )
            return

        files = list(self.file_paths)
        threading.Thread(
            target=self.process_files, args=(files, settings), daemon=True
        ).start()

    @staticmethod
    def validate_settings(settings):
        fmt = settings["output_format"]
        video_codec = settings["video_codec"].split(" ")[0]
        audio_codec = settings["audio_codec"].split(" ")[0]
        if fmt == "webm":
            if video_codec != "libvpx-vp9":
                return "WebM requires the VP9 video codec."
            if audio_codec not in {"libopus", "libvorbis"}:
                return "WebM requires Opus or Vorbis audio."
        elif fmt == "mp4" and audio_codec not in {"aac"}:
            return "MP4 output currently requires AAC audio."
        elif fmt == "avi":
            if video_codec != "libx264":
                return "AVI output currently supports the H.264 video choice only."
            if audio_codec not in {"aac", "libmp3lame"}:
                return "AVI output requires AAC or MP3 audio."
        elif fmt == "mov":
            if video_codec not in {"libx264", "libx265"}:
                return "MOV output currently supports H.264 or HEVC video."
            if audio_codec != "aac":
                return "MOV output currently requires AAC audio."
        return None

    def process_files(self, files, settings):
        total_files = len(files)
        success_count = 0

        for index, input_file in enumerate(files):
            self.log_queue.put(("log", f"--- {os.path.basename(input_file)} ---"))
            self.log_queue.put(("status", f"Processing {os.path.basename(input_file)}..."))
            output_name = (
                os.path.splitext(os.path.basename(input_file))[0]
                + "." + settings["output_format"]
            )
            output_directory = settings["output_directory"]
            output_file = os.path.join(
                output_directory or os.path.dirname(input_file),
                output_name
            )
            if os.path.normcase(os.path.abspath(output_file)) == os.path.normcase(
                os.path.abspath(input_file)
            ):
                stem, extension = os.path.splitext(output_file)
                output_file = f"{stem}_converted{extension}"
            try:
                command = self.get_ffmpeg_command(input_file, output_file, settings)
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
                            self.log_queue.put(("log", line.strip()))
                process.wait()
                if process.returncode == 0:
                    success_count += 1
                else:
                    self.log_queue.put((
                        "log", f"FFmpeg exited with code {process.returncode}"
                    ))
            except Exception as error:
                self.log_queue.put(("log", f"Error: {error}"))

            progress_value = int(((index + 1) / total_files) * 100)
            self.log_queue.put(("progress", progress_value))

        self.log_queue.put(("finished", success_count, total_files))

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
