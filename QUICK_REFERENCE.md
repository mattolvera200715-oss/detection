# 🚀 QUICK REFERENCE GUIDE

## ⚡ INSTANT SETUP

### Start the Detector
```bash
python fortnite_detector_ultimate.py
```

### Best Settings for Most Users
- **Mode**: Balanced ✅
- **Confidence**: 15%
- **IOU**: 38%
- **Speed**: 1.0x (50)
- **Smoothing**: 50%
- **Stealth**: ON
- **Self-Exclude**: ON

---

## 🎮 HOTKEY CHEAT SHEET

```
T = Detection ON/OFF
U = Mouse Tracking ON/OFF
O = Self-Exclude ON/OFF
H = Headshot Mode
L = Stealth Mode
P = Extra Smoothing
6 = Long Range
8/9/0 = Switch Models
Q = Quit
```

---

## ⚙️ TUNING GUIDE

### If Detection is TOO SLOW
1. Lower confidence to 12-13%
2. Increase mouse speed to 1.2-1.5x
3. Reduce smoothing to 30-40%
4. Turn OFF stealth mode

### If Detection is TOO SENSITIVE
1. Raise confidence to 18-20%
2. Increase IOU to 42-45%
3. Decrease mouse speed to 0.8x
4. Increase smoothing to 60-70%

### If Missing Distant Targets
1. Enable Long Range mode (6)
2. Lower confidence to 10-12%
3. Switch to Ultra mode
4. Increase smoothing to 60%

### If Too Jittery
1. Increase smoothing to 70-80%
2. Enable Extra Smoothing (P)
3. Lower mouse speed to 0.7-0.8x
4. Enable Stealth mode (L)

---

## 📊 PERFORMANCE TARGETS

| Metric | Target | Excellent |
|--------|--------|-----------|
| FPS | 25-35 | 35+ |
| Inference | 12-18ms | <12ms |
| Loop Time | 25-35ms | <25ms |
| Targets | 1-5 | Any |

---

## 🎯 SCENARIO PRESETS

### Close Combat (Buildings)
```
Mode: Speed
Confidence: 18-20%
Speed: 1.3x
Smoothing: 40%
Headshot: OFF
```

### Medium Range (Open Field)
```
Mode: Balanced
Confidence: 15%
Speed: 1.0x
Smoothing: 50%
Long Range: OFF
```

### Long Range (Sniper)
```
Mode: Ultra
Confidence: 8-10%
Speed: 0.5-0.7x
Smoothing: 70%
Long Range: ON
Headshot: ON
```

### Speed Run (Fast Targets)
```
Mode: Speed
Confidence: 20%
Speed: 1.5x
Smoothing: 30%
Stealth: OFF
```

---

## 🔧 TROUBLESHOOTING

### Low FPS (<20)
- Close background apps
- Lower confidence (increases speed)
- Check GPU usage
- Switch to ONNX/TensorRT model

### Missing Targets
- Lower confidence (15% → 12%)
- Enable Long Range
- Check self-exclude zone
- Try Ultra mode

### Mouse Too Fast
- Lower mouse speed slider
- Increase smoothing
- Enable Stealth mode
- Try Accuracy mode

### Mouse Too Slow
- Increase mouse speed slider
- Lower smoothing
- Disable Stealth mode
- Try Speed mode

---

## 💡 PRO TIPS

1. **Start with defaults** - They're optimized for most scenarios
2. **Use stealth mode** - More natural, harder to detect
3. **Self-exclude ON** - Prevents targeting your own character
4. **Long range for sniping** - Catches distant 30x30px targets
5. **Headshot mode for precision** - Aims at top 25% of hitbox
6. **Smoothing trades speed for stability** - Find your balance
7. **Speed mode for building fights** - Maximum responsiveness
8. **Ultra mode for maximum detection** - Catches everything

---

## 📈 OPTIMIZATION MATRIX

| Priority | Confidence | IOU | Speed | Smoothing |
|----------|-----------|-----|-------|-----------|
| **Speed** | 18-22% | 40-45% | 1.3-1.5x | 30-40% |
| **Balance** | 15-18% | 38-42% | 0.9-1.1x | 45-55% |
| **Accuracy** | 10-15% | 32-38% | 0.6-0.9x | 55-70% |
| **Stealth** | 15-18% | 38-40% | 0.8-1.0x | 50-60% |

---

## 🎨 COLOR CODES

### Overlay Colors
- **Cyan borders** = Active target
- **Red crosshair** = Aim point
- **Numbered labels** = Target priority (1-9)

### UI Status Colors
- **Green** = System Active
- **Orange** = System Paused
- **Cyan** = Enabled Feature
- **Gray** = Disabled Feature

---

## 🏆 BEST PRACTICES

1. ✅ Always start with **Balanced mode**
2. ✅ Keep **Stealth mode ON** for naturalness
3. ✅ Enable **Self-Exclude** to avoid self-targeting
4. ✅ Use **Long Range** for sniper scenarios
5. ✅ Enable **Headshot** for precision elimination
6. ✅ Adjust **Smoothing** based on feel
7. ✅ Monitor **FPS** - keep above 25
8. ✅ Watch **Inference time** - keep under 20ms

---

## 🚨 CRITICAL SETTINGS

### Must Have Enabled
- ✅ **Self-Exclude** (prevents self-targeting)
- ✅ **Stealth Mode** (natural movement)

### Performance Critical
- ⚡ **Confidence**: 15% (default)
- ⚡ **Queue Size**: 1 (hardcoded)
- ⚡ **Mouse Delay**: 1.5ms (hardcoded)

### Accuracy Critical  
- 🎯 **IOU**: 38% (default)
- 🎯 **Max Det**: 35/50 (hardcoded)
- 🎯 **Scale**: 0.58-0.68 (adaptive)

---

**Remember**: These are optimized defaults. Fine-tune to your preference!
