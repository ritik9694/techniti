"""
Run `python build_zip.py` inside the project root to generate `techniti-india-fullstack.zip`
excluding node_modules, virtual environments, and build artifacts.
"""

import os
import zipfile

EXCLUDE_DIRS = {"node_modules", ".git", "__pycache__", "venv", ".venv", "dist"}
OUTPUT_ZIP = "techniti-india-fullstack.zip"

def create_project_zip():
    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk("."):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for file in files:
                if file == OUTPUT_ZIP:
                    continue
                filepath = os.path.join(root, file)
                arcname = os.path.relpath(filepath, ".")
                zf.write(filepath, arcname)
    print(f"Created {OUTPUT_ZIP} successfully.")

if __name__ == "__main__":
    create_project_zip()