# Fortnite Skin Detector (YOLOv8)

This project contains all the code needed to collect data, train a model, and detect Fortnite skins in real-time.

## 🚀 Full Setup Guide (Start Here)

Follow these steps exactly to get everything working.

### Step 1: Set Up Your Project Folder

1.  Create a new folder for your project (e.g., `C:\Users\YourName\Desktop\FortniteDetector`).
2.  Save all the files from this guide (`requirements.txt`, `data.yaml`, `data_collector.py`, `train.py`, `fortnite_skin_detector.py`, `README.md`) into that folder.

### Step 2: Set Up VS Code

1.  Open VS Code.
2.  Go to **File > Open Folder...** and select the `FortniteDetector` folder you just created.
3.  Open the VS Code Terminal (**View > Terminal** or `Ctrl+`` `).

### Step 3: Create and Activate the Virtual Environment

Run these commands *one by one* in your VS Code terminal:

```powershell
# 1. Create the virtual environment (a folder named .venv)
python -m venv .venv

# 2. Activate it. You MUST do this every time you open this project.
.\.venv\Scripts\activate