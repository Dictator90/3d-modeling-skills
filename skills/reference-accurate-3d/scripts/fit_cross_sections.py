#!/usr/bin/env python3
"""Fit an elliptical section family to registered multi-view curve traces.

The fitted geometry is a hypothesis, not a reconstruction of hidden surfaces.
Input projections must already be calibrated and fixed; this program never fits cameras.
"""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

def dense(line, step=3.0):
    p=np.asarray(line,float)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<2 or not np.isfinite(p).all():
        raise ValueError("Each trace needs >=2 finite [x,y] points")
    return np.concatenate([np.linspace(a,b,max(2,int(np.linalg.norm(b-a)/step)+1)) for a,b in zip(p[:-1],p[1:])])

def section_points(x,i,n,anchor):
    """x=[cx,cy,a,b,z0,rx0,ry0,...]. Ring planes: z=z0+a*rx*cos+b*ry*sin."""
    cx,cy,a,b=x[:4];z,rx,ry=x[4+3*i:7+3*i]
    if rx<=0 or ry<=0:raise ValueError("Positive radii required")
    za=x[4+3*anchor];d=z-za
    t=np.linspace(0,2*np.pi,n+1)
    return np.stack((cx-a*d+rx*np.cos(t),cy-b*d+ry*np.sin(t),z+a*rx*np.cos(t)+b*ry*np.sin(t),np.ones_like(t)),axis=-1)

def project(points,m):
    q=points@np.asarray(m,float).T
    if not np.isfinite(q).all() or np.any(q[:,2]<=1e-10):
        raise ValueError("Section behind camera / invalid projection")
    return q[:,:2]/q[:,2,None]

def arc(points,which):
    if which=="full":return points
    # Select projected visible outer branch, not necessarily every part of it.
    if which not in ("lower","upper"):raise ValueError("branch must be full, lower or upper")
    p=points[:-1];lo=int(np.argmin(p[:,0]));hi=int(np.argmax(p[:,0]))
    i=int(np.argmax(p[:,1]) if which=="lower" else np.argmin(p[:,1]))
    a=np.concatenate((p[lo:],p[:hi+1])) if lo>hi else p[lo:hi+1]
    inds=set(range(lo,hi+1)) if lo<=hi else set(range(lo,len(p)))|set(range(hi+1))
    if i not in inds:a=np.concatenate((p[hi:],p[:lo+1])) if hi>lo else p[hi:lo+1]
    return a

