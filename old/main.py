import tkinter as tk
from tkinter import filedialog, messagebox, ttk, scrolledtext
import subprocess
import os
import threading
import queue

class UltimateConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Ultimate Media Converter")
        self.root.geometry("1000x600") 
        self.root.resizable(True, True)

        # Variables
        self.file_paths = []
        self.output_format = tk.StringVar(value="mp3")
        self.video_codec = tk.StringVar(value="libx264 (AVC)")
        self.audio_codec = tk.StringVar(value="aac")
        self.resolution = tk.StringVar(value="Original")
        self.advanced_mode = tk.BooleanVar(value=False)
        
        # Quality Variables
        self.quality_linked = tk.IntVar(value=80) # Default to High Quality (Right side)
        self.quality_video_percent = tk.IntVar(value=50) 
        self.quality_audio_bitrate = tk.IntVar(value=128)
        
        self.bass_boost = tk.BooleanVar(value=False)
        self.cover_image_path = tk.StringVar(value="")
        
        # Queue for thread-safe logging
        self.log_queue = queue.Queue()

        self.create_layout()
        self.root.after(100, self.process_log_queue)
        self.check_format_selection()
        self.update_labels()

    def create_layout(self):
        # --- Top Menu ---
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="How to Use", command=self.show_help)
        help_menu.add_command(label="About Author", command=self.show_about)

        # --- Main PanedWindow ---
        self.paned_window = tk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned_window.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # --- LEFT FRAME (Settings) ---
        self.frame_left = tk.Frame(self.paned_window)
        self.paned_window.add(self.frame_left, minsize=400)

        # 1. File Selection
        frame_files = tk.LabelFrame(self.frame_left, text="File Selection", padx=5, pady=5)
        frame_files.pack(fill="x", padx=5, pady=2)

        btn_select = tk.Button(frame_files, text="Select Media Files", command=self.select_files, bg="#dddddd")
        btn_select.pack(fill="x")

        self.lbl_file_count = tk.Label(frame_files, text="No files selected", fg="blue", font=("Arial", 8))
        self.lbl_file_count.pack(pady=2)

        # 2. Main Settings
        frame_settings = tk.LabelFrame(self.frame_left, text="Conversion Settings", padx=5, pady=5)
        frame_settings.pack(fill="x", padx=5, pady=2)

        tk.Label(frame_settings, text="Format:").grid(row=0, column=0, sticky="w")
        self.format_cb = ttk.Combobox(frame_settings, textvariable=self.output_format, 
                                 values=["mp3", "ogg", "opus", "wav", "m4a", "flac", "webm", "mp4", "mkv", "mov", "avi"], 
                                 state="readonly", width=12)
        self.format_cb.grid(row=0, column=1, sticky="w", padx=2)
        self.format_cb.bind("<<ComboboxSelected>>", self.on_format_change)

        self.frame_video_codec = tk.Frame(frame_settings)
        self.frame_video_codec.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Label(self.frame_video_codec, text="V.Codec:").pack(side="left")
        self.codec_cb = ttk.Combobox(self.frame_video_codec, textvariable=self.video_codec, 
                                     values=["libx264 (AVC)", "libx265 (HEVC)", "libaom-av1 (AV1)", "libvpx-vp9"], 
                                     state="readonly", width=15)
        self.codec_cb.pack(side="left", padx=2)

        self.frame_audio_codec = tk.Frame(frame_settings)
        self.frame_audio_codec.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Label(self.frame_audio_codec, text="A.Codec:").pack(side="left")
        self.acodec_cb = ttk.Combobox(self.frame_audio_codec, textvariable=self.audio_codec, 
                                     values=["aac", "libmp3lame (MP3)", "libopus (Opus)", "libvorbis (Ogg)", "flac"], 
                                     state="readonly", width=15)
        self.acodec_cb.pack(side="left", padx=2)

        self.frame_res = tk.Frame(frame_settings)
        self.frame_res.grid(row=3, column=0, columnspan=2, sticky="ew")
        tk.Label(self.frame_res, text="Res:").pack(side="left")
        self.res_cb = ttk.Combobox(self.frame_res, textvariable=self.resolution, 
                                     values=["Original", "4K", "1080p", "720p", "480p", "360p"], 
                                     state="readonly", width=12)
        self.res_cb.pack(side="left", padx=2)

        self.frame_cover = tk.Frame(frame_settings)
        self.frame_cover.grid(row=4, column=0, columnspan=2, sticky="ew", pady=2)
        self.btn_cover = tk.Button(self.frame_cover, text="Cover Img", command=self.select_cover_image, state="disabled", font=("Arial", 8))
        self.btn_cover.pack(side="left", fill="x", expand=True)
        self.lbl_cover = tk.Label(self.frame_cover, text="None", fg="gray", font=("Arial", 7))
        self.lbl_cover.pack(side="left", padx=2)

        # 3. Quality Control
        frame_quality = tk.LabelFrame(self.frame_left, text="Quality Control", padx=5, pady=5)
        frame_quality.pack(fill="x", padx=5, pady=2)

        chk_adv = tk.Checkbutton(frame_quality, text="Advanced Mode (Bitrate %)", variable=self.advanced_mode, command=self.toggle_advanced, font=("Arial", 8))
        chk_adv.pack(anchor="w")

        # Simple Mode (Dynamic Label)
        self.frame_simple = tk.Frame(frame_quality)
        self.frame_simple.pack(fill="x")
        
        self.lbl_simple_title = tk.Label(self.frame_simple, text="Quality:")
        self.lbl_simple_title.pack(side="left")
        
        # Slider 0 to 100. 
        # For Video: 0=Low(CRF 51), 100=High(CRF 18)
        # For Audio: 0=Low(32k), 100=High(320k)
        self.slider_simple = tk.Scale(self.frame_simple, from_=0, to=100, orient="horizontal", 
                               variable=self.quality_linked, length=150, showvalue=0, command=lambda x: self.update_labels())
        self.slider_simple.pack(side="left", padx=2)
        
        self.lbl_simple_info = tk.Label(self.frame_simple, text="...", fg="gray", width=6)
        self.lbl_simple_info.pack(side="left")

        # Advanced Mode
        self.frame_advanced = tk.Frame(frame_quality)
        
        f_vid = tk.Frame(self.frame_advanced)
        f_vid.pack(fill="x")
        tk.Label(f_vid, text="V.Bitrate %:").pack(side="left")
        self.slider_vid = tk.Scale(f_vid, from_=10, to=150, orient="horizontal", 
                               variable=self.quality_video_percent, length=100, showvalue=0, command=lambda x: self.update_labels())
        self.slider_vid.pack(side="left", padx=2)
        self.lbl_vid_info = tk.Label(f_vid, text="50%", fg="darkgreen", width=5)
        self.lbl_vid_info.pack(side="left")

        f_aud = tk.Frame(self.frame_advanced)
        f_aud.pack(fill="x", pady=2)
        tk.Label(f_aud, text="A.Bitrate:").pack(side="left")
        self.slider_aud = tk.Scale(f_aud, from_=32, to=320, orient="horizontal", 
                               variable=self.quality_audio_bitrate, length=100, showvalue=0, command=lambda x: self.update_labels())
        self.slider_aud.pack(side="left", padx=2)
        self.lbl_aud_info = tk.Label(f_aud, text="128k", fg="darkgreen", width=5)
        self.lbl_aud_info.pack(side="left")

        # 4. Other Settings
        frame_other = tk.LabelFrame(self.frame_left, text="Audio Filters", padx=5, pady=5)
        frame_other.pack(fill="x", padx=5, pady=2)
        chk_bass = tk.Checkbutton(frame_other, text="Bass Boost", variable=self.bass_boost, font=("Arial", 8))
        chk_bass.pack(anchor="w")

        # 5. Action & Progress
        frame_action = tk.Frame(self.frame_left, padx=5, pady=5)
        frame_action.pack(fill="x")

        self.btn_convert = tk.Button(frame_action, text="Start Conversion", command=self.start_conversion, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        self.btn_convert.pack(fill="x")

        self.progress = ttk.Progressbar(frame_action, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", pady=(5,0))
        
        self.status_label = tk.Label(frame_action, text="Ready", font=("Arial", 8))
        self.status_label.pack(pady=2)

        # --- RIGHT FRAME (Log) ---
        self.frame_right = tk.Frame(self.paned_window)
        self.paned_window.add(self.frame_right, minsize=300)

        frame_log = tk.LabelFrame(self.frame_right, text="FFmpeg Output Log", padx=5, pady=5)
        frame_log.pack(fill="both", expand=True)

        self.log_text = scrolledtext.ScrolledText(frame_log, state='disabled', font=("Consolas", 8))
        self.log_text.pack(fill="both", expand=True)

    # --- Window Methods ---
    def show_help(self):
        help_win = tk.Toplevel(self.root)
        help_win.title("Help")
        help_win.geometry("600x500")
        txt = scrolledtext.ScrolledText(help_win, wrap=tk.WORD, font=("Arial", 9))
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        help_content = """
ULTIMATE MEDIA CONVERTER - HELP

WHAT THIS TOOL CAN DO:
This is a universal media converter capable of handling almost any format conversion:
1. Video to Audio: Extract sound from videos (e.g., MKV to MP3).
2. Audio to Audio: Convert between audio formats (e.g., WAV to FLAC, MP3 to Opus).
3. Video to Video: Convert video containers and codecs (e.g., MP4(H.264) to MKV(H.265)).
4. Audio to Video: Turn an audio file into a video file using a static image (Cover Art).

---

HOW TO USE:

1. FILE SELECTION:
   Click "Select Media Files" to choose one or more files from your computer.
   You can mix videos and audio files in one batch.

2. OUTPUT FORMAT (Container):
   Select the file extension you want for the output.
   - Audio Formats: mp3, ogg, opus, wav, m4a, flac.
   - Video Formats: webm, mp4, mkv, mov, avi.

3. CODECS (Advanced Settings):
   - Video Codec: Choose the compression method for the video track.
     * AVC (H.264): Most compatible, plays on all devices.
     * HEVC (H.265): Better compression, smaller files for same quality.
     * AV1: Modern standard, extremely efficient compression.
     * VP9: Best for WebM files.
   - Audio Codec: Choose the compression for the audio track.
     * AAC: Standard for MP4.
     * MP3: Universal audio format.
     * Opus: High quality, modern.

4. RESOLUTION:
   Scale the video dimensions to save space or fit specific screens.
   Options: 4K, 1080p, 720p, 480p, 360p.
   (Note: This is disabled for Audio-only outputs).

5. COVER IMAGE (For Audio -> Video):
   If you are converting an Audio file to a Video file (like MP3 to MP4):
   - Click "Cover Img" to select a picture (JPG/PNG).
   - The video will display this image for the duration of the song.
   - If no image is selected, a black screen is used.

---

QUALITY CONTROL MODES:

The tool offers two modes to control quality via the sliders.

[NORMAL MODE - SMART SLIDER]
The main slider automatically adapts to what you are doing:

A) When Output is AUDIO (e.g., MP3, WAV):
   The slider controls AUDIO BITRATE.
   - LEFT (0): 32 kbps (Low Quality, Smallest File).
   - RIGHT (100): 320 kbps (High Quality, Larger File).
   *Tip: 128k-192k is usually good for MP3s.*

B) When Output is VIDEO (e.g., MP4, MKV):
   The slider controls VIDEO CRF (Constant Rate Factor).
   - LEFT (0): CRF 51 (Low Quality, Smallest File).
   - RIGHT (100): CRF 18 (High Quality, Larger File).
   *Tip: CRF 23 is the default "Good Quality" setting.*

[ADVANCED MODE]
Check "Advanced Mode" to separate Video and Audio controls completely.

- Video Bitrate %:
  Sets the video bitrate as a percentage of the original file.
  Example: If your source is 5000k and you set 50%, the output will be 2500k.
  This is useful for strictly controlling file size.

- Audio Bitrate:
  Directly sets the audio bitrate in kbps (32k to 320k).

---

AUDIO FILTERS:
- Bass Boost: Check this to enhance low frequencies (bass) in the audio track.
  Useful for music with weak drums or basslines.

---
        """
        txt.insert(tk.END, help_content)
        txt.config(state='disabled')

    def show_about(self):
        messagebox.showinfo("About", "Ultimate Media Converter V4.1\nCreated by AI Assistant")

    # --- Logic Methods ---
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
            vp = self.quality_video_percent.get()
            br = self.quality_audio_bitrate.get()
            self.lbl_vid_info.config(text=f"{vp}%")
            self.lbl_aud_info.config(text=f"{br}k")
        else:
            # Smart Logic for Simple Mode
            fmt = self.output_format.get()
            is_video_fmt = fmt in ["mp4", "mkv", "mov", "avi", "webm"]
            
            if not is_video_fmt:
                # Audio Output
                # Slider 0 -> 32k, Slider 100 -> 320k
                val = self.quality_linked.get()
                br = int(32 + (val / 100) * 288)
                self.lbl_simple_title.config(text="Audio Bitrate:")
                self.lbl_simple_info.config(text=f"{br}k")
            else:
                # Video Output
                # Slider 0 -> CRF 51, Slider 100 -> CRF 18
                val = self.quality_linked.get()
                crf = int(51 - (val / 100) * 33)
                self.lbl_simple_title.config(text="Video CRF:")
                self.lbl_simple_info.config(text=f"{crf}")

    def on_format_change(self, event):
        self.check_format_selection()
        self.update_labels()

    def check_format_selection(self):
        fmt = self.output_format.get()
        is_video = fmt in ["mp4", "mkv", "mov", "avi", "webm"]
        
        if is_video:
            self.frame_video_codec.grid(row=1, column=0, columnspan=2, sticky="ew")
            self.frame_audio_codec.grid(row=2, column=0, columnspan=2, sticky="ew")
            self.frame_res.grid(row=3, column=0, columnspan=2, sticky="ew")
            self.btn_cover.config(state="normal")
            if fmt == "webm":
                self.video_codec.set("libvpx-vp9")
                self.audio_codec.set("libopus (Opus)")
            else:
                self.video_codec.set("libx264 (AVC)")
                self.audio_codec.set("aac")
        else:
            self.frame_video_codec.grid_forget()
            self.frame_audio_codec.grid_forget()
            self.frame_res.grid_forget()
            self.btn_cover.config(state="disabled")
            self.cover_image_path.set("")
            self.lbl_cover.config(text="None")

    def select_cover_image(self):
        file = filedialog.askopenfilename(title="Select Cover Image", filetypes=[("Images", "*.jpg *.png *.bmp"), ("All", "*.*")])
        if file:
            self.cover_image_path.set(file)
            self.lbl_cover.config(text=os.path.basename(file)[:10]+"...", fg="green")

    def append_log(self, message):
        self.log_text.config(state='normal')
        self.log_text.insert(tk.END, message + '\n')
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')

    def process_log_queue(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self.append_log(msg)
        except queue.Empty:
            pass
        self.root.after(100, self.process_log_queue)

    def select_files(self):
        files = filedialog.askopenfilenames(title="Select Files", filetypes=[("Media", "*.mp4 *.mkv *.mp3 *.wav *.avi *.mov *.flac *.ogg"), ("All", "*.*")])
        if files:
            self.file_paths = list(files)
            self.lbl_file_count.config(text=f"{len(self.file_paths)} files")

    def get_resolution_scale(self):
        res = self.resolution.get()
        if res == "Original": return None
        if "4K" in res: return "3840:2160"
        if "1080" in res: return "1920:1080"
        if "720" in res: return "1280:720"
        if "480" in res: return "854:480"
        if "360" in res: return "640:360"
        return None

    def get_source_video_bitrate(self, filepath):
        try:
            cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=bit_rate', '-of', 'default=noprint_wrappers=1:nokey=1', filepath]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if result.stdout.strip():
                return int(result.stdout.strip())
        except:
            pass
        return None

    def get_ffmpeg_command(self, input_path, output_path):
        fmt = self.output_format.get().lower()
        cmd = ['ffmpeg', '-y']
        input_ext = os.path.splitext(input_path)[1].lower()
        is_audio_input = input_ext in ['.mp3', '.wav', '.ogg', '.flac', '.m4a', '.opus', '.wma', '.aac']
        
        if fmt in ["mp4", "mkv", "mov", "avi", "webm"]:
            # Video Output Logic
            cover = self.cover_image_path.get()
            if is_audio_input:
                if cover and os.path.exists(cover):
                    cmd.extend(['-loop', '1', '-i', cover])
                else:
                    cmd.extend(['-f', 'lavfi', '-i', 'color=c=black:s=1920x1080:d=600'])
                cmd.extend(['-i', input_path]) 
                cmd.extend(['-map', '0:v', '-map', '1:a', '-shortest']) 
            else:
                cmd.extend(['-i', input_path])
                cmd.extend(['-map', '0'])

            codec_name = self.video_codec.get().split(' ')[0]
            cmd.extend(['-c:v', codec_name, '-preset', 'fast'])
            
            # Video Quality
            if self.advanced_mode.get():
                percent = self.quality_video_percent.get()
                source_bitrate = self.get_source_video_bitrate(input_path)
                if source_bitrate:
                    target = int(source_bitrate * (percent / 100)) // 1000
                    cmd.extend(['-b:v', f'{target}k'])
                else:
                    cmd.extend(['-b:v', '5000k'])
            else:
                # Simple Mode: Use CRF
                # Map 0-100 slider to CRF 51-18
                val = self.quality_linked.get()
                crf_val = int(51 - (val / 100) * 33)
                cmd.extend(['-crf', str(crf_val)])

            scale = self.get_resolution_scale()
            if scale:
                cmd.extend(['-vf', f'scale={scale}'])

            # Audio Quality
            acodec_name = self.audio_codec.get().split(' ')[0]
            if self.advanced_mode.get():
                br = self.quality_audio_bitrate.get()
            else:
                # Simple Mode: Map slider to Audio Bitrate
                # Map 0-100 slider to 32-320k
                val = self.quality_linked.get()
                br = int(32 + (val / 100) * 288)
            
            if self.bass_boost.get(): cmd.extend(['-af', 'bass=g=10'])
            cmd.extend(['-c:a', acodec_name, '-b:a', f'{br}k'])
            if fmt == "mp4": cmd.extend(['-movflags', '+faststart'])
            
        else:
            # Audio Output Logic
            cmd.extend(['-i', input_path])
            if self.bass_boost.get(): cmd.extend(['-af', 'bass=g=10'])
            
            # Audio Quality
            if self.advanced_mode.get():
                br = self.quality_audio_bitrate.get()
            else:
                # Simple Mode: Map slider to Audio Bitrate
                # Map 0-100 slider to 32-320k
                val = self.quality_linked.get()
                br = int(32 + (val / 100) * 288)
            
            acodec_name = "libmp3lame"
            if fmt == 'mp3': acodec_name = 'libmp3lame'
            elif fmt == 'ogg': acodec_name = 'libvorbis'
            elif fmt == 'opus': acodec_name = 'libopus'
            elif fmt == 'm4a': acodec_name = 'aac'
            elif fmt == 'flac': acodec_name = 'flac'
            elif fmt == 'wav': acodec_name = 'pcm_s16le'

            if fmt in ['flac', 'wav']: 
                cmd.extend(['-codec:a', acodec_name])
            else: 
                cmd.extend(['-codec:a', acodec_name, '-b:a', f'{br}k'])

        cmd.append(output_path)
        return cmd

    def start_conversion(self):
        if not self.file_paths:
            messagebox.showwarning("No Files", "Please select files first.")
            return
        self.btn_convert.config(state="disabled")
        self.log_text.config(state='normal')
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state='disabled')
        thread = threading.Thread(target=self.process_files)
        thread.start()

    def process_files(self):
        total_files = len(self.file_paths)
        success_count = 0
        for i, input_file in enumerate(self.file_paths):
            self.log_queue.put(f"--- {os.path.basename(input_file)} ---")
            self.root.after(0, lambda s=f"Processing {os.path.basename(input_file)}...": self.status_label.config(text=s))
            base_name = os.path.splitext(input_file)[0]
            output_file = base_name + "." + self.output_format.get()
            try:
                cmd = self.get_ffmpeg_command(input_file, output_file)
                process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, bufsize=1)
                for line in process.stdout:
                    if "Duration" in line or "time=" in line or "Error" in line:
                        self.log_queue.put(line.strip())
                process.wait()
                if process.returncode == 0: success_count += 1
            except Exception as e:
                self.log_queue.put(f"Error: {e}")
            self.root.after(0, lambda v=int(((i + 1) / total_files) * 100): self.progress.config(value=v))
        self.root.after(0, lambda: self.status_label.config(text="Done"))
        self.root.after(0, lambda: self.btn_convert.config(state="normal"))
        self.root.after(0, lambda: messagebox.showinfo("Done", f"Converted {success_count}/{total_files} files."))

if __name__ == "__main__":
    root = tk.Tk()
    app = UltimateConverterApp(root)
    root.mainloop()
