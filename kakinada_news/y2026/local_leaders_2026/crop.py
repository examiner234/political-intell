# Crops the browser screenshot of a lone news photo down to the photo itself (drops the dark page around it) and saves a WebP.
import sys
from PIL import Image
def crop(src,dst,maxw=720):
    im=Image.open(src).convert('RGB')
    g=im.convert('L').point(lambda v:255 if v>40 else 0)
    # the viewer background is ~#0e0e0e; find the box of anything brighter
    box=g.getbbox()
    if box: im=im.crop(box)
    if im.width>maxw: im=im.resize((maxw,round(im.height*maxw/im.width)))
    im.save(dst,'WEBP',quality=78)
    return im.size
if __name__=='__main__':
    print(crop(sys.argv[1],sys.argv[2]))
