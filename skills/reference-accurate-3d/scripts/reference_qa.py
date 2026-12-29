#!/usr/bin/env python3
"""Inspect registered 2D reference evidence; never infer 3D geometry."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import runpy
registration = runpy.run_path(str(Path(__file__).with_name("registration.py")))["registration"]
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, sobel


def stats(values, width):
    a = np.asarray(values, dtype=float)
    if a.size == 0 or not np.isfinite(a).all():
        raise ValueError("Missing or non-finite samples")
    out = dict(count=int(a.size), mean_px=float(a.mean()),
               median_px=float(np.median(a)), rmse_px=float(np.sqrt(np.mean(a*a))),
               p90_px=float(np.quantile(a, .9)), max_px=float(a.max()))
    out["rmse_percent_visible_width"] = out["rmse_px"] / width * 100
    return out


def mask(path, size):
    with Image.open(path) as src:
        if src.size != tuple(size):
            raise ValueError(f"Unregistered mask {path}: {src.size} vs {size}")
        rgba = src.convert("RGBA")
        im = Image.new("RGBA", rgba.size, "black")
        im.alpha_composite(rgba)
        return np.asarray(im.convert("L")) >= 128


def candidate_mask(path, size):
    data = path.read_bytes()
    return mask(io.BytesIO(data), size), hashlib.sha256(data).hexdigest()


def poly_mask(lines, size, roi):
    w, h = size
    x0, y0, x1, y1 = roi
    im = Image.new("L", (w, h))
    draw = ImageDraw.Draw(im)
    if not lines:
        raise ValueError("No reference curves")
    for line in lines:
        p = np.asarray(line, dtype=float)
        if p.ndim != 2 or p.shape[1] != 2 or len(p) < 2 or not np.isfinite(p).all():
            raise ValueError("Every curve needs at least two finite [x,y] points")
        if np.any(p[:,0] < x0) or np.any(p[:,0] >= x1) or np.any(p[:,1] < y0) or np.any(p[:,1] >= y1):
            raise ValueError("Curve outside declared ROI")
        draw.line([tuple(map(float, xy)) for xy in p], fill=255, width=1)
    return np.asarray(im) >= 128


def directed(a, b, width):
    # Missing edges are NOT zero error or silently dropped.
    if not a.any() or not b.any():
        return {"status": "missing_feature", "source_pixels": int(a.sum()),
                "target_pixels": int(b.sum())}
    return {"status": "measured", **stats(distance_transform_edt(~b)[a], width)}


def compare(cfg, base):
    raw_size = cfg["image_size"]
    if len(raw_size) != 2 or any(type(v) is not int or v <= 0 for v in raw_size):
        raise ValueError("image_size must contain two positive integers")
    size = tuple(raw_size)
    w, h = size
    width = float(cfg["visible_width_px"])
    if not np.isfinite(width) or not 0 < width <= w:
        raise ValueError("visible_width_px must be positive, no larger than crop width")
    out = {"registration_sha256":registration(cfg,base), "image_size":list(size), "visible_width_px":width,
           "method":"Registered image-space coordinates; nearest masks are not exact correspondences or 3D distances."}
    groups = {}
    seen = set()
    for lm in cfg.get("landmarks", []):
        name = lm["name"]
        if not name or name in seen:
            raise ValueError("Landmark names must be nonempty and unique")
        seen.add(name)
        r, c = np.asarray(lm["reference"], float), np.asarray(lm["candidate"], float)
        for p in (r, c):
            if p.shape != (2,) or not np.isfinite(p).all() or np.any(p < 0) or p[0] >= w or p[1] >= h:
                raise ValueError(f"Invalid coordinate for {name}")
        delta = c-r
        groups.setdefault(lm.get("group","unspecified"), []).append(
            {"name":name, "delta_xy_px":delta.tolist(), "distance_px":float(np.linalg.norm(delta))})
    out["landmarks"] = {name:{"summary":stats([p["distance_px"] for p in entries],width),
                              "points":entries} for name,entries in groups.items()}
    if "silhouette" in cfg:
        s=cfg["silhouette"]
        r=mask(base/s["reference_mask"],size)
        c,out["candidate_silhouette_sha256"]=candidate_mask(base/s["candidate_mask"],size)
        inter,union=int((r&c).sum()),int((r|c).sum())
        out["silhouette"] = {"status":"measured" if r.any() and c.any() else "missing_mask",
                             "iou":inter/union if union else None,
                             "missing_reference_pixels":int((r&~c).sum()),
                             "extra_model_pixels":int((c&~r).sum())}
    out["features"]={}
    out["candidate_masks_sha256"]={}
    for feature in cfg.get("features", []):
        name=feature["name"]
        if not name or name in out["features"]:
            raise ValueError("Feature names must be nonempty and unique")
        roi=feature.get("roi",[0,0,w,h])
        if len(roi)!=4 or any(type(v) is not int for v in roi):
            raise ValueError("ROI must contain four integers")
        x0,y0,x1,y1=roi
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise ValueError(f"Invalid ROI for {name}")
        r=poly_mask(feature["reference_polylines"],size,roi)[y0:y1,x0:x1]
        pixels,out["candidate_masks_sha256"][name]=candidate_mask(base/feature["candidate_mask"],size)
        c=pixels[y0:y1,x0:x1]
        out["features"][name]={"roi":list(roi), "reference_to_model":directed(r,c,width),
                               "model_to_reference":directed(c,r,width)}
    if not groups and "silhouette" not in out and not out["features"]:
        raise ValueError("No evidence provided")
    return out


def gradient(path, output, sigma):
    if not np.isfinite(sigma) or sigma < 0:
        raise ValueError("sigma must be finite and non-negative")
    with Image.open(path) as source:
        a=np.asarray(source.convert("RGB"),float)/255
    response=np.zeros(a.shape[:2])
    for channel in range(3):
        q=gaussian_filter(a[:,:,channel],sigma)
        response=np.maximum(response,np.hypot(sobel(q,axis=0),sobel(q,axis=1)))
    # Sobel magnitude has fixed physical scaling, not per-image normalization.
    # This preserves comparison with other images; response is observational, not normals.
    with Path(output).open("xb") as stream:
        Image.fromarray(np.uint8(np.clip(response/4,0,1)*255)).save(stream,format="PNG")


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        size=(64,64)
        ref=np.zeros((64,64),np.uint8);ref[12:41,10:31]=255
        model=np.zeros_like(ref);model[12:41,13:34]=255
        edge=np.zeros_like(ref);edge[17,10:31]=255
        extra=edge.copy();extra[45,10:31]=255
        missing=np.zeros_like(edge)
        for name,arr in (("r",ref),("c",model),("e",edge),("x",extra),("missing",missing)):
            Image.fromarray(arr).save(base/(name+".png"))
        cfg={"image_size":list(size),"visible_width_px":50,
             "landmarks":[{"name":"test","reference":[10,12],"candidate":[13,12],"group":"held-out"}],
             "silhouette":{"reference_mask":"r.png","candidate_mask":"c.png"},
             "features":[{"name":n,"reference_polylines":[[[10,12],[30,12]]],"candidate_mask":n+".png"}
                         for n in ("e","x","missing")]}
        r=compare(cfg,base)
        assert r["silhouette"]["iou"]==18/24
        assert r["landmarks"]["held-out"]["summary"]["rmse_px"]==3
        assert r["features"]["e"]["reference_to_model"]["mean_px"]==5
        assert r["features"]["e"]["model_to_reference"]["mean_px"]==5
        assert r["features"]["x"]["reference_to_model"]["mean_px"]==5
        assert r["features"]["x"]["model_to_reference"]["mean_px"]==19
        assert r["features"]["missing"]["reference_to_model"]["status"]=="missing_feature"
        wrong=Image.new("L",(63,64));wrong.save(base/"wrong.png")
        cfg["silhouette"]["candidate_mask"]="wrong.png"
        try:
            compare(cfg,base)
        except ValueError as ex:
            assert "Unregistered mask" in str(ex)
        else:
            raise AssertionError("Mismatched size accepted")
        gradient(base/"r.png",base/"gradient.png",.7)
        with Image.open(base/"gradient.png") as im:
            assert im.size==size and np.asarray(im).max()>0
    print("PASS: fixed-registration landmarks, IoU, directed/extra/missing edges, wrong resolution, gradient")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sp=parser.add_subparsers(dest="command",required=True)
    grad=sp.add_parser("gradient");grad.add_argument("input",type=Path);grad.add_argument("output",type=Path)
    grad.add_argument("--sigma",type=float,default=.7)
    comp=sp.add_parser("compare");comp.add_argument("manifest",type=Path);comp.add_argument("output",type=Path)
    sp.add_parser("self-test")
    args=parser.parse_args()
    if args.command=="self-test":
        self_test()
    elif args.command=="gradient":
        gradient(args.input,args.output,args.sigma)
    else:
        cfg=json.loads(args.manifest.read_text(encoding="utf-8"))
        results=compare(cfg,args.manifest.resolve().parent)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(results,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
        print(args.output)

if __name__=="__main__":
    main()
