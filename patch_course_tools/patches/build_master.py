import os
import re

notes_dir = r"d:\courses\pmaide\cse905\lecture notes"
files = [
    ("01_Introduction_to_ML_and_DL.md", "Lecture 01: Introduction to Machine Learning & Deep Learning"),
    ("02_Neural_Networks_and_Backpropagation.md", "Lecture 02: Neural Networks, Deep Learning & Backpropagation"),
    ("03_Convolutional_Neural_Networks.md", "Lecture 03: Convolutional Neural Networks (CNNs)"),
    ("04_Transfer_Multitask_ZeroShot_Learning.md", "Lecture 04: Transfer Learning, Multitask Learning & Zero-Shot Learning"),
    ("05_Recurrent_Neural_Networks.md", "Lecture 05: Recurrent Neural Networks (RNNs) & Sequence Modeling"),
    ("06_Transformers.md", "Lecture 06: Transformers & Self-Attention Architectures"),
    ("07_Regularization_Loss_Functions_Optimizers.md", "Lecture 07: Regularization, Loss Functions, & Optimizers"),
    ("08_Variational_Autoencoders_and_GANs.md", "Lecture 08: Variational Autoencoders (VAEs) & Generative Adversarial Networks (GANs)")
]

out = "# CSE 905: Advanced Machine Learning & Deep Learning\n\n## Consolidated Master Lecture Notes (Lectures 01 - 08)\n\n---\n\n"

for fname, title in files:
    fpath = os.path.join(notes_dir, fname)
    with open(fpath, "r", encoding="utf-8") as f:
        c = f.read().strip()
    
    # Strip any top-level header if present
    c = re.sub(r"^#\s+.*?\n", "", c).strip()
    
    out += f"# {title}\n\n"
    out += c + "\n\n---\n\n"

master_path = os.path.join(notes_dir, "CSE905_Complete_Lecture_Notes.md")
with open(master_path, "w", encoding="utf-8") as f:
    f.write(out)

print(f"Successfully generated master notes: {master_path} ({len(out)} characters)")
