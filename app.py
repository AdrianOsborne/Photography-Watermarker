import os
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

try:
    import rawpy
except Exception:
    rawpy = None

STANDARD_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
RAW_EXTENSIONS = {
    ".raw", ".arw", ".cr2", ".cr3", ".nef", ".nrw", ".orf", ".rw2",
    ".raf", ".dng", ".pef", ".srw", ".x3f", ".erf", ".kdc", ".mos",
    ".mef", ".mrw", ".rwl", ".iiq", ".3fr"
}
SUPPORTED_EXTENSIONS = STANDARD_EXTENSIONS | RAW_EXTENSIONS
OUTPUT_FORMATS = ["JPG", "PNG", "WEBP", "TIFF"]


def get_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def fit_font(draw: ImageDraw.ImageDraw, text: str, image_width: int, max_size: int) -> ImageFont.ImageFont:
    size = max(14, max_size)
    while size >= 14:
        font = get_font(size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if bbox[2] - bbox[0] <= image_width * 0.88:
            return font
        size -= 2
    return get_font(14)


def make_watermark_text(name: str) -> str:
    clean_name = name.strip().upper()
    if clean_name:
        return f"UNEDITED SAMPLE • COPYRIGHT {clean_name} • NOT FOR USE OR DISTRIBUTION"
    return "UNEDITED SAMPLE • NOT FOR USE OR DISTRIBUTION"


def load_image(path: Path) -> Image.Image:
    suffix = path.suffix.lower()
    if suffix in RAW_EXTENSIONS:
        if rawpy is None:
            raise RuntimeError("RAW support is not available. Rebuild after installing rawpy.")
        with rawpy.imread(str(path)) as raw:
            rgb = raw.postprocess(use_camera_wb=True, no_auto_bright=False, output_bps=8)
        return Image.fromarray(rgb)
    with Image.open(path) as img:
        return ImageOps.exif_transpose(img).convert("RGB")


def scale_image(image: Image.Image, scale_percent: int) -> Image.Image:
    scale_percent = max(1, min(100, int(scale_percent)))
    if scale_percent == 100:
        return image
    width, height = image.size
    new_size = (max(1, int(width * scale_percent / 100)), max(1, int(height * scale_percent / 100)))
    return image.resize(new_size, Image.Resampling.LANCZOS)


def add_watermark(image: Image.Image, text: str) -> Image.Image:
    base = image.convert("RGBA")
    width, height = base.size
    overlay = Image.new("RGBA", base.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay)

    font_size = max(18, int(width * 0.035))
    font = fit_font(draw, text, width, font_size)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    padding_x = max(18, int(width * 0.018))
    padding_y = max(12, int(height * 0.012))
    x = (width - text_width) // 2
    y = height - text_height - padding_y * 3

    box = [x - padding_x, y - padding_y, x + text_width + padding_x, y + text_height + padding_y]
    draw.rounded_rectangle(box, radius=max(8, int(width * 0.008)), fill=(0, 0, 0, 150))
    draw.text((x, y), text, font=font, fill=(255, 255, 255, 230))

    diagonal_text = "SAMPLE"
    diag_font = get_font(max(42, int(width * 0.09)))
    diag_layer = Image.new("RGBA", base.size, (255, 255, 255, 0))
    diag_draw = ImageDraw.Draw(diag_layer)
    diag_bbox = diag_draw.textbbox((0, 0), diagonal_text, font=diag_font)
    step_x = max(240, diag_bbox[2] - diag_bbox[0] + 160)
    step_y = max(180, diag_bbox[3] - diag_bbox[1] + 130)
    for yy in range(-height, height * 2, step_y):
        for xx in range(-width, width * 2, step_x):
            diag_draw.text((xx, yy), diagonal_text, font=diag_font, fill=(255, 255, 255, 38))
    diag_layer = diag_layer.rotate(-28, expand=False, resample=Image.Resampling.BICUBIC)

    return Image.alpha_composite(Image.alpha_composite(base, diag_layer), overlay).convert("RGB")


def default_output_dir(input_dir: Path) -> Path:
    return input_dir.with_name(f"{input_dir.name}_samples")


def extension_for_format(output_format: str) -> str:
    return {"JPG": ".jpg", "PNG": ".png", "WEBP": ".webp", "TIFF": ".tif"}[output_format]


def unique_output_path(output_dir: Path, stem: str, output_format: str) -> Path:
    ext = extension_for_format(output_format)
    candidate = output_dir / f"{stem}_sample{ext}"
    counter = 2
    while candidate.exists():
        candidate = output_dir / f"{stem}_sample_{counter}{ext}"
        counter += 1
    return candidate


def save_image(image: Image.Image, path: Path, output_format: str):
    if output_format == "JPG":
        image.save(path, "JPEG", quality=85, optimize=True, progressive=True)
    elif output_format == "PNG":
        image.save(path, "PNG", optimize=True)
    elif output_format == "WEBP":
        image.save(path, "WEBP", quality=82, method=6)
    elif output_format == "TIFF":
        image.save(path, "TIFF", compression="tiff_lzw")
    else:
        raise ValueError("Unsupported output format.")


def find_images(input_dir: Path) -> list[Path]:
    return sorted([p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS])


def process_folder(input_dir: Path, name: str, scale_percent: int, output_format: str, progress_callback, log_callback):
    files = find_images(input_dir)
    total = len(files)
    if total == 0:
        raise ValueError("No supported image files were found in the input folder.")

    output_dir = default_output_dir(input_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    watermark_text = make_watermark_text(name)

    for index, path in enumerate(files, start=1):
        try:
            img = load_image(path)
            img = scale_image(img, scale_percent)
            watermarked = add_watermark(img, watermark_text)
            out_path = unique_output_path(output_dir, path.stem, output_format)
            save_image(watermarked, out_path, output_format)
            log_callback(f"Created: {out_path.name}")
        except Exception as exc:
            log_callback(f"Skipped {path.name}: {exc}")
        progress_callback(index, total)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Photo Sample Watermarker")
        self.geometry("820x660")
        self.minsize(760, 610)
        self.after(100, lambda: self.state("zoomed"))

        self.input_dir = tk.StringVar()
        self.name = tk.StringVar(value="")
        self.scale_percent = tk.IntVar(value=100)
        self.output_format = tk.StringVar(value="JPG")
        self.preview_after_id = None
        self.preview_image_ref = None
        self.processing = False

        self.build_ui()
        self.bind_preview_updates()

    def build_ui(self):
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Photo Sample Watermarker", font=("Segoe UI", 18, "bold")).pack(anchor="w")

        self.folder_row(frame, "Input folder", self.input_dir, self.choose_input)

        name_row = ttk.Frame(frame)
        name_row.pack(fill="x", pady=8)
        ttk.Label(name_row, text="Photographer Full Name", width=24).pack(side="left")
        ttk.Entry(name_row, textvariable=self.name).pack(side="left", fill="x", expand=True)

        settings = ttk.LabelFrame(frame, text="Sample settings", padding=12)
        settings.pack(fill="x", pady=12)

        srow = ttk.Frame(settings)
        srow.pack(fill="x", pady=4)
        ttk.Label(srow, text="Output scale", width=24).pack(side="left")
        scale_slider = tk.Scale(
            srow,
            from_=10,
            to=100,
            variable=self.scale_percent,
            orient="horizontal",
            resolution=1,
            showvalue=False
        )
        scale_slider.pack(side="left", fill="x", expand=True)

        scale_spinbox = ttk.Spinbox(
            srow,
            from_=10,
            to=100,
            textvariable=self.scale_percent,
            width=5,
            justify="right",
            command=self.clean_scale_value
        )
        scale_spinbox.pack(side="left", padx=(8, 0))
        scale_spinbox.bind("<FocusOut>", lambda event: self.clean_scale_value())
        scale_spinbox.bind("<Return>", lambda event: self.clean_scale_value())
        ttk.Label(srow, text="% of original size").pack(side="left", padx=(4, 0))

        frow = ttk.Frame(settings)
        frow.pack(fill="x", pady=4)
        ttk.Label(frow, text="Output type", width=24).pack(side="left")
        ttk.Combobox(frow, textvariable=self.output_format, values=OUTPUT_FORMATS, state="readonly", width=12).pack(side="left")
        ttk.Label(frow, text="Output folder is created automatically as: input folder name + _samples").pack(side="left", padx=(12, 0))

        preview_frame = ttk.LabelFrame(frame, text="Preview from first image", padding=8)
        preview_frame.pack(fill="both", expand=True, pady=(4, 12))
        self.preview_label = ttk.Label(preview_frame, text="Choose an input folder to preview the first supported image.", anchor="center")
        self.preview_label.pack(fill="both", expand=True)
        self.preview_info = ttk.Label(preview_frame, text="")
        self.preview_info.pack(anchor="w", pady=(8, 0))

        self.progress = ttk.Progressbar(frame, mode="determinate")
        self.progress.pack(fill="x", pady=(0, 8))

        button_row = ttk.Frame(frame)
        button_row.pack(fill="x", pady=(0, 10))
        self.button = ttk.Button(button_row, text="Create Samples", command=self.start_processing)
        self.button.pack(side="right")

        log_frame = ttk.LabelFrame(frame, text="Log", padding=8)
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(log_frame, height=7, wrap="word")
        self.log.pack(fill="both", expand=True)


    def clean_scale_value(self):
        try:
            value = int(float(self.scale_percent.get()))
        except Exception:
            value = 100
        value = max(10, min(100, value))
        if self.scale_percent.get() != value:
            self.scale_percent.set(value)
        return value

    def bind_preview_updates(self):
        for var in (self.input_dir, self.name, self.scale_percent, self.output_format):
            var.trace_add("write", lambda *_: self.schedule_preview())

    def folder_row(self, parent, label, variable, command):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=6)
        ttk.Label(row, text=label, width=24).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse", command=command).pack(side="left", padx=(8, 0))

    def choose_input(self):
        folder = filedialog.askdirectory(title="Choose input folder")
        if folder:
            self.input_dir.set(folder)
            self.append_log(f"Output will be created at: {default_output_dir(Path(folder))}")

    def append_log(self, message: str):
        self.log.insert("end", message + "\n")
        self.log.see("end")

    def set_progress(self, current: int, total: int):
        self.progress["maximum"] = total
        self.progress["value"] = current

    def schedule_preview(self):
        if self.processing:
            return
        if self.preview_after_id:
            self.after_cancel(self.preview_after_id)
        self.preview_after_id = self.after(500, self.update_preview)

    def update_preview(self):
        self.preview_after_id = None
        input_path = Path(self.input_dir.get().strip())
        if not input_path.exists() or not input_path.is_dir():
            self.preview_label.config(image="", text="Choose an input folder to preview the first supported image.")
            self.preview_info.config(text="")
            return
        files = find_images(input_path)
        if not files:
            self.preview_label.config(image="", text="No supported image files found.")
            self.preview_info.config(text="")
            return
        try:
            source = files[0]
            img = load_image(source)
            original_dims = img.size
            img = scale_image(img, int(self.scale_percent.get()))
            watermarked = add_watermark(img, make_watermark_text(self.name.get()))

            display = watermarked.copy()
            display.thumbnail((760, 260), Image.Resampling.LANCZOS)
            self.preview_image_ref = ImageTk.PhotoImage(display)
            self.preview_label.config(image=self.preview_image_ref, text="")
            self.preview_info.config(
                text=f"Preview: {source.name} | {original_dims[0]}x{original_dims[1]} to {watermarked.size[0]}x{watermarked.size[1]} | {self.output_format.get()}"
            )
        except Exception as exc:
            self.preview_label.config(image="", text=f"Preview failed: {exc}")
            self.preview_info.config(text="")

    def start_processing(self):
        input_path = Path(self.input_dir.get().strip())
        if not input_path.exists() or not input_path.is_dir():
            messagebox.showerror("Input folder needed", "Choose a valid input folder.")
            return
        try:
            scale = self.clean_scale_value()
            if not 10 <= scale <= 100:
                raise ValueError
            output_format = self.output_format.get()
            if output_format not in OUTPUT_FORMATS:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid settings", "Use an output scale from 10 to 100 and choose a valid output type.")
            return

        self.processing = True
        self.button.config(state="disabled")
        self.progress["value"] = 0
        self.append_log("Starting...")

        def run():
            try:
                process_folder(
                    input_path,
                    self.name.get(),
                    scale,
                    output_format,
                    lambda c, t: self.after(0, self.set_progress, c, t),
                    lambda msg: self.after(0, self.append_log, msg),
                )
                self.after(0, lambda: messagebox.showinfo("Done", f"Samples were created in:\n{default_output_dir(input_path)}"))
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("Error", str(exc)))
            finally:
                self.after(0, self.finish_processing)

        threading.Thread(target=run, daemon=True).start()

    def finish_processing(self):
        self.processing = False
        self.button.config(state="normal")
        self.schedule_preview()


if __name__ == "__main__":
    app = App()
    app.mainloop()
