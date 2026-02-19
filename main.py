"""
Sketch application: blank canvas, click-and-drag to draw lines.
Window is maximized. Only the canvas is shown. Each line is stored.
"""

import random
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox


# --- Line appearance (change these to adjust drawing) ---
LINE_WEIGHT = 2
LINE_FILL_COLOR = "black"

# --- Draft animation: redraw lines with slight random jitter every N ms ---
JITTER_INTERVAL_MS = 80
JITTER_AMOUNT = 1.5  # max pixel offset per coordinate

# --- Canvas size (controlled by bottom sliders) ---
CANVAS_WIDTH_DEFAULT = 800
CANVAS_HEIGHT_DEFAULT = 600


def main():
    root = tk.Tk()
    root.title("Sketch Animation")

    # Maximize window
    root.state("zoomed")

    # Bottom frame: jitter and line weight sliders (pack first so it stays at bottom)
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
            data["canvas"].delete("all")
            data["lines_drawn"].clear()
            data["current_line_ids"].clear()

    ttk.Button(bottom_frame, text="Clear canvas", command=clear_current_canvas).pack(
        side=tk.LEFT
    )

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
    selector_h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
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

    selector_radiobuttons: list[ttk.Radiobutton] = []

    # Main area: fills space above selector and bottom bar
    main_frame = tk.Frame(root)
    main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # List of canvases: each is {"frame", "canvas", "lines_drawn", "current_line_ids"}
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
        lines_drawn: list[tuple[int, int, int, int, str]] = []
        current_line_ids: list[int] = []
        data = {
            "bg_color": bg,
            "jitter_amount": jitter,
            "line_weight": weight,
            "lines_drawn": lines_drawn,
            "current_line_ids": current_line_ids,
        }

        frame = tk.Frame(
            main_frame,
            width=CANVAS_WIDTH_DEFAULT,
            height=CANVAS_HEIGHT_DEFAULT,
        )
        frame.pack_propagate(False)
        frame.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        c = tk.Canvas(
            frame,
            bg=data["bg_color"],
            highlightthickness=0,
        )
        c.pack(fill=tk.BOTH, expand=True)
        data["frame"] = frame
        data["canvas"] = c

        def on_press(ev):
            nonlocal start_x, start_y
            start_x = ev.x
            start_y = ev.y

        def on_drag(ev):
            nonlocal start_x, start_y
            if start_x is None or start_y is None:
                return
            color = line_color_var.get()
            segment = (start_x, start_y, ev.x, ev.y, color)
            line_id = c.create_line(
                start_x, start_y, ev.x, ev.y,
                width=data["line_weight"],
                fill=color,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
            )
            lines_drawn.append(segment)
            current_line_ids.append(line_id)
            start_x = ev.x
            start_y = ev.y

        def on_release(ev):
            nonlocal start_x, start_y
            start_x = None
            start_y = None

        c.bind("<ButtonPress-1>", lambda e: on_press(e))
        c.bind("<B1-Motion>", lambda e: on_drag(e))
        c.bind("<ButtonRelease-1>", lambda e: on_release(e))

        return data

    def add_canvas():
        idx = len(canvases)
        data = make_canvas_data(
            idx,
            bg="white",
            jitter=JITTER_AMOUNT,
            weight=LINE_WEIGHT,
        )
        canvases.append(data)
        rb = ttk.Radiobutton(
            selector_buttons_frame,
            text=f"Canvas {idx + 1}",
            variable=current_canvas_var,
            value=idx,
            command=raise_current_canvas,
        )
        rb.pack(side=tk.LEFT, padx=(0, 6))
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
            canvas_bg_var.set(data["bg_color"])
            canvas_bg_swatch["bg"] = data["bg_color"]

    def raise_current_canvas():
        i = current_canvas_var.get()
        if 0 <= i < len(canvases):
            canvases[i]["frame"].tkraise()
            sync_controls_from_canvas()

    # Create initial two canvases
    add_canvas()
    add_canvas()
    current_canvas_var.set(0)
    raise_current_canvas()

    ttk.Button(selector_frame, text="+", width=3, command=add_canvas).pack(
        side=tk.LEFT, padx=(8, 0)
    )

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

    jitter_amount_var.trace_add("write", _write_jitter_to_canvas)
    line_weight_var.trace_add("write", _write_weight_to_canvas)

    def apply_jitter():
        i = current_canvas_var.get()
        if i < 0 or i >= len(canvases):
            root.after(JITTER_INTERVAL_MS, apply_jitter)
            return
        data = canvases[i]
        c = data["canvas"]
        lines_drawn = data["lines_drawn"]
        current_line_ids = data["current_line_ids"]
        for line_id in current_line_ids:
            c.delete(line_id)
        current_line_ids.clear()
        amount = data["jitter_amount"]
        weight = data["line_weight"]
        for (x1, y1, x2, y2, color) in lines_drawn:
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
