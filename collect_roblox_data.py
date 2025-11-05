"""
Roblox Data Collector
Collects screenshots for training a Roblox character detector
"""

from datetime import datetime
import os
import time

import cv2
import dxcam

# Create output directory
output_dir = "datasets/roblox_raw"
os.makedirs(output_dir, exist_ok=True)

# Setup capture
print("Initializing screen capture...")
camera = dxcam.create(output_color="RGB")
camera.start(target_fps=60, video_mode=True)
time.sleep(0.5)

print("\n" + "=" * 60)
print("ROBLOX DATA COLLECTOR")
print("=" * 60)
print("\nInstructions:")
print("1. Open Roblox in another window")
print("2. Make sure Roblox characters are visible")
print("3. Press 'C' to capture a screenshot")
print("4. Press 'Q' to quit")
print(f"\nImages will be saved to: {output_dir}")
print("\nTIP: Capture various:")
print("  - Different character skins/avatars")
print("  - Different poses and angles")
print("  - Different lighting conditions")
print("  - At least 100-200 images for good training")
print("=" * 60)

count = 0

try:
    while True:
        # Get frame
        frame = camera.get_latest_frame()
        if frame is None:
            continue

        # Display instructions overlay
        display = frame.copy()
        cv2.putText(
            display, f"Captured: {count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2
        )
        cv2.putText(
            display,
            "Press 'C' to capture, 'Q' to quit",
            (10, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )

        # Show preview (resized)
        preview = cv2.resize(display, (960, 540))
        cv2.imshow("Roblox Data Collector", preview)

        # Handle keys
        key = cv2.waitKey(1) & 0xFF

        if key == ord("c"):
            # Capture
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filepath = os.path.join(output_dir, f"roblox_{timestamp}.jpg")
            cv2.imwrite(filepath, cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
            count += 1
            print(f"✅ Captured #{count}: {filepath}")

        elif key == ord("q"):
            break

finally:
    camera.stop()
    cv2.destroyAllWindows()
    print(f"\n✅ Collection complete! Captured {count} images")
    print("\nNext steps:")
    print("1. Label the images using Roboflow, LabelImg, or CVAT")
    print("2. Export in YOLOv8 format")
    print("3. Place in datasets/roblox/")
    print("4. Run training with train_roblox.py")
