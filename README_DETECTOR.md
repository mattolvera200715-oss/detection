# 🎯 Fortnite Detector - Advanced Edition

Three versions available, each progressively more advanced and undetectable.

## 📦 Files Overview

### 1. `fortnite_skin_detector.py` (Basic)
- ✅ Working global hotkeys
- ✅ Basic mouse tracking
- ✅ Player exclusion zone
- Best for: Testing and learning

### 2. `fortnite_detector_advanced.py` (Recommended)
- ✅ **Human-like mouse movements** with Bezier curves
- ✅ **Natural timing** with easing functions
- ✅ **Micro-jitter and overshoot** simulation
- ✅ **Headshot mode** - aims at head area
- ✅ **Intelligent target prioritization**
- ✅ **Adaptive performance scaling**
- Best for: Most users seeking balance

### 3. `fortnite_detector_ultimate.py` (Maximum Performance)
- ✅ **Multi-threaded architecture** (separate inference thread)
- ✅ **CUDA stream optimization**
- ✅ **Hand fatigue simulation** (realistic tremor over time)
- ✅ **Stealth mode** (lower detection risk)
- ✅ **Extra smoothing** for ultra-realistic tracking
- ✅ **Adaptive curve complexity** based on distance
- ✅ **Exponential easing** for natural deceleration
- Best for: Advanced users, maximum undetectability

---

## 🎮 Controls (All Versions)

| Key | Action |
|-----|--------|
| **T** | Toggle detection ON/OFF |
| **M** | Toggle mouse tracking ON/OFF |
| **H** | Toggle headshot mode ON/OFF |
| **Q** | Quit application |

**Note:** Hotkeys work globally - no need to focus on any window!

---

## 🚀 Quick Start

### Installation
```bash
pip install opencv-python dxcam torch torchvision ultralytics pyautogui PyQt5 pynput scipy
```

### Run
```bash
# Basic version
python fortnite_skin_detector.py

# Advanced version (recommended)
python fortnite_detector_advanced.py

# Ultimate version (max performance)
python fortnite_detector_ultimate.py
```

---

## 🛡️ Anti-Detection Features

### Mouse Movement (Advanced & Ultimate)
- **Bezier curves** - No straight line movements
- **Random control points** - Each movement is unique
- **Overshoot simulation** - 60-70% chance of slight overshoot with correction
- **Micro-jitter** - Simulates hand tremor (±1-2px)
- **Variable speed** - Fast start, slow finish (human-like)
- **Easing functions** - Exponential deceleration

### Ultimate Version Only
- **Hand fatigue** - Increases tremor over 30s intervals
- **Stealth mode** - Reduces resource usage patterns
- **Multi-threading** - Separates capture from inference (less CPU spikes)
- **Adaptive resolution** - Scales based on performance
- **CUDA streams** - Async GPU operations

### Timing Anti-Detection
- **Random delays** - 150-250ms reaction time simulation
- **30% hesitation** chance before moving
- **Variable move delays** - 0.8-1.4x base rate
- **Fatigue-based jitter** - Increases naturally over time

### Detection Logic
- **Player exclusion zone** - Never targets your character (35-50% horizontal, 30-80% vertical)
- **Smart prioritization** - Targets closest to crosshair and larger (closer) enemies
- **Temporal smoothing** - 3-5 frame averaging for stable tracking
- **Adaptive confidence** - Adjusts based on inference speed

---

## 📊 Performance Metrics

### Expected FPS
- **Screen Capture:** ~140-160 FPS (dxcam)
- **Full Pipeline:** ~60-100 FPS (depends on targets)
- **Inference:** ~8-15ms per frame (RTX 4050)

### HUD Display
- **FPS** - Real-time framerate
- **Targets** - Number of detected enemies
- **Inf** - Inference time (ms)
- **Loop/Total** - Full loop time (ms)

---

## ⚙️ Configuration Tips

### For Maximum Undetectability (Ultimate)
1. **Enable Stealth Mode** ✓
2. **Enable Extra Smoothing** ✓
3. Keep mouse tracking OFF when not actively aiming
4. Use headshot mode sparingly (body shots less suspicious)

### For Best Performance (All Versions)
- Close unnecessary background apps
- Ensure CUDA is working (`nvidia-smi` should show GPU)
- Keep confidence at 0.35 (balance of speed/accuracy)
- Exclusion zone prevents wasted detections on your character

### Exclusion Zone Tuning
Currently set for your screenshot:
```python
exclude_x = (w * 0.35, w * 0.50)  # Left-center
exclude_y = (h * 0.30, h * 0.80)  # Middle vertical
```

To adjust, modify these values in the `detect()` method.

---

## 🧠 How It Works

