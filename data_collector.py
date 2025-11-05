from datetime import datetime
import os
import time

import cv2
import keyboard
import numpy as np
import win32con
import win32gui
import win32ui


class DataCollector:
    def __init__(self, output_dir="datasets/fortnite_skins/raw"):
        self.output_dir = output_dir
        self.create_directories()

    def create_directories(self):
        if not os.path.exists(self.output_dir):
            # Creates datasets/fortnite_skins/raw
            os.makedirs(self.output_dir, exist_ok=True)

    def capture_screen(self):
        # Find the 'Fortnite' window handle
        hwnd = win32gui.FindWindow(None, "Fortnite")
        if hwnd == 0:
            print("❌ Error: 'Fortnite' window not found! Is the game running?")
            return None

        # Get window dimensions
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top

        if width <= 0 or height <= 0:
            print("❌ Error: Fortnite window is minimized or invalid.")
            return None

        # Windows API screenshot logic
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()

        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)

        # Use SRCCOPY to copy window content
        saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)

        # Convert bitmap to numpy array
        bmpstr = saveBitMap.GetBitmapBits(True)
        img = np.frombuffer(bmpstr, dtype="uint8")
        img.shape = (height, width, 4)

        # Clean up
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)

        # Convert from BGRA to BGR for OpenCV
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def run(self):
        print("--- Data Collector Started (Press 'q' to quit) ---")
        print("💡 Focus on the 'Fortnite' window and press 'c' to capture.")

        while True:
            try:
                if keyboard.is_pressed("c"):
                    frame = self.capture_screen()
                    if frame is not None:
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                        filepath = os.path.join(self.output_dir, f"fortnite_{timestamp}.jpg")
                        cv2.imwrite(filepath, frame)
                        print(f"✅ Captured: {filepath}")
                    time.sleep(0.5)  # Throttle captures

                elif keyboard.is_pressed("q"):
                    print("Quitting...")
                    break

                time.sleep(0.01)

            except Exception as e:
                print(f"An error occurred: {e}")
                break


if __name__ == "__main__":
    collector = DataCollector()
    collector.run()
