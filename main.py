"""
Sketch application: blank canvas, click-and-drag to draw lines.
Window is maximized. Only the canvas is shown. Each line is stored.
"""

import json
import os
import random
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox, simpledialog, filedialog
from PIL import Image, ImageTk, ImageDraw


# --- Line appearance (change these to adjust drawing) ---
LINE_WEIGHT = 2
LINE_FILL_COLOR = "black"

# --- Draft animation: redraw lines with slight random jitter every N ms ---
JITTER_INTERVAL_MS = 80
JITTER_AMOUNT = 1.5  # max pixel offset per coordinate

# --- Export settings ---
EXPORT_FRAMES_PER_CANVAS = 24

# --- Canvas size (controlled by bottom sliders) ---
CANVAS_WIDTH_DEFAULT = 800
CANVAS_HEIGHT_DEFAULT = 600


def main():
    root = tk.Tk()
    root.title("Sketch Animation")

    # Maximize window
    root.state("zoomed")

    # Menu bar
    menubar = tk.Menu(root)
    root.config(menu=menubar)
    file_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="File", menu=file_menu)
    image_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Image", menu=image_menu)

    # Bottom frame: jitter, line weight, extra lines, color, canvas settings
    bottom_frame = tk.Frame(root, padx=8, pady=6)
    bottom_frame.pack(side=tk.BOTTOM, fill=tk.X)
    jitter_amount_var = tk.DoubleVar(value=JITTER_AMOUNT)
    ttk.Label(bottom_frame, text="Jitter:").pack(side=tk.LEFT, padx=(0, 6))
    jitter_slider = ttk.Scale(
        bottom_frame,
        from_=0,
        to=8,
        orient=tk.HORIZONTAL,
        variable=jitter_amount_var,
        length=200,
    )
    jitter_slider.pack(side=tk.LEFT, padx=(0, 20))
    line_weight_var = tk.IntVar(value=LINE_WEIGHT)
    ttk.Label(bottom_frame, text="Weight:").pack(side=tk.LEFT, padx=(0, 6))
    weight_slider = ttk.Scale(
        bottom_frame,
        from_=1,
        to=20,
        orient=tk.HORIZONTAL,
        variable=line_weight_var,
        length=120,
    )
    weight_slider.pack(side=tk.LEFT, padx=(0, 20))
    extra_lines_var = tk.IntVar(value=0)
    ttk.Label(bottom_frame, text="Extra lines:").pack(side=tk.LEFT, padx=(0, 6))
    extra_lines_slider = ttk.Scale(
        bottom_frame,
        from_=0,
        to=10,
        orient=tk.HORIZONTAL,
        variable=extra_lines_var,
        length=120,
    )
    extra_lines_slider.pack(side=tk.LEFT, padx=(0, 20))
    line_color_var = tk.StringVar(value=LINE_FILL_COLOR)

    def choose_color():
        result = colorchooser.askcolor(
            initialcolor=line_color_var.get(),
            title="Line color",
        )
        if result[1] is not None:
            line_color_var.set(result[1])
            color_swatch["bg"] = result[1]

    ttk.Label(bottom_frame, text="Color:").pack(side=tk.LEFT, padx=(0, 6))
    color_swatch = tk.Frame(
        bottom_frame,
        bg=line_color_var.get(),
        width=28,
        height=22,
        relief=tk.RAISED,
        bd=2,
        cursor="hand2",
    )
    color_swatch.pack(side=tk.LEFT)
    color_swatch.pack_propagate(False)
    color_swatch.bind("<Button-1>", lambda e: choose_color())

    canvas_bg_var = tk.StringVar(value="white")

    def choose_canvas_bg():
        result = colorchooser.askcolor(
            initialcolor=canvas_bg_var.get(),
            title="Canvas background",
        )
        if result[1] is not None:
            canvas_bg_var.set(result[1])
            canvas_bg_swatch["bg"] = result[1]
            i = current_canvas_var.get()
            if 0 <= i < len(canvases):
                canvases[i]["bg_color"] = result[1]
                canvases[i]["canvas"]["bg"] = result[1]

    ttk.Label(bottom_frame, text="Canvas BG:").pack(side=tk.LEFT, padx=(20, 6))
    canvas_bg_swatch = tk.Frame(
        bottom_frame,
        bg=canvas_bg_var.get(),
        width=28,
        height=22,
        relief=tk.RAISED,
        bd=2,
        cursor="hand2",
    )
    canvas_bg_swatch.pack(side=tk.LEFT)
    canvas_bg_swatch.pack_propagate(False)
    canvas_bg_swatch.bind("<Button-1>", lambda e: choose_canvas_bg())

    width_entry_var = tk.StringVar(value=str(CANVAS_WIDTH_DEFAULT))
    height_entry_var = tk.StringVar(value=str(CANVAS_HEIGHT_DEFAULT))
    ttk.Label(bottom_frame, text="Width:").pack(side=tk.LEFT, padx=(20, 6))
    width_entry = ttk.Entry(
        bottom_frame,
        textvariable=width_entry_var,
        width=6,
    )
    width_entry.pack(side=tk.LEFT, padx=(0, 12))
    ttk.Label(bottom_frame, text="Height:").pack(side=tk.LEFT, padx=(0, 6))
    height_entry = ttk.Entry(
        bottom_frame,
        textvariable=height_entry_var,
        width=6,
    )
    height_entry.pack(side=tk.LEFT, padx=(0, 20))

    def clear_current_canvas():
        if not messagebox.askyesno(
            "Clear canvas",
            "Clear all drawings on the current canvas?",
            icon=messagebox.QUESTION,
        ):
            return
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            data = canvases[i]
            c = data["canvas"]
            c.delete("all")
            # Clear all layers' lines
            for layer in data.get("layers", []):
                layer["lines"].clear()
            data["current_line_ids"].clear()
            # Also clear any reference image on this canvas
            if data.get("ref_image_id") is not None:
                c.delete(data["ref_image_id"])
                data["ref_image_id"] = None
            data["ref_image"] = None
            data["ref_photo"] = None
            data["ref_zoom"] = 1.0
            data["ref_offset"] = [0, 0]

    ttk.Button(bottom_frame, text="Clear canvas", command=clear_current_canvas).pack(
        side=tk.LEFT
    )

    def load_reference_image():
        """Select an image and place it as a transparent reference on the current canvas."""
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            return
        path = filedialog.askopenfilename(
            title="Select reference image",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg"),
                ("PNG", "*.png"),
                ("JPEG", "*.jpg *.jpeg"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            img = Image.open(path)
        except Exception as e:
            messagebox.showerror("Reference image", f"Could not open image:\n{e}")
            return
        # Ensure RGBA and apply fixed transparency so drawing remains visible
        img = img.convert("RGBA")
        img.putalpha(128)

        data = canvases[i]
        data["ref_image"] = img
        data["ref_zoom"] = 1.0
        data["ref_offset"] = [0, 0]
        if "redraw_reference" in data and callable(data["redraw_reference"]):
            data["redraw_reference"]()

    def clear_reference_image():
        """Remove the reference image from the current canvas."""
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            return
        data = canvases[i]
        c = data["canvas"]
        if data.get("ref_image_id") is not None:
            c.delete(data["ref_image_id"])
            data["ref_image_id"] = None
        data["ref_image"] = None
        data["ref_photo"] = None
        data["ref_zoom"] = 1.0
        data["ref_offset"] = [0, 0]

    # Canvas selector frame (above bottom bar) with horizontal scroll
    selector_frame = tk.Frame(root, padx=8, pady=4)
    selector_frame.pack(side=tk.BOTTOM, fill=tk.X)
    current_canvas_var = tk.IntVar(value=0)
    ttk.Label(selector_frame, text="Canvas:").pack(side=tk.LEFT, padx=(0, 8))
    selector_scroll_container = tk.Frame(selector_frame)
    selector_scroll_container.pack(side=tk.LEFT, fill=tk.X, expand=True)
    selector_scroll_canvas = tk.Canvas(
        selector_scroll_container,
        highlightthickness=0,
        height=32,
    )
    selector_h_scrollbar = ttk.Scrollbar(
        selector_scroll_container,
        orient=tk.HORIZONTAL,
        command=selector_scroll_canvas.xview,
    )
    selector_scroll_canvas.configure(xscrollcommand=selector_h_scrollbar.set)
    selector_scroll_canvas.pack(side=tk.TOP, fill=tk.X, expand=True)
    selector_buttons_frame = tk.Frame(selector_scroll_canvas)
    selector_scroll_canvas.create_window(
        0, 0, window=selector_buttons_frame, anchor=tk.NW
    )

    def update_selector_scroll_region():
        selector_scroll_canvas.update_idletasks()
        selector_scroll_canvas.configure(
            scrollregion=selector_scroll_canvas.bbox("all")
        )
        # Show scrollbar only when content is wider than the viewport
        bbox = selector_scroll_canvas.bbox("all")
        if bbox:
            content_width = bbox[2] - bbox[0]
            viewport_width = selector_scroll_canvas.winfo_width()
            if content_width > viewport_width:
                selector_h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
            else:
                selector_h_scrollbar.pack_forget()

    def on_selector_canvas_configure(event):
        update_selector_scroll_region()

    selector_scroll_canvas.bind("<Configure>", on_selector_canvas_configure)

    selector_radiobuttons: list[ttk.Radiobutton] = []

    # Main area: fills space above selector and bottom bar
    main_frame = tk.Frame(root)
    main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # List of canvases: each is {"frame", "canvas", "layers", "current_line_ids"}
    canvases: list[dict] = []
    start_x: int | None = None
    start_y: int | None = None

    def apply_canvas_size():
        try:
            w = int(width_entry_var.get())
            h = int(height_entry_var.get())
        except (ValueError, tk.TclError):
            return
        w = max(200, min(2000, w))
        h = max(200, min(1500, h))
        for data in canvases:
            data["frame"]["width"] = w
            data["frame"]["height"] = h
        width_entry_var.set(str(w))
        height_entry_var.set(str(h))

    def make_canvas_data(
        index: int,
        bg: str = "white",
        jitter: float = JITTER_AMOUNT,
        weight: int = LINE_WEIGHT,
    ):
        """Create one canvas and its data; bind drawing to this canvas."""

        # Each canvas has layers; each layer has its own list of strokes.
        # A stroke is {"points": [x0, y0, x1, y1, ...], "color": "#rrggbb"}.
        layers: list[dict] = [
            {
                "name": "Layer 1",
                "lines": [],
            }
        ]
        current_line_ids: list[int] = []
        data = {
            "bg_color": bg,
            "jitter_amount": jitter,
            "line_weight": weight,
            "layers": layers,
            "current_layer": 0,
            "current_line_ids": current_line_ids,
            "extra_lines": 0,
            # Reference image state
            "ref_image": None,        # Original PIL.Image
            "ref_photo": None,        # ImageTk.PhotoImage currently displayed
            "ref_zoom": 1.0,          # Current zoom factor
            "ref_offset": [0, 0],     # [dx, dy] from canvas center
            "ref_image_id": None,     # Canvas image item id
            "ref_drag_start": None,   # (mouse_x, mouse_y, start_dx, start_dy)
            "current_stroke_points": [],  # points for stroke being drawn
            "current_stroke_id": None,    # canvas item id for stroke being drawn
            "layer_listbox": None,        # tk.Listbox widget for this canvas' layers
        }

        frame = tk.Frame(
            main_frame,
            width=CANVAS_WIDTH_DEFAULT,
            height=CANVAS_HEIGHT_DEFAULT,
        )
        frame.pack_propagate(False)
        frame.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # Left-side panel for layer list
        layer_panel = tk.Frame(frame, width=160)
        layer_panel.pack(side=tk.LEFT, fill=tk.Y)
        layer_panel.pack_propagate(False)

        # Header row above the listbox for layer controls
        layer_header_frame = tk.Frame(layer_panel)
        layer_header_frame.pack(side=tk.TOP, fill=tk.X, pady=(4, 0))

        layer_listbox = tk.Listbox(
            layer_panel,
            height=8,
            exportselection=False,
        )
        layer_listbox.pack(
            side=tk.TOP,
            fill=tk.BOTH,
            expand=True,
            padx=4,
            pady=(2, 4),
        )

        # Container for the drawing canvas on the right
        canvas_container = tk.Frame(frame)
        canvas_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        c = tk.Canvas(
            canvas_container,
            bg=data["bg_color"],
            highlightthickness=0,
        )
        c.pack(fill=tk.BOTH, expand=True)

        data["frame"] = frame
        data["canvas"] = c
        data["layer_listbox"] = layer_listbox

        def get_current_layer() -> dict:
            idx = data.get("current_layer", 0)
            if idx < 0 or idx >= len(data["layers"]):
                idx = 0
                data["current_layer"] = 0
            return data["layers"][idx]

        def refresh_layer_listbox():
            """Refresh the listbox items from data['layers']."""
            layer_listbox.delete(0, tk.END)
            for layer in data["layers"]:
                layer_listbox.insert(tk.END, layer["name"])
            idx = data.get("current_layer", 0)
            if 0 <= idx < len(data["layers"]):
                layer_listbox.select_clear(0, tk.END)
                layer_listbox.select_set(idx)
                layer_listbox.activate(idx)

        def on_layer_select(event):
            sel = layer_listbox.curselection()
            if not sel:
                return
            idx = sel[0]
            if 0 <= idx < len(data["layers"]):
                data["current_layer"] = idx
                refresh_layer_listbox()

        def add_layer():
            """Add a new empty layer above existing ones."""
            new_index = len(data["layers"])
            layer = {
                "name": f"Layer {new_index + 1}",
                "lines": [],
            }
            data["layers"].append(layer)
            data["current_layer"] = new_index
            refresh_layer_listbox()

        def remove_layer():
            """Remove the currently selected layer (if more than one)."""
            if len(data["layers"]) <= 1:
                messagebox.showinfo(
                    "Remove layer",
                    "You must have at least one layer.",
                )
                return
            sel = layer_listbox.curselection()
            if not sel:
                return
            idx = sel[0]
            if idx < 0 or idx >= len(data["layers"]):
                return
            data["layers"].pop(idx)
            # Adjust current layer index
            if data["current_layer"] >= len(data["layers"]):
                data["current_layer"] = len(data["layers"]) - 1
            refresh_layer_listbox()

        def rename_selected_layer(event=None):
            sel = layer_listbox.curselection()
            if not sel:
                return
            idx = sel[0]
            if idx < 0 or idx >= len(data["layers"]):
                return
            current_name = data["layers"][idx]["name"]
            new_name = simpledialog.askstring(
                "Rename layer",
                "Enter new name for this layer:",
                initialvalue=current_name,
            )
            if new_name and new_name.strip():
                data["layers"][idx]["name"] = new_name.strip()
                refresh_layer_listbox()

        # Wire up layer panel widgets
        layer_listbox.bind("<<ListboxSelect>>", on_layer_select)
        layer_listbox.bind("<Double-1>", rename_selected_layer)

        ttk.Button(layer_header_frame, text="+", width=3, command=add_layer).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        ttk.Button(layer_header_frame, text="-", width=3, command=remove_layer).pack(
            side=tk.LEFT
        )

        # Initial layer list state
        refresh_layer_listbox()

        def redraw_reference():
            """Redraw the reference image on this canvas using current zoom and offset."""
            img = data.get("ref_image")
            if img is None:
                return

            # Scale image according to zoom
            zoom = max(0.1, min(10.0, float(data.get("ref_zoom", 1.0))))
            ow, oh = img.size
            sw = max(1, int(ow * zoom))
            sh = max(1, int(oh * zoom))
            scaled = img.resize((sw, sh), Image.LANCZOS)

            photo = ImageTk.PhotoImage(scaled)
            data["ref_photo"] = photo

            # Place image at canvas center plus offset
            c.update_idletasks()
            cw = max(1, c.winfo_width())
            ch = max(1, c.winfo_height())
            dx, dy = data.get("ref_offset", [0, 0])
            x = cw // 2 + int(dx)
            y = ch // 2 + int(dy)

            if data.get("ref_image_id") is None:
                # First time: create the canvas image item
                data["ref_image_id"] = c.create_image(x, y, image=photo)
            else:
                # Reuse existing item: update position and image only
                c.coords(data["ref_image_id"], x, y)
                c.itemconfigure(data["ref_image_id"], image=photo)

        def move_reference_only():
            """Move the existing reference image without rescaling or recreating it."""
            if data.get("ref_image") is None:
                return
            if data.get("ref_image_id") is None:
                # If not yet drawn, fall back to full redraw.
                redraw_reference()
                return
            c.update_idletasks()
            cw = max(1, c.winfo_width())
            ch = max(1, c.winfo_height())
            dx, dy = data.get("ref_offset", [0, 0])
            x = cw // 2 + int(dx)
            y = ch // 2 + int(dy)
            c.coords(data["ref_image_id"], x, y)

        data["redraw_reference"] = redraw_reference

        def on_press(ev):
            nonlocal start_x, start_y
            start_x = ev.x
            start_y = ev.y
            # start a new stroke
            data["current_stroke_points"] = [ev.x, ev.y]
            # remove any temporary stroke line
            if data.get("current_stroke_id") is not None:
                c.delete(data["current_stroke_id"])
                data["current_stroke_id"] = None

        def on_drag(ev):
            nonlocal start_x, start_y
            if start_x is None or start_y is None:
                return
            color = line_color_var.get()
            pts = data["current_stroke_points"]
            pts.extend([ev.x, ev.y])
            # redraw the temporary stroke as a single polyline
            if data.get("current_stroke_id") is not None:
                c.delete(data["current_stroke_id"])
            line_id = c.create_line(
                *pts,
                width=data["line_weight"],
                fill=color,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
                smooth=True,
            )
            data["current_stroke_id"] = line_id

            start_x = ev.x
            start_y = ev.y

        def on_release(ev):
            nonlocal start_x, start_y
            # finalize stroke: store as a single entry using all points
            if data.get("current_stroke_points"):
                color = line_color_var.get()
                stroke = {
                    "points": list(data["current_stroke_points"]),
                    "color": color,
                }
                # Append to the currently selected layer
                current_layer = get_current_layer()
                current_layer["lines"].append(stroke)
                # hand the visible stroke over to jitter management
                if data.get("current_stroke_id") is not None:
                    current_line_ids.append(data["current_stroke_id"])
                data["current_stroke_points"] = []
                data["current_stroke_id"] = None
            start_x = None
            start_y = None

        def on_middle_press(ev):
            data["ref_drag_start"] = (
                ev.x,
                ev.y,
                data["ref_offset"][0],
                data["ref_offset"][1],
            )

        def on_middle_drag(ev):
            start = data.get("ref_drag_start")
            if start is None:
                return
            sx, sy, ox, oy = start
            dx = ev.x - sx
            dy = ev.y - sy
            data["ref_offset"][0] = ox + dx
            data["ref_offset"][1] = oy + dy
            move_reference_only()

        def on_mousewheel(ev):
            if data.get("ref_image") is None:
                return
            delta = getattr(ev, "delta", 0)
            if delta == 0:
                return
            if delta > 0:
                factor = 1.1
            else:
                factor = 1 / 1.1
            new_zoom = data["ref_zoom"] * factor
            data["ref_zoom"] = max(0.1, min(10.0, new_zoom))
            redraw_reference()

        def on_mousewheel_linux(direction):
            if data.get("ref_image") is None:
                return
            if direction > 0:
                factor = 1.1
            else:
                factor = 1 / 1.1
            new_zoom = data["ref_zoom"] * factor
            data["ref_zoom"] = max(0.1, min(10.0, new_zoom))
            redraw_reference()

        c.bind("<ButtonPress-1>", lambda e: on_press(e))
        c.bind("<B1-Motion>", lambda e: on_drag(e))
        c.bind("<ButtonRelease-1>", lambda e: on_release(e))
        # Middle mouse button: drag to move reference image
        c.bind("<ButtonPress-2>", lambda e: on_middle_press(e))
        c.bind("<B2-Motion>", lambda e: on_middle_drag(e))
        # Mouse wheel: zoom reference image
        c.bind("<MouseWheel>", lambda e: on_mousewheel(e))
        # Linux-style scroll events
        c.bind("<Button-4>", lambda e: on_mousewheel_linux(1))
        c.bind("<Button-5>", lambda e: on_mousewheel_linux(-1))

        return data

    def add_canvas():
        idx = len(canvases)
        data = make_canvas_data(
            idx,
            bg="white",
            jitter=JITTER_AMOUNT,
            weight=LINE_WEIGHT,
        )
        data["name"] = f"Canvas {idx + 1}"
        canvases.append(data)
        rb = ttk.Radiobutton(
            selector_buttons_frame,
            text=data["name"],
            variable=current_canvas_var,
            value=idx,
            command=raise_current_canvas,
        )
        rb.pack(side=tk.LEFT, padx=(0, 6))
        rb.bind("<Double-1>", lambda e, idx=idx: rename_canvas_at_index(idx))
        selector_radiobuttons.append(rb)
        update_selector_scroll_region()
        apply_canvas_size()
        if idx == 0:
            data["frame"].tkraise()
        else:
            data["frame"].tkraise()
            current_canvas_var.set(idx)

    def sync_controls_from_canvas():
        """Update UI controls (jitter, weight, canvas BG) from the current canvas."""
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            data = canvases[i]
            line_weight_var.set(data["line_weight"])
            jitter_amount_var.set(data["jitter_amount"])
            extra_lines_var.set(int(data.get("extra_lines", 0)))
            canvas_bg_var.set(data["bg_color"])
            canvas_bg_swatch["bg"] = data["bg_color"]

    def raise_current_canvas():
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            canvases[i]["frame"].tkraise()
            sync_controls_from_canvas()

    def delete_current_canvas():
        if len(canvases) <= 1:
            messagebox.showinfo(
                "Delete canvas",
                "You must have at least one canvas. Create another canvas first if you want to remove this one.",
            )
            return
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            return
        data = canvases[i]
        if not messagebox.askyesno(
            "Delete canvas",
            f"Delete \"{data['name']}\" and all its drawings?",
            icon=messagebox.QUESTION,
        ):
            return
        data = canvases.pop(i)
        data["frame"].destroy()
        selector_radiobuttons[i].destroy()
        selector_radiobuttons.pop(i)
        for k, rb in enumerate(selector_radiobuttons):
            rb.configure(value=k)
        new_index = min(i, len(canvases) - 1)
        current_canvas_var.set(new_index)
        raise_current_canvas()
        update_selector_scroll_region()

    def _reorder_selector_buttons():
        """Repack radiobuttons in current list order and update their value/rename bindings."""
        for rb in selector_radiobuttons:
            rb.pack_forget()
        for k, rb in enumerate(selector_radiobuttons):
            rb.configure(value=k)
            rb.pack(side=tk.LEFT, padx=(0, 6))
            rb.bind("<Double-1>", lambda e, idx=k: rename_canvas_at_index(idx))
        update_selector_scroll_region()

    def move_canvas_left():
        """Move the current canvas one position left in the list; first wraps to last."""
        n = len(canvases)
        if n <= 1:
            return
        i = current_canvas_var.get()
        if i < 0 or i >= n:
            return
        new_index = (i - 1 + n) % n
        data = canvases.pop(i)
        rb = selector_radiobuttons.pop(i)
        canvases.insert(new_index, data)
        selector_radiobuttons.insert(new_index, rb)
        _reorder_selector_buttons()
        current_canvas_var.set(new_index)
        raise_current_canvas()

    def move_canvas_right():
        """Move the current canvas one position right in the list; last wraps to first."""
        n = len(canvases)
        if n <= 1:
            return
        i = current_canvas_var.get()
        if i < 0 or i >= n:
            return
        new_index = (i + 1) % n
        data = canvases.pop(i)
        rb = selector_radiobuttons.pop(i)
        canvases.insert(new_index, data)
        selector_radiobuttons.insert(new_index, rb)
        _reorder_selector_buttons()
        current_canvas_var.set(new_index)
        raise_current_canvas()

    def rename_canvas_at_index(i: int):
        if i < 0 or i >= len(canvases):
            return
        data = canvases[i]
        current_name = data.get("name", f"Canvas {i + 1}")
        new_name = simpledialog.askstring(
            "Rename canvas",
            "Enter new name for this canvas:",
            initialvalue=current_name,
        )
        if new_name is not None and new_name.strip():
            data["name"] = new_name.strip()
            selector_radiobuttons[i].configure(text=new_name.strip())
            update_selector_scroll_region()

    def clear_all_canvases():
        """Remove all canvases and their radiobuttons."""
        while canvases:
            data = canvases.pop()
            data["frame"].destroy()
        while selector_radiobuttons:
            rb = selector_radiobuttons.pop()
            rb.destroy()

    def add_canvas_from_loaded(loaded: dict):
        """Create one canvas from loaded JSON data and draw its lines."""
        idx = len(canvases)
        data = make_canvas_data(
            idx,
            bg=loaded.get("bg_color", "white"),
            jitter=float(loaded.get("jitter_amount", JITTER_AMOUNT)),
            weight=int(loaded.get("line_weight", LINE_WEIGHT)),
        )
        data["name"] = loaded.get("name", f"Canvas {idx + 1}")
        canvases.append(data)
        rb = ttk.Radiobutton(
            selector_buttons_frame,
            text=data["name"],
            variable=current_canvas_var,
            value=idx,
            command=raise_current_canvas,
        )
        rb.pack(side=tk.LEFT, padx=(0, 6))
        rb.bind("<Double-1>", lambda e, idx=idx: rename_canvas_at_index(idx))
        selector_radiobuttons.append(rb)
        c = data["canvas"]

        # New format: layers with named line lists
        if "layers" in loaded:
            data["layers"].clear()
            for layer_idx, layer_data in enumerate(loaded["layers"]):
                layer_name = layer_data.get("name", f"Layer {layer_idx + 1}")
                layer_lines: list[dict] = []
                for seg in layer_data.get("lines", []):
                    pts: list[int] | list[float]
                    color: str
                    if isinstance(seg, dict) and "points" in seg and "color" in seg:
                        pts = list(seg["points"])
                        color = seg["color"]
                    elif isinstance(seg, list) and len(seg) >= 5:
                        x1, y1, x2, y2, color = (
                            seg[0],
                            seg[1],
                            seg[2],
                            seg[3],
                            seg[4],
                        )
                        pts = [x1, y1, x2, y2]
                    else:
                        continue
                    if len(pts) < 4:
                        continue
                    line_id = c.create_line(
                        *pts,
                        width=data["line_weight"],
                        fill=color,
                        capstyle=tk.ROUND,
                        joinstyle=tk.ROUND,
                        smooth=True,
                    )
                    layer_lines.append({"points": pts, "color": color})
                    data["current_line_ids"].append(line_id)
                data["layers"].append({"name": layer_name, "lines": layer_lines})
            data["current_layer"] = 0
        else:
            # Backward-compatible: single implicit layer from flat lines_drawn
            single_layer_lines: list[dict] = []
            for seg in loaded.get("lines_drawn", []):
                # Support both old format [x1, y1, x2, y2, color]
                # and new format {"points": [...], "color": ...}
                pts: list[int] | list[float]
                color: str
                if isinstance(seg, dict) and "points" in seg and "color" in seg:
                    pts = list(seg["points"])
                    color = seg["color"]
                elif isinstance(seg, list) and len(seg) >= 5:
                    x1, y1, x2, y2, color = seg[0], seg[1], seg[2], seg[3], seg[4]
                    pts = [x1, y1, x2, y2]
                else:
                    continue
                if len(pts) < 4:
                    continue
                line_id = c.create_line(
                    *pts,
                    width=data["line_weight"],
                    fill=color,
                    capstyle=tk.ROUND,
                    joinstyle=tk.ROUND,
                    smooth=True,
                )
                single_layer_lines.append({"points": pts, "color": color})
                data["current_line_ids"].append(line_id)
            # Replace default single empty layer with populated one
            data["layers"] = [
                {
                    "name": "Layer 1",
                    "lines": single_layer_lines,
                }
            ]
            data["current_layer"] = 0

        # Refresh this canvas' layer list UI
        lb = data.get("layer_listbox")
        if isinstance(lb, tk.Listbox):
            lb.delete(0, tk.END)
            for layer in data["layers"]:
                lb.insert(tk.END, layer["name"])
            if data["layers"]:
                lb.select_set(0)
                lb.activate(0)

        update_selector_scroll_region()
        apply_canvas_size()

    def save_project():
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON project", "*.json"), ("All files", "*.*")],
            title="Save project",
        )
        if not path:
            return
        try:
            payload = {
                "version": 1,
                "canvas_width": int(width_entry_var.get()),
                "canvas_height": int(height_entry_var.get()),
                "canvases": [
                    {
                        "name": data["name"],
                        "bg_color": data["bg_color"],
                        "jitter_amount": data["jitter_amount"],
                        "line_weight": data["line_weight"],
                        "layers": [
                            {
                                "name": layer["name"],
                                "lines": [
                                    {
                                        "points": stroke["points"],
                                        "color": stroke["color"],
                                    }
                                    for stroke in layer["lines"]
                                ],
                            }
                            for layer in data.get("layers", [])
                        ],
                    }
                    for data in canvases
                ],
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            messagebox.showinfo("Save project", "Project saved successfully.")
        except Exception as e:
            messagebox.showerror("Save project", f"Could not save project:\n{e}")

    def open_project():
        path = filedialog.askopenfilename(
            filetypes=[("JSON project", "*.json"), ("All files", "*.*")],
            title="Open project",
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            messagebox.showerror("Open project", f"Could not open file:\n{e}")
            return
        if not isinstance(payload.get("canvases"), list) or len(payload["canvases"]) == 0:
            messagebox.showerror("Open project", "Invalid or empty project file.")
            return
        clear_all_canvases()
        for loaded in payload["canvases"]:
            add_canvas_from_loaded(loaded)
        w = payload.get("canvas_width", CANVAS_WIDTH_DEFAULT)
        h = payload.get("canvas_height", CANVAS_HEIGHT_DEFAULT)
        w = max(200, min(2000, int(w)))
        h = max(200, min(1500, int(h)))
        width_entry_var.set(str(w))
        height_entry_var.set(str(h))
        apply_canvas_size()
        current_canvas_var.set(0)
        raise_current_canvas()
        update_selector_scroll_region()
        messagebox.showinfo("Open project", "Project loaded successfully.")

    def export_canvases():
        """Export each canvas as a jittered GIF into a chosen folder."""
        if not canvases:
            messagebox.showinfo("Export canvases", "There are no canvases to export.")
            return

        target_dir = filedialog.askdirectory(
            title="Select folder to export GIFs"
        )
        if not target_dir:
            return

        # Determine export size from current canvas settings
        try:
            w = int(width_entry_var.get())
            h = int(height_entry_var.get())
        except (ValueError, tk.TclError):
            w, h = CANVAS_WIDTH_DEFAULT, CANVAS_HEIGHT_DEFAULT
        w = max(200, min(2000, w))
        h = max(200, min(1500, h))

        exported = 0
        for idx, data in enumerate(canvases):
            layers = data.get("layers", [])
            bg_color = data["bg_color"]
            amount = data["jitter_amount"]
            weight = int(data["line_weight"])
            extra = max(0, int(data.get("extra_lines", 0)))
            count = 1 + extra

            frames: list[Image.Image] = []
            frame_count = max(1, int(EXPORT_FRAMES_PER_CANVAS))

            for _ in range(frame_count):
                img = Image.new("RGB", (w, h), color=bg_color)
                draw = ImageDraw.Draw(img)
                # Draw in layer order so higher layers appear on top
                for layer in layers:
                    for stroke in layer.get("lines", []):
                        pts = stroke.get("points", [])
                        color = stroke.get("color")
                        if not pts or color is None:
                            continue
                        for i in range(0, len(pts) - 2, 2):
                            x1, y1 = pts[i], pts[i + 1]
                            x2, y2 = pts[i + 2], pts[i + 3]
                            for _ in range(count):
                                jx1 = x1 + random.uniform(-amount, amount)
                                jy1 = y1 + random.uniform(-amount, amount)
                                jx2 = x2 + random.uniform(-amount, amount)
                                jy2 = y2 + random.uniform(-amount, amount)
                                draw.line(
                                    (jx1, jy1, jx2, jy2),
                                    fill=color,
                                    width=max(1, weight),
                                )
                frames.append(img)

            if not frames:
                # No lines: still export a single blank frame
                img = Image.new("RGB", (w, h), color=bg_color)
                frames = [img]

            base_name = data.get("name", f"Canvas {idx + 1}")
            safe_name = "".join(
                ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in base_name
            )
            out_path = os.path.join(target_dir, f"{safe_name}.gif")
            try:
                frames[0].save(
                    out_path,
                    save_all=True,
                    append_images=frames[1:],
                    duration=JITTER_INTERVAL_MS,
                    loop=0,
                )
                exported += 1
            except Exception as e:
                messagebox.showerror(
                    "Export canvases",
                    f"Could not export '{base_name}' to GIF:\n{e}",
                )

        if exported:
            messagebox.showinfo(
                "Export canvases",
                f"Exported {exported} GIF file(s) to:\n{target_dir}",
            )

    # Create initial two canvases
    add_canvas()
    add_canvas()
    current_canvas_var.set(0)
    raise_current_canvas()

    # Menu items that depend on nested functions
    file_menu.add_command(label="Open...", command=lambda: open_project())
    file_menu.add_command(label="Save...", command=lambda: save_project())
    file_menu.add_command(
        label="Export canvases...",
        command=lambda: export_canvases(),
    )
    image_menu.add_command(
        label="Load reference image...",
        command=lambda: load_reference_image(),
    )
    image_menu.add_command(
        label="Clear reference image",
        command=lambda: clear_reference_image(),
    )

    ttk.Button(selector_frame, text="+", width=3, command=add_canvas).pack(
        side=tk.LEFT, padx=(8, 0)
    )
    ttk.Button(
        selector_frame, text="Delete canvas", command=delete_current_canvas
    ).pack(side=tk.LEFT, padx=(4, 0))
    ttk.Button(selector_frame, text="<", width=3, command=move_canvas_left).pack(
        side=tk.LEFT, padx=(4, 0)
    )
    ttk.Button(selector_frame, text=">", width=3, command=move_canvas_right).pack(
        side=tk.LEFT, padx=(2, 0)
    )

    def undo_last_stroke(event: tk.Event | None = None):
        """Remove the last stroke from the current canvas (Ctrl+Z)."""
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            return
        data = canvases[i]
        # Work on the currently selected layer only
        layers = data.get("layers", [])
        if not layers:
            return
        current_idx = data.get("current_layer", 0)
        if current_idx < 0 or current_idx >= len(layers):
            return
        lines = layers[current_idx]["lines"]
        if not lines:
            return
        # Remove last stored stroke
        lines.pop()
        c = data["canvas"]
        # Clear any in-progress stroke
        if data.get("current_stroke_id") is not None:
            c.delete(data["current_stroke_id"])
            data["current_stroke_id"] = None
            data["current_stroke_points"] = []
        # Clear current jittered lines; next jitter cycle will redraw from updated strokes
        for line_id in list(data["current_line_ids"]):
            c.delete(line_id)
        data["current_line_ids"].clear()

    # Global keybinding for undo
    root.bind_all("<Control-z>", undo_last_stroke)

    width_entry.bind("<Return>", lambda e: apply_canvas_size())
    width_entry.bind("<FocusOut>", lambda e: apply_canvas_size())
    height_entry.bind("<Return>", lambda e: apply_canvas_size())
    height_entry.bind("<FocusOut>", lambda e: apply_canvas_size())

    def _write_jitter_to_canvas(*a):
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            try:
                canvases[i]["jitter_amount"] = float(jitter_amount_var.get())
            except (ValueError, tk.TclError):
                pass

    def _write_weight_to_canvas(*a):
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            try:
                canvases[i]["line_weight"] = int(line_weight_var.get())
            except (ValueError, tk.TclError):
                pass

    def _write_extra_lines_to_canvas(*a):
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            try:
                canvases[i]["extra_lines"] = int(extra_lines_var.get())
            except (ValueError, tk.TclError):
                pass

    jitter_amount_var.trace_add("write", _write_jitter_to_canvas)
    line_weight_var.trace_add("write", _write_weight_to_canvas)
    extra_lines_var.trace_add("write", _write_extra_lines_to_canvas)

    def apply_jitter():
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            root.after(JITTER_INTERVAL_MS, apply_jitter)
            return
        data = canvases[i]
        c = data["canvas"]
        layers = data.get("layers", [])
        current_line_ids = data["current_line_ids"]
        for line_id in current_line_ids:
            c.delete(line_id)
        current_line_ids.clear()
        amount = data["jitter_amount"]
        weight = data["line_weight"]
        extra = max(0, int(data.get("extra_lines", 0)))
        count = 1 + extra
        # Draw strokes in layer order so higher layers appear on top
        for layer in layers:
            for stroke in layer.get("lines", []):
                pts = stroke.get("points", [])
                color = stroke.get("color")
                if not pts or color is None:
                    continue
                # walk consecutive point pairs
                for i in range(0, len(pts) - 2, 2):
                    x1, y1 = pts[i], pts[i + 1]
                    x2, y2 = pts[i + 2], pts[i + 3]
                    for _ in range(count):
                        jx1 = x1 + random.uniform(-amount, amount)
                        jy1 = y1 + random.uniform(-amount, amount)
                        jx2 = x2 + random.uniform(-amount, amount)
                        jy2 = y2 + random.uniform(-amount, amount)
                        line_id = c.create_line(
                            jx1, jy1, jx2, jy2,
                            width=weight,
                            fill=color,
                            capstyle=tk.ROUND,
                            joinstyle=tk.ROUND,
                        )
                        current_line_ids.append(line_id)
        root.after(JITTER_INTERVAL_MS, apply_jitter)

    root.after(JITTER_INTERVAL_MS, apply_jitter)

    root.mainloop()


if __name__ == "__main__":
    main()
