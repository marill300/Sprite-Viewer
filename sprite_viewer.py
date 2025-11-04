import os
import re
import xml.etree.ElementTree as ET
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD


# --- SpriteSheet Parsing ---
def parse_spritesheet(xml_path, spritesheet=None):
    """Parse a XML spritesheet and extract all animations correctly ordered."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    if spritesheet is None:
        image_path = os.path.join(os.path.dirname(xml_path), root.attrib["imagePath"])
        spritesheet = Image.open(image_path).convert("RGBA")
    else:
        spritesheet = spritesheet.convert("RGBA")

    animations = {}

    for sub in root.findall("SubTexture"):
        name = sub.attrib["name"]

        m = re.match(r"^(.*?)(\d{4})$", name)
        if m:
            anim_name = m.group(1).rstrip("_")
            frame_idx = int(m.group(2))
        else:
            anim_name = name
            frame_idx = 0

        x = int(sub.attrib["x"])
        y = int(sub.attrib["y"])
        w = int(sub.attrib["width"])
        h = int(sub.attrib["height"])

        rotated = sub.attrib.get("rotated", "false").lower() == "true"

        frameX = int(sub.attrib.get("frameX", 0))
        frameY = int(sub.attrib.get("frameY", 0))
        frameW = int(sub.attrib.get("frameWidth", w))
        frameH = int(sub.attrib.get("frameHeight", h))

        cropped = spritesheet.crop((x, y, x + w, y + h))

        if rotated:
            cropped = cropped.rotate(90, expand=True)
            w, h = h, w

        full_frame = Image.new("RGBA", (frameW, frameH), (0, 0, 0, 0))
        full_frame.paste(cropped, (-frameX, -frameY), cropped)
        full_frame = full_frame.copy()

        animations.setdefault(anim_name, []).append((frame_idx, full_frame))
        print(f"Parsed: {anim_name} [{frame_idx}] (size={frameW}x{frameH})")

    for k in animations:
        animations[k].sort(key=lambda t: t[0])
        animations[k] = [img for _, img in animations[k]]

    return animations


# --- GUI Class ---
class SpriteViewerApp:
    PREVIEW_SIZE = 300

    def __init__(self, root):
        self.root = root
        self.root.title("SpriteSheet Viewer")
        self.root.resizable(False, False)
        self.animations = {}
        self.spritesheet = None
        self.current_anim = None
        self.listbox_order = []

        self.bg_color = "#2b2b2b"
        self.fg_color = "#ffffff"
        self.btn_color = "#444444"
        self.btn_hover = "#666666"

        self.root.configure(bg=self.bg_color)

        # --- Layout ---
        main_frame = tk.Frame(root, bg=self.bg_color)
        main_frame.pack(padx=10, pady=10)

        # Left panel (controls)
        control_frame = tk.Frame(main_frame, bg=self.bg_color)
        control_frame.pack(side="left", fill="y")

        # --- Load PNG first ---
        self.load_png_btn = tk.Button(
            control_frame,
            text="Load PNG",
            command=self.load_png,
            bg=self.btn_color,
            fg=self.fg_color,
            activebackground=self.btn_hover,
        )
        self.load_png_btn.pack(pady=5, fill="x")

        # Drag-and-drop for PNG
        self.load_png_btn.drop_target_register(DND_FILES)
        self.load_png_btn.dnd_bind("<<Drop>>", self.drop_png)

        # --- Load XML ---
        self.load_btn = tk.Button(
            control_frame,
            text="Load XML",
            command=self.load_xml,
            bg=self.btn_color,
            fg=self.fg_color,
            activebackground=self.btn_hover,
        )
        self.load_btn.pack(pady=5, fill="x")

        # Drag-and-drop for XML
        self.load_btn.drop_target_register(DND_FILES)
        self.load_btn.dnd_bind("<<Drop>>", self.drop_xml)

        # Scrollable animation list
        self.anim_list_frame = tk.Frame(control_frame, bg=self.bg_color)
        self.anim_list_frame.pack(pady=5)

        self.anim_list_scroll = tk.Scrollbar(self.anim_list_frame, orient="vertical")
        self.anim_list = tk.Listbox(
            self.anim_list_frame,
            width=40,
            height=15,
            yscrollcommand=self.anim_list_scroll.set,
            bg="#1e1e1e",
            fg=self.fg_color,
            selectbackground="#555555",
        )
        self.anim_list_scroll.config(command=self.anim_list.yview)
        self.anim_list.pack(side="left", fill="y")
        self.anim_list_scroll.pack(side="right", fill="y")
        self.anim_list.bind("<<ListboxSelect>>", self.preview_selected)

        # Frames Per Second control
        fps_frame = tk.Frame(control_frame, bg=self.bg_color)
        fps_frame.pack(pady=5)
        tk.Label(
            fps_frame, text="Frames Per Second:", bg=self.bg_color, fg=self.fg_color
        ).pack(side="left")
        self.fps_entry = tk.Entry(fps_frame, width=6, bg="#1e1e1e", fg=self.fg_color)
        self.fps_entry.insert(0, "24")
        self.fps_entry.pack(side="left", padx=5)

        # Export button
        self.export_btn = tk.Button(
            control_frame,
            text="Export All to GIF",
            command=self.export_all,
            bg=self.btn_color,
            fg=self.fg_color,
            activebackground=self.btn_hover,
        )
        self.export_btn.pack(pady=10, fill="x")

        # Preview frame
        preview_frame = tk.Frame(
            main_frame, width=self.PREVIEW_SIZE, height=self.PREVIEW_SIZE, bg="#d3d3d3"
        )
        preview_frame.pack_propagate(False)
        preview_frame.pack(side="left", padx=10)

        # Label at the top to indicate first-frame preview
        self.preview_label = tk.Label(
            preview_frame,
            text="1st frame preview",
            bg="#d3d3d3",
            fg="#000000",
            font=("Arial", 10),
        )
        self.preview_label.pack(side="top", pady=2)

        self.canvas = tk.Canvas(
            preview_frame,
            width=self.PREVIEW_SIZE,
            height=self.PREVIEW_SIZE,
            bg="#555555",
        )
        self.canvas.pack()

    # --- Load PNG ---
    def load_png(self):
        png_path = filedialog.askopenfilename(filetypes=[("PNG files", "*.png")])
        if not png_path:
            return
        self.load_png_file(png_path)

    def drop_png(self, event):
        path = event.data.strip("{}")
        if os.path.isfile(path) and path.lower().endswith(".png"):
            self.load_png_file(path)
        else:
            messagebox.showwarning("Invalid file", "Please drop a valid PNG file.")

    def load_png_file(self, path):
        try:
            self.spritesheet = Image.open(path).convert("RGBA")
            self.spritesheet_name = os.path.splitext(os.path.basename(path))[0]
            messagebox.showinfo(
                "Loaded", f"PNG loaded successfully!\nName: {self.spritesheet_name}"
            )
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load PNG:\n{e}")

    # --- Load XML ---
    def load_xml(self):
        xml_path = filedialog.askopenfilename(filetypes=[("XML files", "*.xml")])
        if not xml_path:
            return
        self.load_xml_file(xml_path)

    def drop_xml(self, event):
        path = event.data.strip("{}")
        if os.path.isfile(path) and path.lower().endswith(".xml"):
            self.load_xml_file(path)
        else:
            messagebox.showwarning("Invalid file", "Please drop a valid XML file.")

    def load_xml_file(self, xml_path):
        try:
            self.animations = parse_spritesheet(xml_path, spritesheet=self.spritesheet)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to parse XML:\n{e}")
            return

        self.anim_list.delete(0, tk.END)
        self.listbox_order = sorted(self.animations.keys())
        for anim_name in self.listbox_order:
            self.anim_list.insert(
                tk.END, f"{anim_name} ({len(self.animations[anim_name])} frames)"
            )

        messagebox.showinfo("Loaded", f"Found {len(self.animations)} animations!")

    # --- Preview ---
    def preview_selected(self, event):
        if not self.animations:
            return
        selection = self.anim_list.curselection()
        if not selection:
            return
        anim_name = self.listbox_order[selection[0]]
        self.show_preview(anim_name)

    def show_preview(self, anim_name):
        self.current_anim = anim_name
        first_frame = self.animations[anim_name][0]
        frame = self.scale_to_preview(first_frame)
        self.canvas_image = ImageTk.PhotoImage(frame)
        self.canvas.delete("all")
        self.canvas.create_image(
            self.PREVIEW_SIZE // 2,
            self.PREVIEW_SIZE // 2,
            image=self.canvas_image,
            anchor="center",
        )

    def scale_to_preview(self, img):
        w, h = img.size
        scale = min(self.PREVIEW_SIZE / w, self.PREVIEW_SIZE / h, 1.0)
        new_w = int(w * scale)
        new_h = int(h * scale)
        return img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # --- Export All GIFs ---
    def export_all(self):
        if not self.animations:
            messagebox.showinfo("No animations", "Please load a spritesheet first.")
            return

        base_dir = filedialog.askdirectory(title="Select Output Folder")
        if not base_dir:
            return

        base_name = getattr(self, "spritesheet_name", "Spritesheet")
        output_dir = os.path.join(base_dir, f"{base_name}_Anims")
        os.makedirs(output_dir, exist_ok=True)

        try:
            fps = int(self.fps_entry.get())
            if fps <= 0:
                raise ValueError
        except ValueError:
            fps = 24
            self.fps_entry.delete(0, tk.END)
            self.fps_entry.insert(0, "24")

        delay = int(1000 / fps)

        for name, frames in self.animations.items():
            union_bbox = None
            for frame in frames:
                bbox = frame.getbbox()
                if bbox:
                    if union_bbox is None:
                        union_bbox = bbox
                    else:
                        union_bbox = (
                            min(union_bbox[0], bbox[0]),
                            min(union_bbox[1], bbox[1]),
                            max(union_bbox[2], bbox[2]),
                            max(union_bbox[3], bbox[3]),
                        )
            if union_bbox is None:
                union_bbox = (0, 0, frames[0].width, frames[0].height)

            trimmed_frames = [frame.crop(union_bbox) for frame in frames]

            gif_path = os.path.join(output_dir, f"{name}.gif")
            trimmed_frames[0].save(
                gif_path,
                save_all=True,
                append_images=trimmed_frames[1:],
                duration=delay,
                loop=0,
                disposal=2,
                optimize=False,
            )
            print(f"Exported {gif_path}")

        messagebox.showinfo(
            "Exported", f"Saved {len(self.animations)} GIFs to {output_dir}"
        )


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    app = SpriteViewerApp(root)
    root.mainloop()
