# Enable automatic reloading of modified local source files in active Jupyter sessions
try:
    from IPython import get_ipython
    ipy = get_ipython()
    if ipy is not None:
        ipy.run_line_magic('load_ext', 'autoreload')
        ipy.run_line_magic('autoreload', '2')
except ImportError:
    pass

# Detect if running in Google Colab vs local Jupyter
try:
    import google.colab
    IN_COLAB = True
    print("✓ Running in Google Colab environment")
except ImportError:
    IN_COLAB = False
    print("✓ Running in local Jupyter environment")

# If running in Google Colab, mount Google Drive and change directory to the project workspace
if IN_COLAB:
    from google.colab import drive
    import os
    print("Mounting Google Drive...")
    drive.mount('/content/drive')
    
    # Default path to the project's 'notebooks' directory in Google Drive
    drive_notebooks_path = '/content/drive/MyDrive/cse903/project/implementation/notebooks'
    if os.path.exists(drive_notebooks_path):
        os.chdir(drive_notebooks_path)
        print(f"✓ Changed working directory to: {os.getcwd()}")
    else:
        print(f"⚠ WARNING: Directory not found: {drive_notebooks_path}")
        print("  Please verify the project path in Google Drive and run os.chdir() manually.")

# Standard scientific computing and utility imports
import os
import json
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from sklearn.model_selection import train_test_split

# Append project root and notebooks directories to sys.path to enable loading of local packages
script_dir = Path('.').resolve()
sys.path.append(str((script_dir / '..').resolve()))
sys.path.append(str(script_dir.resolve()))

# Load custom pipeline classes developed for data loading, adequacy diagnostics, and modeling
from src.data_loader import DataLoader
from src.data_cleaner import DataCleaner
from src.model_trainer import ModelTrainer
from src.model_evaluator import ModelEvaluator

# Configure plotting theme and create output directory for results
sns.set_theme(style='whitegrid')
OUTPUT_DIR = Path('../outputs')
os.makedirs(str(OUTPUT_DIR), exist_ok=True)
print(f'Setup complete! Output directory set to: {OUTPUT_DIR.resolve()}')
