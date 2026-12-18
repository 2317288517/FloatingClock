from pathlib import Path
from PIL import Image, ImageDraw

Path('assets').mkdir(exist_ok=True)
image = Image.new('RGBA', (256, 256))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((0, 0, 255, 255), radius=64, fill='#182536')
draw.ellipse((48, 48, 208, 208), outline='#79e5d2', width=16)
draw.line((128, 84, 128, 132, 168, 152), fill='#79e5d2', width=16)
image.save('assets/clock.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
