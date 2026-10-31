"""
Reusable CLI and wrapper delegating to create_notebook.run_notebook.
Maintained for backwards-compatibility.
"""
import sys
import os

# Ensure package import works
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from notebook_utils import run_notebook

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_notebook.py <path_to_notebook.ipynb> [output_path.ipynb] [--cwd DIR] [--timeout SEC]")
        sys.exit(1)

    nb_file = sys.argv[1]
    out_file = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None
    
    cwd = None
    timeout = 600
    for i, arg in enumerate(sys.argv):
        if arg == "--cwd" and i + 1 < len(sys.argv):
            cwd = sys.argv[i + 1]
        elif arg == "--timeout" and i + 1 < len(sys.argv):
            timeout = int(sys.argv[i + 1])

    run_notebook(nb_file, output_path=out_file, working_dir=cwd, timeout=timeout)
