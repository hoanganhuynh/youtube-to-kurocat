"""Fingerprint assets so Pages never mixes a new HTML page with old JavaScript."""
import hashlib
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
destination = root / "_site"
shutil.copytree(root / "web", destination, dirs_exist_ok=True)
html = (destination / "index.html").read_text()
for name in ("app.js", "style.css"):
    path = destination / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    hashed = f"{path.stem}.{digest}{path.suffix}"
    path.rename(destination / hashed)
    html = html.replace(f"./{name}", f"./{hashed}")
(destination / "index.html").write_text(html)
print("Built fingerprinted Pages assets in _site/.")
