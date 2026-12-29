"""Stable reference identity shared by numerical comparison and standard-library review."""
import hashlib
import json
from pathlib import Path


def registration(cfg, base):
    """Fingerprint fixed evidence only. Candidate paths and measurements may change."""
    size = cfg["image_size"]
    fixed = {
        "image_size":size, "visible_width_px":float(cfg["visible_width_px"]),
        "landmarks":[[p["name"], p.get("group","unspecified"), p["reference"]]
                     for p in cfg.get("landmarks",[])],
        "features":[[f["name"], f.get("roi",[0,0,*size]), f["reference_polylines"]]
                    for f in cfg.get("features",[])],
    }
    if "silhouette" in cfg:
        reference = Path(base)/cfg["silhouette"]["reference_mask"]
        fixed["silhouette_sha256"] = hashlib.sha256(reference.read_bytes()).hexdigest()
    data=json.dumps(fixed,sort_keys=True,allow_nan=False,separators=(",",":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()
