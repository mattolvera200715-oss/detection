import threading
import tkinter as tk

import win32con
import win32gui


class DetectionOverlay:
    """Overlay that draws red boxes on detected players."""

    def __init__(self):
        self._running = False
        self._boxes = []
        self._lock = threading.Lock()
        self._root = None
        self._canvas = None
        self._thread = None

    def start(self) -> None:
        """Start the overlay window in a separate thread."""
        if self._thread and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_overlay, daemon=True)
        self._thread.start()

    def update_boxes(self, boxes: list[tuple[int, int, int, int]]) -> None:
        """Update the detection boxes to draw.

        Args:
            boxes: List of (x1, y1, x2, y2) tuples for bounding boxes
        """
        with self._lock:
            self._boxes = boxes.copy()

    def draw(self) -> None:
        """Draw the boxes - handled by overlay thread."""
        pass  # Drawing happens in the tkinter thread

    def stop(self) -> None:
        """Stop the overlay."""
        self._running = False
        if self._root:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass

    def _run_overlay(self) -> None:
        """Run the overlay window."""
        self._root = tk.Tk()
        self._root.title("Detection Overlay")

        # Get screen size
        screen_width = self._root.winfo_screenwidth()
        screen_height = self._root.winfo_screenheight()

        # Create fullscreen window
        self._root.geometry(f"{screen_width}x{screen_height}+0+0")
        self._root.overrideredirect(True)
        self._root.wm_attributes("-topmost", True)
        self._root.wm_attributes("-transparentcolor", "black")
        self._root.configure(bg="black")

        # Create canvas
        self._canvas = tk.Canvas(
            self._root, width=screen_width, height=screen_height, bg="black", highlightthickness=0
        )
        self._canvas.pack()

        # Make window click-through on Windows
        self._root.update_idletasks()
        try:
            hwnd = self._root.winfo_id()
            extended_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            win32gui.SetWindowLong(
                hwnd,
                win32con.GWL_EXSTYLE,
                extended_style | win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT,
            )
        except Exception:
            pass

        # Start update loop
        self._update_canvas()
        self._root.mainloop()

    def _update_canvas(self) -> None:
        """Update the canvas with current boxes."""
        if not self._running or not self._canvas:
            return

        # Clear canvas
        self._canvas.delete("all")

        # Draw boxes
        with self._lock:
            for x1, y1, x2, y2 in self._boxes:
                # Draw bright red rectangle
                self._canvas.create_rectangle(x1, y1, x2, y2, outline="#FF0000", width=4)

        # Schedule next update (16ms = ~60fps for overlay)
        if self._root:
            self._root.after(16, self._update_canvas)
