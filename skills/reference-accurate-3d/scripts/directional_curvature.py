#!/usr/bin/env python3
"""Signed directional curvature on an ordered, actual 3D surface grid.

Input .npy: [rows(v), columns(u), 3] coordinates in metres (mid-surface if shell).
Output .npz numeric k_u,k_v (1/metre), valid mask, and optional UV-domain PNG diagnostic.
Not a monocular curvature prediction. Not a general irregular-mesh or principal-curvature fit.
"""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image


def signed_curvature(grid):
    p=np.asarray(grid,float)
    if p.ndim!=3 or p.shape[2]!=3 or min(p.shape[:2])<3 or not np.isfinite(p).all():
        raise ValueError("Expected a finite ordered [v,u,3] grid at least 3 by 3")
    du0=p[1:-1,1:-1]-p[1:-1,:-2];du1=p[1:-1,2:]-p[1:-1,1:-1]
    dv0=p[1:-1,1:-1]-p[:-2,1:-1];dv1=p[2:,1:-1]-p[1:-1,1:-1]
    def dvec(a,b):
        la=np.linalg.norm(a,axis=2,keepdims=True)
        lb=np.linalg.norm(b,axis=2,keepdims=True)
        ok=(la[:,:,0]>1e-10)&(lb[:,:,0]>1e-10)
        an=a/np.maximum(la,1e-10);bn=b/np.maximum(lb,1e-10)
        deriv=(bn-an)/np.maximum((la+lb)*.5,1e-10)
        return an+bn,deriv,ok
    tu,du,oku=dvec(du0,du1);tv,dv,okv=dvec(dv0,dv1)
    # Document orientation: normal = tv x tu. Reversing axis order flips sign.
    # This sign convention matches convex/ridge positive for the example grid orientation.
    n=np.cross(tv,tu);ln=np.linalg.norm(n,axis=2,keepdims=True)
    valid=oku&okv&(ln[:,:,0]>1e-10);n/=np.maximum(ln,1e-10)
    k_u=-np.sum(du*n,axis=2);k_v=-np.sum(dv*n,axis=2)
    U=np.full(p.shape[:2],np.nan);V=U.copy();mask=np.zeros(p.shape[:2],bool)
    U[1:-1,1:-1]=np.where(valid,k_u,np.nan);V[1:-1,1:-1]=np.where(valid,k_v,np.nan)
    mask[1:-1,1:-1]=valid
    if not mask.any():raise ValueError("No valid interior grid samples")
    return U,V,mask


def color(k,valid,scale):
    if not np.isfinite(scale) or scale<=0:raise ValueError("scale must be positive in inverse metres")
    q=np.where(valid,np.clip(k/scale,-1.,1.),0.)
    a=np.zeros((*q.shape,4),dtype=np.uint8)
    a[:,:,0]=np.uint8(np.maximum(q,0)*255)
    a[:,:,2]=np.uint8(np.maximum(-q,0)*255)
    a[:,:,1]=np.where(valid,14,0);a[:,:,3]=np.where(valid,255,0)
    return a


def self_test():
    r=.12;u=np.linspace(0,1.3,101);v=np.linspace(0,.4,51)
    t,z=np.meshgrid(u,v);p=np.stack((r*np.cos(t),r*np.sin(t),z),axis=-1)
    ku,kv,ok=signed_curvature(p)
    assert np.max(np.abs(np.abs(ku[ok])-1/r))<1e-4
    assert np.max(np.abs(kv[ok]))<1e-8
    # planar and reversed orientation
    flat=np.stack((t,z,np.zeros_like(t)),axis=-1);a,b,m=signed_curvature(flat)
    assert np.max(np.abs(a[m]))<1e-8 and np.max(np.abs(b[m]))<1e-8
    rr,_,m2=signed_curvature(p[::-1,:,:]);assert np.isclose(np.nanmedian(ku),-np.nanmedian(rr))
    assert color(ku,ok,20).shape==(*ku.shape,4)
    print("PASS analytical cylinder radius 0.12m, plane, reversed sign, RGBA map")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sp=parser.add_subparsers(dest="cmd",required=True)
    sp.add_parser("self-test")
    cp=sp.add_parser("map");cp.add_argument("grid",type=Path);cp.add_argument("output",type=Path)
    cp.add_argument("--png-prefix",type=Path);cp.add_argument("--scale",type=float,default=35)
    a=parser.parse_args()
    if a.cmd=="self-test":return self_test()
    g=np.load(a.grid,allow_pickle=False)
    ku,kv,valid=signed_curvature(g)
    output=a.output if str(a.output).endswith(".npz") else Path(str(a.output)+".npz")
    pngs=[Path(str(a.png_prefix)+"-"+n+".png") for n in ("u","v")] if a.png_prefix else []
    if any(p.exists() or p.is_symlink() for p in [output,*pngs]):
        raise FileExistsError("Use new output filenames for the curvature maps")
    with output.open("xb") as stream:
        np.savez_compressed(stream,k_u=ku,k_v=kv,valid=valid)
    for path,k in zip(pngs,(ku,kv)):
        with path.open("xb") as stream:
            Image.fromarray(color(k,valid,a.scale)).save(stream,format="PNG")
    print("valid",int(valid.sum()),"u curvature range",float(np.nanmin(ku)),float(np.nanmax(ku)),"v curvature range",float(np.nanmin(kv)),float(np.nanmax(kv)))
if __name__=="__main__":main()
