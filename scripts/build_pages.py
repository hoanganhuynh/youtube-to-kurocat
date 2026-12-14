"""Fingerprint assets so Pages never mixes a new HTML page with old JavaScript."""
import hashlib
import shutil
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
destination = root / "_site"
shutil.copytree(root / "web", destination, dirs_exist_ok=True)
html = (destination / "index.html").read_text()
downloads = destination / 'downloads'
downloads.mkdir(exist_ok=True)
bundle = downloads / 'kurocat-connector.zip'
with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as archive:
    for name in ['kurocat_bridge.py', 'Connect KuroCat.command', 'Connect KuroCat.cmd', 'README.md']:
        archive.write(root / 'bridge' / name, 'KuroCat Connector/' + name)
    archive.write(root / 'kurocat_link.py', 'KuroCat Connector/kurocat_link.py')
digest = hashlib.sha256(bundle.read_bytes()).hexdigest()[:12]
bundle.rename(downloads / f'kurocat-connector.{digest}.zip')
html = html.replace('./downloads/kurocat-connector.zip', f'./downloads/kurocat-connector.{digest}.zip')
for name in ("app.js", "style.css"):
    path = destination / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    hashed = f"{path.stem}.{digest}{path.suffix}"
    path.rename(destination / hashed)
    html = html.replace(f"./{name}", f"./{hashed}")
(destination / "index.html").write_text(html)
print("Built fingerprinted Pages assets in _site/.")
