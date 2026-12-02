"""
One-time setup: download the small NLTK data packages MediBot can use.

Run this once while online (after `pip install -r requirements.txt`).
Afterwards MediBot runs fully offline. If you skip this step, MediBot still
works using its built-in text normaliser.
"""
import nltk

for pkg in ("wordnet", "omw-1.4"):
    print(f"Downloading NLTK package: {pkg}")
    nltk.download(pkg, quiet=True)
print("Done. MediBot can now run offline.")
