"""Sample UV triangles at texel centers. Count conflicts on distinct representatives only."""
import numpy as np

def ownership(objects,res,split=None):
    owner=np.full((res,res),-1,np.int32)
    conflict=np.zeros((res,res),bool)
    area=0.0
    for index,o in enumerate(objects):
        me=o.data
        uv=me.uv_layers.active.data
        me.calc_loop_triangles()
        for f in me.loop_triangles:
            p=np.array([uv[k].uv[:] for k in f.loops])*res
            x0,y0=np.maximum(np.floor(p.min(0)).astype(int),0)
            x1,y1=np.minimum(np.ceil(p.max(0)).astype(int),res)
            if x1<=x0 or y1<=y0:continue
            u,v=p[1:]-p[0]
            det=u[0]*v[1]-u[1]*v[0]
            area+=abs(det)*.5
            if abs(det)<1e-12*res**2:
                if split is not None:split.add((index,f.polygon_index))
                continue
            x=np.arange(x0,x1)[None,:]+.5-p[0,0]
            y=np.arange(y0,y1)[:,None]+.5-p[0,1]
            a=(x*v[1]-y*v[0])/det
            b=(y*u[0]-x*u[1])/det
            inside=(a>1e-7)&(b>1e-7)&(a+b<1-1e-7)
            region=owner[y0:y1,x0:x1]
            overlap=inside&(region>=0)
            if split is not None and overlap.any():split.add((index,f.polygon_index))
            conflict[y0:y1,x0:x1]|=overlap
            region[inside]=index
    return owner,dict(area_fraction=area/res**2,occupied_pixels=int((owner>=0).sum()),
                      conflict_pixels=int(conflict.sum()),resolution=res)
