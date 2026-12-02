import sys
from PIL import Image
out, S, fs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
sheet = Image.new('RGB', (S * len(fs), S), 'white')
for i, f in enumerate(fs):
    im = Image.open(f).convert('RGBA'); b = im.getbbox()
    if b: im = im.crop(b)
    im.thumbnail((S, S)); sheet.paste(im, (i * S, 0), im)
sheet.save(out)