def solve(cfg):
    names=cfg["sections"]
    if not names or len(set(names))!=len(names):raise ValueError("Unique section names required")
    anchor=names.index(cfg.get("anchor_section",names[0]))
    x0=np.asarray(cfg["initial"],float);xs=np.asarray(cfg.get("start",cfg["initial"]),float)
    lower=np.asarray(cfg["lower"],float);upper=np.asarray(cfg["upper"],float)
    reg=np.asarray(cfg.get("regularization",[0.]*len(x0)),float)
    if any(v.shape!=(4+3*len(names),) for v in [x0,xs,lower,upper,reg]) or np.any(lower>=upper) or np.any(reg<0) or not np.isfinite(np.r_[x0,xs,lower,upper,reg]).all():
        raise ValueError("Parameter length/bounds/regularization mismatch")
    if np.any(lower[5::3]<=0) or np.any(lower[6::3]<=0):raise ValueError("Radius lower bounds must be positive")
    n=int(cfg.get("samples",1440))
    if not 120<=n<=10000:raise ValueError("samples must be 120..10000")
    traces=[]
    for t in cfg["traces"]:
        m=np.asarray(t["projection"],float)
        if m.shape!=(3,4) or np.linalg.matrix_rank(m)<3 or not np.isfinite(m).all():raise ValueError("Invalid 3x4 projection")
        weight=float(t.get("weight",1.0));ew=float(t.get("outer_weight",0.0))
        if not (weight>0 and ew>=0 and np.isfinite([weight,ew]).all()):raise ValueError("Invalid weights")
        outer=t.get("outer_x")
        if outer not in (None,"min","max"):raise ValueError("outer_x must be min or max")
        traces.append((t,names.index(t["section"]),m,dense(t["points"]),weight,outer,ew))
    if not traces:raise ValueError("No reference traces")
    def eval_one(x,t):
        cfg_t,i,m,target,w,outer,ew=t
        p=project(section_points(x,i,n,anchor),m)
        a=arc(p,cfg_t.get("branch","full"))
        _,idx=cKDTree(a).query(target)
        delta=a[idx]-target
        e=0.0
        if outer=="min":e=float(p[:,0].min()-target[:,0].min())
        if outer=="max":e=float(p[:,0].max()-target[:,0].max())
        return delta,e,a
    def residual(x,with_reg=True):
        rr=[]
        for t in traces:
            delta,e,_=eval_one(x,t)
            rr.extend((t[4]*delta).ravel())
            if t[5] is not None:rr.append(t[4]*t[6]*e)
        if with_reg:rr.extend(reg*(x-x0))
        return np.asarray(rr)
    fit=least_squares(residual,xs,bounds=(lower,upper),diff_step=.004,x_scale="jac",max_nfev=int(cfg.get("max_nfev",250)),ftol=1e-8)
    out={"status":"converged" if fit.success else "max_iterations_or_other_stop","message":fit.message,"section_names":names,"anchor_section":names[anchor],"fitted":fit.x.tolist(),"weighted_component_rmse_px_before":float(np.sqrt(np.mean(residual(x0,False)**2))),"weighted_component_rmse_px_after":float(np.sqrt(np.mean(residual(fit.x,False)**2))),"warning":"Analytic nearest projected arc fit; not exact 3D or validated mesh accuracy. Check visible projected actual geometry, held-out samples and physical topology separately.","traces":[]}
    for t in traces:
        before,eb,_=eval_one(x0,t);after,ea,curve=eval_one(fit.x,t)
        out["traces"].append({"name":t[0].get("name",t[0]["section"]),"rmse_before_px":float(np.sqrt(np.mean(np.sum(before**2,axis=1)))),"rmse_after_px":float(np.sqrt(np.mean(np.sum(after**2,axis=1)))),"outer_x_error_before_px":eb,"outer_x_error_after_px":ea,"projected_fitted_branch_px":curve.tolist()})
    return out

def self_test():
    from math import cos,sin
    # Independent orthographic views with different directions, fully measurable curves.
    names=["low","high"];truth=np.array([4.,7.,-.15,.08,18.,12.,8.,33.,9.,6.])
    initial=np.array([5.,6.,-.08,.04,17.,10.,10.,31.,10.,7.])
    pr=[[[7,0,0,100],[0,2,-6,350],[0,0,0,1]],[[0,-7,0,250],[3,0,-6,350],[0,0,0,1]]]
    traces=[]
    for i,name in enumerate(names):
        for j,m in enumerate(pr):
            pts=project(section_points(truth,i,1440,0),m)
            traces.append({"name":f"{name}-{j}","section":name,"projection":m,"branch":"lower","points":arc(pts,"lower")[::12].tolist(),"weight":1.})
    cfg={"sections":names,"initial":initial.tolist(),"lower":[0,0,-.4,-.4,10,5,5,25,5,4],"upper":[15,15,.4,.4,25,18,18,40,18,15],"traces":traces,"regularization":[.01]*10}
    out=solve(cfg)
    assert out["weighted_component_rmse_px_after"]<.4,out["weighted_component_rmse_px_after"]
    assert out["weighted_component_rmse_px_after"]<out["weighted_component_rmse_px_before"]*.15
    print("PASS synthetic two-view section-family fit",out["weighted_component_rmse_px_before"],"->",out["weighted_component_rmse_px_after"])

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="command",required=True)
    s=sub.add_parser("fit");s.add_argument("manifest",type=Path);s.add_argument("output",type=Path)
    sub.add_parser("self-test");args=parser.parse_args()
    if args.command=="self-test":self_test()
    else:
        results=solve(json.loads(args.manifest.read_text(encoding="utf-8")))
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(results,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
        print(results["weighted_component_rmse_px_before"],"->",results["weighted_component_rmse_px_after"])
if __name__=="__main__":main()
