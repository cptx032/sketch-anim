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
    canvas_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Canvas", menu=canvas_menu)

    # Tool frame: drawing tool selection (pencil / circles)
    tool_frame = tk.Frame(root, padx=8, pady=4)
    tool_frame.pack(side=tk.BOTTOM, fill=tk.X)

    tool_var = tk.StringVar(value="pencil")
    ttk.Label(tool_frame, text="Tool:").pack(side=tk.LEFT, padx=(0, 6))
    ttk.Radiobutton(
        tool_frame,
        text="Pencil",
        variable=tool_var,
        value="pencil",
    ).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Radiobutton(
        tool_frame,
        text="Circles",
        variable=tool_var,
        value="circles",
    ).pack(side=tk.LEFT, padx=(0, 20))

    circle_size_var = tk.IntVar(value=10)
    ttk.Label(tool_frame, text="Circle size:").pack(side=tk.LEFT, padx=(0, 6))
    circle_size_slider = ttk.Scale(
        tool_frame,
        from_=2,
        to=80,
        orient=tk.HORIZONTAL,
        variable=circle_size_var,
        length=120,
    )
    circle_size_slider.pack(side=tk.LEFT, padx=(0, 20))

    circle_count_var = tk.IntVar(value=5)
    ttk.Label(tool_frame, text="Circle count:").pack(side=tk.LEFT, padx=(0, 6))
    circle_count_slider = ttk.Scale(
        tool_frame,
        from_=1,
        to=50,
        orient=tk.HORIZONTAL,
        variable=circle_count_var,
        length=120,
    )
    circle_count_slider.pack(side=tk.LEFT, padx=(0, 20))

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

    # Current canvas index
    current_canvas_var = tk.IntVar(value=0)

    # Main area: fills space above bottom bar
    main_frame = tk.Frame(root)
    main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # Notebook for canvases (tabs)
    canvas_notebook = ttk.Notebook(main_frame)
    canvas_notebook.pack(fill=tk.BOTH, expand=True)

    # Special "+" tab to add new canvases
    plus_tab_frame = tk.Frame(canvas_notebook)

    # List of canvases: each is {"frame", "canvas", "layers", "current_line_ids"}
    canvases: list[dict] = []
    start_x: int | None = None
    start_y: int | None = None

    def _ensure_plus_tab():
        """Make sure there is a '+' tab as the last tab."""
        tabs = canvas_notebook.tabs()
        # Check if plus_tab_frame is already a tab
        if str(plus_tab_frame) in tabs:
            # Move it to the end if needed
            if tabs and tabs[-1] != str(plus_tab_frame):
                canvas_notebook.forget(plus_tab_frame)
                canvas_notebook.add(plus_tab_frame, text="+")
        else:
            canvas_notebook.add(plus_tab_frame, text="+")

    def _rebuild_notebook_tabs():
        """Rebuild notebook tabs to match canvases list, keeping '+' tab at the end."""
        # Remove all tabs first
        for tab_id in canvas_notebook.tabs():
            canvas_notebook.forget(tab_id)
        # Re-add each canvas frame as a tab in order
        for idx, data in enumerate(canvases):
            canvas_notebook.add(data["frame"], text=data.get("name", f"Canvas {idx + 1}"))
        _ensure_plus_tab()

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
            # Also update the drawing canvas size so it matches the configured canvas size
            data["canvas"].config(width=w, height=h)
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
            canvas_notebook,
            width=CANVAS_WIDTH_DEFAULT,
            height=CANVAS_HEIGHT_DEFAULT,
        )
        frame.pack_propagate(False)

        # Left-side panel for layer list
        layer_panel = tk.Frame(frame, width=220)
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
            width=CANVAS_WIDTH_DEFAULT,
            height=CANVAS_HEIGHT_DEFAULT,
        )
        # Do not let the canvas auto-expand; its size is controlled by the width/height entries
        c.pack()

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

        def move_layer_up():
            """Move the current layer one position up (toward the end = drawn on top)."""
            idx = data.get("current_layer", 0)
            if idx < 0 or idx >= len(data["layers"]) - 1:
                return
            layers = data["layers"]
            layers[idx], layers[idx + 1] = layers[idx + 1], layers[idx]
            data["current_layer"] = idx + 1
            refresh_layer_listbox()

        def move_layer_down():
            """Move the current layer one position down (toward the beginning = drawn below)."""
            idx = data.get("current_layer", 0)
            if idx <= 0 or idx >= len(data["layers"]):
                return
            layers = data["layers"]
            layers[idx], layers[idx - 1] = layers[idx - 1], layers[idx]
            data["current_layer"] = idx - 1
            refresh_layer_listbox()

        ttk.Button(layer_header_frame, text="+", width=1, command=add_layer).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        ttk.Button(layer_header_frame, text="-", width=1, command=remove_layer).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        ttk.Button(layer_header_frame, text="↓", width=1, command=move_layer_up).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        ttk.Button(layer_header_frame, text="↑", width=1, command=move_layer_down).pack(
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
            # start a new stroke (for pencil)
            if tool_var.get() == "pencil":
                data["current_stroke_points"] = [ev.x, ev.y]
            else:
                data["current_stroke_points"] = []
            # remove any temporary stroke line
            if data.get("current_stroke_id") is not None:
                c.delete(data["current_stroke_id"])
                data["current_stroke_id"] = None

        def on_drag(ev):
            nonlocal start_x, start_y
            if start_x is None or start_y is None:
                return
            color = line_color_var.get()
            tool = tool_var.get()

            if tool == "pencil":
                # Freehand stroke as a polyline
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
            else:
                # Circles tool: draw many filled circles around the cursor
                current_layer = get_current_layer()
                radius = max(1, int(circle_size_var.get()))
                count = max(1, int(circle_count_var.get()))
                amount = data["jitter_amount"]
                for _ in range(count):
                    cx = ev.x + random.uniform(-amount, amount)
                    cy = ev.y + random.uniform(-amount, amount)
                    circle_shape = {
                        "kind": "circle",
                        "x": cx,
                        "y": cy,
                        "r": radius,
                        "color": color,
                    }
                    current_layer["lines"].append(circle_shape)
                    circle_id = c.create_oval(
                        cx - radius,
                        cy - radius,
                        cx + radius,
                        cy + radius,
                        outline="",
                        fill=color,
                    )
                    current_line_ids.append(circle_id)

            start_x = ev.x
            start_y = ev.y

        def on_release(ev):
            nonlocal start_x, start_y
            tool = tool_var.get()
            if tool == "pencil":
                # finalize stroke: store as a single entry using all points
                if data.get("current_stroke_points"):
                    color = line_color_var.get()
                    stroke = {
                        "kind": "stroke",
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
            # For circles tool, shapes are already added on drag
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
        """Create a new canvas and corresponding tab."""
        idx = len(canvases)
        data = make_canvas_data(
            idx,
            bg="white",
            jitter=JITTER_AMOUNT,
            weight=LINE_WEIGHT,
        )
        data["name"] = f"Canvas {idx + 1}"
        canvases.append(data)
        apply_canvas_size()
        _rebuild_notebook_tabs()
        current_canvas_var.set(idx)
        raise_current_canvas()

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
            frame = canvases[i]["frame"]
            # Select the corresponding tab
            try:
                canvas_notebook.select(frame)
            except tk.TclError:
                # If frame is not yet a tab, rebuild tabs
                _rebuild_notebook_tabs()
                canvas_notebook.select(frame)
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
        # Remove the tab for this canvas
        try:
            canvas_notebook.forget(data["frame"])
        except tk.TclError:
            pass
        data["frame"].destroy()
        new_index = min(i, len(canvases) - 1)
        current_canvas_var.set(new_index)
        _rebuild_notebook_tabs()
        raise_current_canvas()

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
        canvases.insert(new_index, data)
        _rebuild_notebook_tabs()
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
        canvases.insert(new_index, data)
        _rebuild_notebook_tabs()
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
            # Update tab text for this canvas
            try:
                canvas_notebook.tab(data["frame"], text=new_name.strip())
            except tk.TclError:
                pass

    def clear_all_canvases():
        """Remove all canvases and their tabs."""
        while canvases:
            data = canvases.pop()
            try:
                canvas_notebook.forget(data["frame"])
            except tk.TclError:
                pass
            data["frame"].destroy()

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
        c = data["canvas"]

        # New format: layers with named line lists
        if "layers" in loaded:
            data["layers"].clear()
            for layer_idx, layer_data in enumerate(loaded["layers"]):
                layer_name = layer_data.get("name", f"Layer {layer_idx + 1}")
                layer_lines: list[dict] = []
                for seg in layer_data.get("lines", []):
                    # Circle shapes
                    if isinstance(seg, dict) and seg.get("kind") == "circle":
                        cx = seg["x"]
                        cy = seg["y"]
                        r = seg["r"]
                        color = seg["color"]
                        circle_id = c.create_oval(
                            cx - r, cy - r, cx + r, cy + r,
                            outline="", fill=color,
                        )
                        layer_lines.append({"kind": "circle", "x": cx, "y": cy, "r": r, "color": color})
                        data["current_line_ids"].append(circle_id)
                        continue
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
                    layer_lines.append({"kind": "stroke", "points": pts, "color": color})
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
                single_layer_lines.append({"kind": "stroke", "points": pts, "color": color})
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

        apply_canvas_size()
        _rebuild_notebook_tabs()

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
                                    (
                                        {
                                            "kind": "circle",
                                            "x": item["x"],
                                            "y": item["y"],
                                            "r": item["r"],
                                            "color": item["color"],
                                        }
                                        if item.get("kind") == "circle"
                                        else {
                                            "points": item["points"],
                                            "color": item["color"],
                                        }
                                    )
                                    for item in layer["lines"]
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
        _rebuild_notebook_tabs()
        raise_current_canvas()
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
                    for item in layer.get("lines", []):
                        color = item.get("color")
                        if color is None:
                            continue

                        # Handle circle shapes
                        if item.get("kind") == "circle":
                            cx = item["x"] + random.uniform(-amount, amount)
                            cy = item["y"] + random.uniform(-amount, amount)
                            r = item["r"]
                            draw.ellipse(
                                (cx - r, cy - r, cx + r, cy + r),
                                fill=color,
                            )
                            continue

                        # Handle line strokes
                        pts = item.get("points", [])
                        if not pts:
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

    # Create initial two canvases and initial tabs
    add_canvas()
    add_canvas()
    current_canvas_var.set(0)
    _rebuild_notebook_tabs()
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
    canvas_menu.add_command(
        label="Delete current canvas",
        command=lambda: delete_current_canvas(),
    )
    canvas_menu.add_command(
        label="Move current canvas to the left",
        command=lambda: move_canvas_left(),
    )
    canvas_menu.add_command(
        label="Move current canvas to the right",
        command=lambda: move_canvas_right(),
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

    def on_notebook_tab_changed(event):
        """Handle switching tabs; clicking '+' creates a new canvas."""
        selected_id = canvas_notebook.select()
        if not selected_id:
            return
        # If '+' tab selected, create a new canvas and move selection there
        if selected_id == str(plus_tab_frame):
            add_canvas()
            return
        # Otherwise, update current_canvas_var based on tab index
        try:
            idx = canvas_notebook.index(selected_id)
        except tk.TclError:
            return
        # Last tab is '+', canvases occupy the first len(canvases) tabs
        if idx < len(canvases):
            current_canvas_var.set(idx)
            sync_controls_from_canvas()

    canvas_notebook.bind("<<NotebookTabChanged>>", on_notebook_tab_changed)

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
            for item in layer.get("lines", []):
                color = item.get("color")
                if color is None:
                    continue

                # Handle circle shapes
                if item.get("kind") == "circle":
                    cx = item["x"] + random.uniform(-amount, amount)
                    cy = item["y"] + random.uniform(-amount, amount)
                    r = item["r"]
                    oval_id = c.create_oval(
                        cx - r, cy - r, cx + r, cy + r,
                        outline="", fill=color,
                    )
                    current_line_ids.append(oval_id)
                    continue

                # Handle line strokes
                pts = item.get("points", [])
                if not pts:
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
