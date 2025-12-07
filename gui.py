import os
import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser
from tkinterdnd2 import DND_FILES
from PIL import ImageTk
import animations as anim_utils
import exporter as exporter_mod
import xml.etree.ElementTree as ET
import threading
from tkinter import ttk


class SpriteViewerApp:
    PREVIEW_SIZE = 400

    def __init__(self, root):
        self.root = root
        self.root.title("SpriteSheet Viewer and Exporter")
        self.root.resizable(False, False)

        self._init_vars()
        self._init_styles()
        self._build_ui()

    # Initialization
    def _init_vars(self):
        self.animations = {}
        self.spritesheet = None
        self.spritesheet_name = "Spritesheet"
        self.export_format = tk.StringVar(value="GIF")
        self.current_anim = None
        self.current_frame_idx = 0
        self.listbox_order = []
        self.preview_after_id = None

        self.transparent_bg = tk.BooleanVar(value=True)
        self.bg_color = "#ffffff"
        self.last_dir = None
        self.auto_trim_var = tk.BooleanVar(value=True)

        self.preview_cache = {}
        self.cached_text_color = {}

    def _init_styles(self):
        self.bg_color_main = "#1e1e2f"
        self.fg_color = "#e0e0ff"
        self.btn_color = "#35355a"
        self.btn_hover = "#5a5a85"
        self.listbox_bg = "#2a2a40"
        self.listbox_select = "#454575"
        self.preview_bg = "#2a2a40"
        self.checkbox_bg = "#2a2a40"
        self.checkbox_fg = "#e0e0ff"
        self.canvas_bg = "#2a2a40"
        self.root.configure(bg=self.bg_color_main)

    # ================================
    # UI BUILDERS
    # ================================
    def _make_button(self, parent, text, command, **kwargs):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=self.btn_color,
            fg=self.fg_color,
            activebackground=self.btn_hover,
            **kwargs,
        )

    def _make_checkbutton(self, parent, text, variable, command=None):
        return tk.Checkbutton(
            parent,
            text=text,
            variable=variable,
            bg=self.checkbox_bg,
            fg=self.checkbox_fg,
            selectcolor=self.btn_hover,
            command=command,
        )

    def _build_ui(self):
        main_frame = tk.Frame(self.root, bg=self.bg_color_main)
        main_frame.pack(padx=10, pady=10)

        self._build_control_panel(main_frame)
        self._build_preview_panel(main_frame)

    # Control Panel
    def _build_control_panel(self, parent):
        frame = tk.Frame(parent, bg=self.bg_color_main)
        frame.pack(side="left", fill="y")

        self.load_png_btn = self._make_button(frame, "Load PNG", self.load_png)
        self.load_png_btn.pack(pady=5, fill="x")
        self.load_png_btn.drop_target_register(DND_FILES)
        self.load_png_btn.dnd_bind(
            "<<Drop>>", lambda e: self._handle_drop(e, "png", self.load_png_file)
        )

        self.load_btn = self._make_button(frame, "Load XML", self.load_xml)
        self.load_btn.pack(pady=5, fill="x")
        self.load_btn.drop_target_register(DND_FILES)
        self.load_btn.dnd_bind(
            "<<Drop>>", lambda e: self._handle_drop(e, "xml", self.load_xml_file)
        )

        # Animation list
        list_frame = tk.Frame(frame, bg=self.bg_color_main)
        list_frame.pack(pady=5)
        scroll = tk.Scrollbar(list_frame, orient="vertical")
        self.anim_list = tk.Listbox(
            list_frame,
            width=40,
            height=20,
            yscrollcommand=scroll.set,
            bg=self.listbox_bg,
            fg=self.fg_color,
            selectbackground=self.listbox_select,
        )
        scroll.config(command=self.anim_list.yview)
        self.anim_list.pack(side="left", fill="y")
        scroll.pack(side="right", fill="y")
        self.anim_list.bind("<<ListboxSelect>>", self.preview_selected)

        fps_frame = tk.Frame(frame, bg=self.bg_color_main)
        fps_frame.pack(pady=5)
        tk.Label(
            fps_frame,
            text="Frames Per Second:",
            bg=self.bg_color_main,
            fg=self.fg_color,
        ).pack(side="left")

        self.fps_entry = tk.Entry(
            fps_frame, width=6, bg=self.listbox_bg, fg=self.fg_color
        )
        self.fps_entry.insert(0, "24")
        self.fps_entry.pack(side="left", padx=5)

        checks_frame = tk.Frame(frame, bg=self.bg_color_main)
        checks_frame.pack(pady=2)

        self.include_static_var = tk.BooleanVar(value=False)
        self._make_checkbutton(
            checks_frame, "Include Static", self.include_static_var
        ).pack(side="left", padx=5)
        self._make_checkbutton(checks_frame, "Auto Trim", self.auto_trim_var).pack(
            side="left", padx=5
        )

        self.export_btn = self._make_button(frame, "Export All", self.export_all)
        self.export_btn.pack(pady=10, fill="x")

    # Preview Panel
    def _build_preview_panel(self, parent):
        frame = tk.Frame(
            parent,
            width=self.PREVIEW_SIZE,
            height=self.PREVIEW_SIZE + 90,
            bg=self.preview_bg,
        )
        frame.pack_propagate(False)
        frame.pack(side="left", padx=10)

        checkbox_frame = tk.Frame(frame, bg=self.preview_bg)
        checkbox_frame.pack(pady=2)

        self.flip_x_var = tk.BooleanVar()
        self.flip_y_var = tk.BooleanVar()

        for text, var in [("Flip X", self.flip_x_var), ("Flip Y", self.flip_y_var)]:
            self._make_checkbutton(
                checkbox_frame, text, var, self._rebuild_current_preview
            ).pack(side="left", padx=5)

        # Background controls
        bg_frame = tk.Frame(frame, bg=self.preview_bg)
        bg_frame.pack(pady=4)

        self._make_checkbutton(
            bg_frame, "Transparent", self.transparent_bg, self._rebuild_current_preview
        ).pack(side="left", padx=5)

        self.color_btn = self._make_button(
            bg_frame, "Pick Color", self.pick_color, width=10
        )
        self.color_btn.pack(side="left", padx=5)

        self.color_entry = tk.Entry(
            bg_frame, width=8, bg=self.listbox_bg, fg=self.fg_color
        )
        self.color_entry.insert(0, self.bg_color)
        self.color_entry.pack(side="left", padx=5)

        tk.Label(
            frame,
            text="Animation Preview",
            bg=self.preview_bg,
            fg=self.checkbox_fg,
            font=("Arial", 10),
        ).pack(pady=2)

        self.canvas = tk.Canvas(
            frame, width=self.PREVIEW_SIZE, height=self.PREVIEW_SIZE, bg=self.canvas_bg
        )
        self.canvas.pack()

    # ================================
    # File drop + helpers
    # ================================
    def _handle_drop(self, event, filetype, loader):
        path = event.data.strip("{}")
        if os.path.isfile(path) and path.lower().endswith(f".{filetype}"):
            loader(path)
        else:
            messagebox.showwarning(
                "Invalid file", f"Please drop a valid {filetype.upper()} file."
            )

    def _get_fps(self):
        try:
            fps = int(self.fps_entry.get())
            return max(fps, 1)
        except ValueError:
            self.fps_entry.delete(0, tk.END)
            self.fps_entry.insert(0, "24")
            return 24

    def _reset_preview(self):
        if self.preview_after_id:
            self.root.after_cancel(self.preview_after_id)
            self.preview_after_id = None
        self.current_frame_idx = 0

    # PNG + XML Loading
    def _find_matching_png(self, xml_path, image_path=None):
        xml_dir = os.path.dirname(xml_path)
        if image_path:
            candidate = os.path.join(xml_dir, image_path)
            if os.path.exists(candidate):
                return candidate

        xml_name = os.path.splitext(os.path.basename(xml_path))[0]
        candidate = os.path.join(xml_dir, f"{xml_name}.png")
        if os.path.exists(candidate):
            return candidate

        resp = messagebox.askyesno(
            "Missing PNG",
            "Could not find the spritesheet PNG automatically.\n" "Select manually?",
        )
        if resp:
            return filedialog.askopenfilename(
                title="Select matching PNG",
                filetypes=[("PNG files", "*.png")],
                initialdir=self.last_dir or xml_dir,
            )

        return None

    def load_png(self):
        path = filedialog.askopenfilename(
            title="Select PNG",
            filetypes=[("PNG files", "*.png")],
            initialdir=self.last_dir or ".",
        )
        if path:
            self.load_png_file(path)

    def load_png_file(self, path):
        try:
            self.spritesheet = anim_utils.Image.open(path).convert("RGBA")
            self.spritesheet_name = os.path.splitext(os.path.basename(path))[0]
            self.load_png_btn.config(text=os.path.basename(path))
            self.last_dir = os.path.dirname(path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load PNG:\n{e}")

    def load_xml(self):
        path = filedialog.askopenfilename(
            title="Select XML",
            filetypes=[("XML files", "*.xml")],
            initialdir=self.last_dir or ".",
        )
        if path:
            self.load_xml_file(path)

    def load_xml_file(self, path):
        self._reset_preview()
        self.current_anim = None

        try:
            tree = ET.parse(path)
            root = tree.getroot()

            image_path = root.attrib.get("imagePath")

            if not self.spritesheet:
                png_path = self._find_matching_png(path, image_path)
                if not png_path:
                    messagebox.showwarning(
                        "PNG Required", "Cannot load animations without a matching PNG."
                    )
                    return
                self.load_png_file(png_path)

            self.animations = anim_utils.parse_spritesheet(path, self.spritesheet)
            self.preview_cache.clear()

            self.load_btn.config(text=os.path.basename(path))
            self.last_dir = os.path.dirname(path)

        except Exception as e:
            messagebox.showerror(
                "Error", f"Failed to load XML:\n{e}"
            )
            return

        self.anim_list.delete(0, tk.END)
        self.listbox_order = sorted(self.animations.keys())
        for name in self.listbox_order:
            self.anim_list.insert(tk.END, name)

        messagebox.showinfo("Loaded", f"Found {len(self.animations)} animations!")

    # ================================
    # Preview Cache Builder
    # ================================
    def build_preview_cache(self, anim_name):
        frames = self.animations.get(anim_name)
        if not frames:
            return

        cached_list = []
        anim_text_color = None

        transparent = self.transparent_bg.get()
        bg = self.color_entry.get().strip() or self.bg_color

        for frame in frames:
            f = frame

            # Flip
            if self.flip_x_var.get() or self.flip_y_var.get():
                f = anim_utils.xy_flip(f, self.flip_x_var.get(), self.flip_y_var.get())

            # Scale
            f = anim_utils.scale_to_preview(f, self.PREVIEW_SIZE)

            # Background
            f = anim_utils.apply_background(f, transparent, bg)

            # Convert to Tk image
            cached_list.append(ImageTk.PhotoImage(f))

            # Compute text color once
            if anim_text_color is None:
                anim_text_color = (
                    self.fg_color if transparent else anim_utils.invert_color(bg)
                )

        self.preview_cache[anim_name] = cached_list
        self.cached_text_color[anim_name] = anim_text_color or self.fg_color

    def _rebuild_current_preview(self):
        """Rebuild preview frames when transparency, color, or flips change."""

        # Clear ALL animations’ caches so that previews use updated settings.
        self.preview_cache.clear()
        self.cached_text_color.clear()

        # Rebuild only the currently viewed animation for immediate preview update.
        if self.current_anim:
            self._reset_preview()
            self.build_preview_cache(self.current_anim)
            self.preview_loop()

    def pick_color(self):
        color = colorchooser.askcolor(color=self.color_entry.get())
        if color[1]:
            self.color_entry.delete(0, tk.END)
            self.color_entry.insert(0, color[1])
            self.bg_color = color[1]
            self._rebuild_current_preview()

    def preview_selected(self, _):
        if not self.animations:
            return

        sel = self.anim_list.curselection()
        if not sel:
            return

        anim_name = self.listbox_order[sel[0]]
        self.show_preview(anim_name)

    def show_preview(self, anim_name):
        self._reset_preview()
        self.current_anim = anim_name

        if anim_name not in self.preview_cache:
            self.build_preview_cache(anim_name)

        self.preview_loop()

    # Optimized Preview Loop
    def preview_loop(self):
        if not self.current_anim:
            return

        cached = self.preview_cache.get(self.current_anim)
        if not cached:
            return

        frame_tk = cached[self.current_frame_idx]
        text_color = self.cached_text_color.get(self.current_anim, self.fg_color)

        # Clear the canvas and set the full background color
        bg_color = self.color_entry.get().strip() or self.bg_color
        if self.transparent_bg.get():
            self.canvas.configure(bg=self.canvas_bg)
        else:
            self.canvas.configure(bg=bg_color)
        self.canvas.delete("all")

        # Draw frame
        self.canvas.create_image(
            self.PREVIEW_SIZE // 2,
            self.PREVIEW_SIZE // 2,
            image=frame_tk,
            anchor="center",
        )

        # Draw debug frame label
        self.canvas.create_text(
            5,
            5,
            anchor="nw",
            text=f"Frame: {self.current_frame_idx + 1} / {len(cached)}",
            fill=text_color,
            font=("Comfortaa", 9, "bold"),
        )

        # Next frame
        self.current_frame_idx = (self.current_frame_idx + 1) % len(cached)

        # Loop
        self.preview_after_id = self.root.after(
            int(1000 / self._get_fps()), self.preview_loop
        )

    def export_all(self):
        if not self.animations:
            messagebox.showinfo("No animations", "Please load a spritesheet first.")
            return

        base_dir = filedialog.askdirectory(
            title="Select Output Folder",
            initialdir=self.last_dir or ".",
        )
        if not base_dir:
            return

        output_dir = os.path.join(base_dir, f"{self.spritesheet_name}_Anims")

        # CENTER HELPER
        def center_window(win):
            win.update_idletasks()
            w, h = win.winfo_width(), win.winfo_height()
            root_x, root_y = self.root.winfo_rootx(), self.root.winfo_rooty()
            root_w, root_h = self.root.winfo_width(), self.root.winfo_height()
            x = root_x + (root_w - w) // 2
            y = root_y + (root_h - h) // 2
            win.geometry(f"{w}x{h}+{x}+{y}")

        # Progress window
        progress_win = tk.Toplevel(self.root)
        progress_win.title("Exporting…")
        progress_win.geometry("350x120")
        progress_win.resizable(False, False)
        progress_win.transient(self.root)
        progress_win.grab_set()
        center_window(progress_win)

        tk.Label(progress_win, text="Exporting animations...").pack(pady=5)
        anim_label = tk.Label(progress_win, text="", wraplength=320)
        anim_label.pack(pady=2)

        progress_var = tk.DoubleVar()
        progress_bar = ttk.Progressbar(
            progress_win,
            orient="horizontal",
            length=300,
            mode="determinate",
            variable=progress_var,
        )
        progress_bar.pack(pady=5)
        progress_bar["maximum"] = len(self.listbox_order)

        def progress_callback(index, anim_name):
            progress_var.set(index)
            anim_label.config(text=anim_name)
            progress_win.update_idletasks()

        def run_export():
            result = exporter_mod.export_animations(
                output_dir=output_dir,
                animations=self.animations,
                listbox_order=self.listbox_order,
                fps=self._get_fps(),
                include_static=self.include_static_var.get(),
                transparent_bg=self.transparent_bg.get(),
                color_hex=self.color_entry.get().strip() or self.bg_color,
                flip_x=self.flip_x_var.get(),
                flip_y=self.flip_y_var.get(),
                spritesheet_name=self.spritesheet_name,
                auto_trim=self.auto_trim_var.get(),
                progress_callback=progress_callback,
            )
            self.root.after(
                0,
                lambda: (
                    progress_win.destroy(),
                    messagebox.showinfo(
                        "Exported",
                        (
                            f"Saved {result['exported_count']} animations + static images"
                            if self.include_static_var.get()
                            else f"Saved {result['exported_count']} animations"
                        )
                        + f" to {result['output_dir']}",
                    ),
                ),
            )

        threading.Thread(target=run_export, daemon=True).start()
