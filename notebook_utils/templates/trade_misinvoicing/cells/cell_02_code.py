# Standard scientific computing imports
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import hashlib
import datetime
import os
import sys
from pathlib import Path

# Add project root to sys.path to enable importing from the custom src directory
sys.path.append(str(Path('..').resolve()))
sys.path.append(str(Path('.').resolve()))

# Load custom OOP pipeline modules developed for this project
from src.data_loader import DataLoader
from src.data_cleaner import DataCleaner
from src.model_trainer import ModelTrainer
from src.model_evaluator import ModelEvaluator

# Establish outputs folder for saving CSVs, JSONs, XMLs, and visualizations
root_dir = Path('.').resolve()
if not (root_dir / 'notebooks').exists() and (root_dir / '../notebooks').resolve().exists():
    root_dir = (root_dir / '..').resolve()
out_dir = root_dir / 'outputs'
out_dir.mkdir(exist_ok=True)

# Target parameters for operational compliance & fairness
TARGET_RECALL = 0.8
OPERATIONAL_THRESHOLD = 0.5

# Seed random generators to ensure deterministic runs and reproducible metrics
np.random.seed(42)
sns.set_theme(style='darkgrid')
print('Setup and imports complete!')
