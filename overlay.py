from dataclasses import dataclass
import threading
import tkinter as tk


@dataclass
class _OverlayState:
    text: str = ""
    running: bool = False


class StatusOverlay:
    """Simple always-on-top status overlay in the top-right corner (Windows/macOS)."""

    def __init__(self, initial_text: str = "Running") -> None:
        self._state = _OverlayState(text=initial_text, running=False)
        self._thread: threading.Thread | None = None
        self._root: tk.Tk | None = None
        self._label: tk.Label | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._state.running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def update_text(self, text: str) -> None:
        self._state.text = text
        if self._label is not None:
            try:
                self._label.config(text=text)
            except Exception:
                pass

    def stop(self) -> None:
        self._state.running = False
        if self._root is not None:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass

    # Internal
    def _run_loop(self) -> None:
        self._root = tk.Tk()
        self._root.title("StatusOverlay")
        self._root.overrideredirect(True)  # no window chrome
        try:
            # semi-transparent window (may vary by platform/WMs)
            self._root.wm_attributes("-topmost", 1)
            self._root.wm_attributes("-alpha", 0.8)
        except Exception:
            pass

        pad = 8
        w, h = 300, 45
        screen_w = self._root.winfo_screenwidth()
        x = max(0, screen_w - w - 15)
        y = 15
        self._root.geometry(f"{w}x{h}+{x}+{y}")

        frame = tk.Frame(self._root, bg="#141423", highlightthickness=2, 
                        highlightbackground="#00d4ff", highlightcolor="#00d4ff")
        frame.pack(fill="both", expand=True, padx=1, pady=1)
        
        # Inner frame for gradient effect
        inner_frame = tk.Frame(frame, bg="#1a1a2e")
        inner_frame.pack(fill="both", expand=True, padx=3, pady=3)
        
        self._label = tk.Label(
            inner_frame,
            text=self._state.text,
            fg="#00ff88",
            bg="#1a1a2e",
            font=("Segoe UI", 10, "bold"),
            padx=pad,
            pady=pad,
        )
        self._label.pack(fill="both", expand=True)

        def poll_running() -> None:
            if not self._state.running:
                try:
                    self._root.destroy()
                except Exception:
                    pass
                return
            self._root.after(200, poll_running)

        self._root.after(200, poll_running)
        try:
            self._root.mainloop()
        finally:
            self._root = None
            self._label = None