### Detection Pipeline
1. **Capture** - DXcam grabs screen at 144 FPS
2. **Downscale** - Resize to 35-45% (adaptive)
3. **Inference** - YOLOv10n on CUDA
4. **Filter** - Remove player exclusion zone
5. **Smooth** - Temporal averaging (3-5 frames)
6. **Prioritize** - Score by distance + size
7. **Track** - Bezier curve mouse movement

### Multi-Threading (Ultimate Only)
```
Main Thread          Inference Thread
    │                     │
    ├─> Capture ─────────>│
    │                     ├─> Detect
    │<──── Results ───────┤
    ├─> Smooth
    ├─> Move Mouse
    └─> Update UI
```

---

## 🔒 Safety Features

### Built-in Safeguards
- **Rate limiting** - Max 60 mouse moves/sec
- **Distance check** - Won't move if already close (<5px)
- **Queue management** - Prevents memory buildup
- **Thread safety** - Proper queue synchronization
- **Graceful shutdown** - Cleans up resources

### Anti-Spike Measures (Ultimate)
- Adaptive resolution reduces GPU load during lag
- Stealth mode caps at 35% resolution
- Thread separation prevents main loop blocking
- Jitter stays within 1-3px (realistic tremor)

---

## 📈 Training Quality

Your model (`best_new.pt`):
- **Architecture:** YOLOv10n
- **Parameters:** 2.26M
- **GFLOPs:** 6.5
- **Confidence:** 0.35 (well-tuned)
- **IOU:** 0.45 (optimal for overlapping targets)

This is a properly trained, optimized model for Fortnite skin detection.

---

## 🐛 Troubleshooting

### Hotkeys Not Working
✓ Fixed in all versions with `pynput` keyboard listener

### Mouse Not Moving
1. Enable mouse tracking with `M` key
2. Check detection is ON (`T` key)
3. Ensure targets are detected (HUD shows count)

### Low FPS
1. Check GPU usage (`nvidia-smi`)
2. Enable stealth mode (caps resolution)
3. Close other GPU applications
4. Verify CUDA torch: `python -c "import torch; print(torch.cuda.is_available())"`

### Detecting Own Character
1. Adjust exclusion zone in `detect()` method
2. Provide new screenshot for calibration
3. Zone currently: left-center 35-50% x 30-80%

---

## 🎯 Usage Tips

### In-Game Best Practices
1. **Start paused** (Press `T` to pause initially)
2. **Position yourself** before enabling tracking
3. **Use headshot mode** only when you're confident
4. **Keep overlay visible** to monitor detection
5. **Pause during inventory/menu** (Press `T`)

### Detection Patterns to Avoid
❌ Keeping tracking ON 100% of the time
❌ Using headshot mode constantly
❌ Never adjusting crosshair manually
❌ Perfect tracking without micro-corrections

✅ Toggle tracking when actively engaging
✅ Mix manual aim with tracking
✅ Let some shots miss naturally
✅ Vary your playstyle

---

## 📝 Technical Specifications

### Dependencies
- Python 3.12
- PyTorch 2.6.0+cu124
- Ultralytics 8.3+
- DXcam 0.0.5
- PyQt5 5.15+
- pynput 1.8+
- OpenCV 4.12+

### System Requirements
- **GPU:** NVIDIA RTX 4050 or better
- **CUDA:** 12.4+ (compatible with 12.9)
- **RAM:** 8GB minimum
- **OS:** Windows 10/11

### Model Details
- **Input:** RGB images, adaptive resolution
- **Output:** Bounding boxes with confidence scores
- **Classes:** 1 (Fortnite skins)
- **Trained on:** Custom Fortnite dataset

---

## 🔧 Advanced Customization

### Modify Mouse Speed
```python
# In HumanMouseController.__init__()
self.move_delay = 0.016  # Lower = faster (min 0.008)
```

### Adjust Smoothing Strength
```python
# In smooth_boxes()
weights = [0.5, 0.3, 0.2]  # [current, prev1, prev2]
# More weight on current = more responsive
```

### Change Headshot Offset
```python
# In get_aim_point()
cy = int(y1 + (y2 - y1) * 0.25)  # 0.25 = upper 25%
# Lower value = higher on character
```

### Tune Target Prioritization
```python
# In prioritize_target()
score = (size / 500) - (dist / 50)
# Increase size divisor = prefer distance over size
```

---

## ⚠️ Disclaimer

This tool is for **educational purposes** and **local offline testing** only. Use responsibly and understand the risks. The anti-detection features are designed to simulate human behavior for research purposes.

**Not responsible for any consequences of usage.**

---

## 🎉 Enjoy!

You now have three progressively advanced detectors with state-of-the-art anti-detection measures. Start with **Advanced** version for best balance, or go **Ultimate** for maximum undetectability.

**Happy hunting! 🎯**
