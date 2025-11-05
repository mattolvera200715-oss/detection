# 🎯 Quick Start Guide - Fortnite Detector Ultimate v2.0

## 🚀 Launch

```bash
python fortnite_detector_ultimate.py
```

## ⌨️ Essential Hotkeys

| Key | Action |
|-----|--------|
| **T** | Turn ON/OFF |
| **U** | Mouse Tracking |
| **O** | Self-Exclude |
| **Q** | Quit |

## 🎚️ Recommended Settings

### For Best Undetectability:
- **Speed**: 45-55
- **Smoothing**: 50-60%
- **Aim Offset**: 0%
- **Stealth Mode**: ✅ ON
- **Extra Smoothing**: ✅ ON

### For Aggressive Play:
- **Speed**: 70-80
- **Smoothing**: 30-40%
- **Aim Offset**: -10%
- **Stealth Mode**: ❌ OFF
- **Extra Smoothing**: ❌ OFF

## 🎓 Training New Models

Run one of these in order of preference:

```bash
# Best: Reliable & Fast (75 epochs, ~2-3 hours)
python train_reliable.py

# Good: Enhanced (100 epochs, ~3-4 hours)
python train_enhanced_v1.py

# Max: Aggressive (120 epochs, ~4-5 hours)
python train_enhanced_v2.py
```

## 🔍 Anti-Detection Features

The detector automatically:
- ✅ Varies mouse movement patterns every 45-90s
- ✅ Adds random micro-pauses (50-150ms)
- ✅ Simulates human reaction time (150-350ms)
- ✅ Builds up fatigue with hand tremors
- ✅ Randomizes all timing by ±30%
- ✅ Uses 4 different movement styles

## ⚡ Pro Tips

1. **Always use Stealth Mode** for best results
2. **Adjust Speed slider** based on your playstyle
3. **Press T to pause** when not playing
4. **Self-Exclude prevents targeting yourself** (center screen)
5. **Drag the HUD** to reposition it anywhere
6. **Hotkeys work even when HUD is minimized**

## 🛠️ Troubleshooting

**Hotkeys not working?**
- Check console for "ON/OFF" messages
- Try pressing Caps Lock off

**Low FPS?**
- Lower Speed slider
- Disable Extra Smoothing
- Close other applications

**Mouse too slow/fast?**
- Adjust Speed slider (default: 50)
- Try Smoothing at 40-70%

**Training crashes?**
- Use `train_reliable.py` instead
- Close other GPU applications
- Reduce batch size in script

## 📊 What to Expect

- **Screen Capture**: 140-160 FPS
- **Detection Range**: 5-500 pixels
- **Mouse Response**: 2-5ms base delay
- **Reaction Time**: 150-350ms simulated
- **Pattern Switch**: Every 45-90 seconds

## 🎮 Movement Patterns

The detector cycles through:
1. **Smooth** - Fluid, natural movement
2. **Jittery** - Quick, nervous adjustments
3. **Confident** - Fast, direct tracking
4. **Cautious** - Slow, careful movement

You'll never see the same pattern twice!

---

**Need Help?** Check `ENHANCEMENTS_SUMMARY.md` for detailed info.

**Version**: 2.0 Enhanced Undetectable
