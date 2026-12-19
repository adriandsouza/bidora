"""One-time build asset preparation; runtime always serves local files."""
from pathlib import Path
import urllib.request
images={"furniture":"photo-1555041469-a586c61ea9bc","electronics":"photo-1505740420928-5e560c06d30e","watches":"photo-1524805444758-089113d48a6d","home":"photo-1490312278390-ab64016e0aa9","outdoors":"photo-1551632811-561732d1e306","collectibles":"photo-1455390582262-044cdead277a"}
root=Path('/workspace/frontend/public/images')
root.mkdir(parents=True,exist_ok=True)
for name,photo in images.items():
    target=root/f'{name}.jpg'
    if not target.exists():
        urllib.request.urlretrieve(f'https://images.unsplash.com/{photo}?auto=format&fit=crop&w=900&q=85',target)
    print(name,target.stat().st_size)
