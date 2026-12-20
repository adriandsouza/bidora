"""Download catalogue photography once; committed files are served offline."""
from pathlib import Path
import urllib.request
photos={
'chair':'photo-1567538096630-e0c55bd6374c','office-chair':'photo-1598300042247-d088f8ab3a91','desk':'photo-1518455027359-f3f8164ba6bd','accent-chair':'photo-1503602642458-232111445657','laptop':'photo-1496181133206-80ce9b88a853','speaker':'photo-1608043152269-423dbba4e7e1','keyboard':'photo-1587829741301-dc798b83add3','monitor':'photo-1527443224154-c4a3942d3acf','camera':'photo-1516035069371-29a1b244cc32','lamp':'photo-1507473885765-e6ed057f782c','rug':'photo-1600166898405-da9535204843','coffee':'photo-1495474472287-4d71bcdd2085','backpack':'photo-1553062407-98eeb64c6a62','tent':'photo-1478131143081-fd1d858f35c2','shoes':'photo-1542291026-7eec264c27ff','bicycle':'photo-1485965120184-e220f721d03e','film-camera':'photo-1452780212940-6f5c0d14d848','chess':'photo-1528819622765-d6bcf132f793','vinyl':'photo-1461360370896-922624d12aa1'}
root=Path('/workspace/frontend/public/images')
for name,photo in photos.items():
    try:
        target=root/f'{name}.jpg'
        if not target.exists():urllib.request.urlretrieve(f'https://images.unsplash.com/{photo}?auto=format&fit=crop&w=900&q=85',target)
        print(name,target.stat().st_size)
    except Exception as error:print(name,type(error).__name__)
