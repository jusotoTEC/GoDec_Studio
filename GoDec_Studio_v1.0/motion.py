"""Sparse-component postprocessing; coordinates in processed-frame pixels."""
import numpy as np
import cv2
from matplotlib.patches import Rectangle
DEFAULTS=dict(motion_threshold=.035,motion_area=3,motion_kernel=3,motion_padding=1)

def detect(s,threshold=.035,area=3,kernel=3,padding=1):
    if not 0<=threshold<=1 or area<1 or kernel<1 or kernel%2!=1 or padding<0:
        raise ValueError('Use threshold in [0,1], positive area, positive odd kernel and nonnegative padding.')
    mask=(np.abs(s)>threshold).astype(np.uint8)
    if kernel>1: mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((kernel,kernel),np.uint8))
    _,labels,stats,_=cv2.connectedComponentsWithStats(mask,connectivity=8)
    clean=np.zeros_like(mask); boxes=[]; h,w=mask.shape
    for i,(x,y,bw,bh,n) in enumerate(stats[1:],1):
        if n<area: continue
        clean[labels==i]=1; x0=max(0,x-padding); y0=max(0,y-padding); x1=min(w,x+bw+padding); y1=min(h,y+bh+padding)
        boxes.append((int(x0),int(y0),int(x1-x0),int(y1-y0)))
    return clean,boxes

def options(c): return [c.get(k,v) for k,v in DEFAULTS.items()]
def draw(ax,a,boxes):
    ax.imshow(a,cmap='gray',vmin=0,vmax=1,interpolation='none')
    for x,y,w,h in boxes: ax.add_patch(Rectangle((x-.5,y-.5),w,h,fill=False,edgecolor='#00e64d',linewidth=1.05))
    ax.axis('off')

def annotated(a,boxes):
    out=cv2.cvtColor(np.uint8(np.clip(a,0,1)*255),cv2.COLOR_GRAY2BGR)
    for x,y,w,h in boxes: cv2.rectangle(out,(x,y),(x+w-1,y+h-1),(0,230,77),1)
    return out
