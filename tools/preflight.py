"""Format checks shared by the read-only planner and isolated Blender worker."""
import json
from pathlib import Path
import struct


def entry(items, index, label):
    if type(index) is not int or not 0 <= index < len(items):
        raise ValueError(f"Invalid {label} index: {index}")
    return items[index]


def check_texture(doc, attributes, info):
    texture = entry(doc.get("textures", []), info["index"], "texture")
    if texture.get("extensions") or info.get("extensions"):
        raise ValueError("Use a guided workflow for texture extensions and transforms")
    entry(doc.get("images", []), texture.get("source"), "image")
    channel = info.get("texCoord", 0)
    if type(channel) is not int or channel < 0:
        raise ValueError("Texture coordinate index must be a nonnegative integer")
    key = f"TEXCOORD_{channel}"
    if key not in attributes:
        raise ValueError(f"Textured primitive lacks {key}")
    accessors = doc.get("accessors", [])
    uv = entry(accessors, attributes[key], key)
    position = entry(accessors, attributes["POSITION"], "POSITION")
    if uv.get("type") != "VEC2" or uv.get("count") != position["count"]:
        raise ValueError(f"{key} must supply one UV pair per vertex")


def inspect_input(path, project_materials=False):
    path=Path(path)
    size=path.stat().st_size
    with path.open('rb') as f:
        header=f.read(20)
        if len(header)!=20:
            raise ValueError(f"{path.name}: incomplete GLB header")
        magic,version,total,length,kind=struct.unpack('<4sIII4s',header)
        if (magic,version,total,kind)!=(b'glTF',2,size,b'JSON') or length>size-20:
            raise ValueError(f"{path.name}: invalid GLB header")
        doc=json.loads(f.read(length))
    if not isinstance(doc,dict) or not doc.get("meshes"):
        raise ValueError("GLB must contain meshes")
    if any("uri" in entry for key in ("images","buffers") for entry in doc.get(key,[])):
        raise ValueError("Embed all images and buffers in GLB binary views before building")
    if any("bufferView" not in image for image in doc.get("images",[])):
        raise ValueError("Every GLB image must have a binary view")
    if doc.get("animations") or doc.get("skins") or any(
        p.get("targets") for m in doc["meshes"] for p in m.get("primitives",[])):
        raise ValueError("Use guided steps for animation, rigs and morph targets")
    if any("camera" in n or "KHR_lights_punctual" in n.get("extensions",{}) for n in doc.get("nodes",[])):
        raise ValueError("Export meshes without lights and cameras")
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            if "material" not in primitive:
                continue
            material = entry(doc.get("materials", []), primitive["material"], "material")
            pbr = material.get("pbrMetallicRoughness", {})
            for container, keys in ((pbr, ("baseColorTexture", "metallicRoughnessTexture")),
                                    (material, ("normalTexture", "occlusionTexture", "emissiveTexture"))):
                for key in keys:
                    if key in container:
                        check_texture(doc, primitive["attributes"], container[key])
    if project_materials:
        for mat in doc.get("materials",[]):
            if (mat.get("alphaMode","OPAQUE")!="OPAQUE" or mat.get("extensions")
                or "normalTexture" in mat or "emissiveTexture" in mat or
                any(mat.get("emissiveFactor",[])) or "occlusionTexture" in mat):
                raise ValueError("Use a guided bake for existing normal, occlusion, emission, alpha or material extensions")
        if any("material" not in p for m in doc["meshes"] for p in m["primitives"]):
            raise ValueError("Assign explicit source materials before projection")
    return doc


def portable_checks(doc, project=False):
    if doc.get("extensionsRequired") or any(p.get("mode",4)!=4 or "indices" not in p
            for m in doc["meshes"] for p in m["primitives"]):
        raise ValueError("Portable builds require indexed triangles without required extensions.")
    if project:
        for m in doc["meshes"]:
            for p in m["primitives"]:
                if "COLOR_0" in p["attributes"]:
                    raise ValueError("Bake vertex colors to base color before using this route.")
        for mat in doc.get("materials", []):
            pbr=mat.get("pbrMetallicRoughness", {})
            for key in ("baseColorTexture","metallicRoughnessTexture"):
                if key not in pbr:
                    continue
                info=pbr[key]
                tex=doc["textures"][info["index"]]
                if info.get("texCoord",0)!=0 or tex.get("extensions"):
                    raise ValueError("Portable projection supports TEXCOORD_0 without extensions.")
                if "sampler" in tex:
                    sampler=doc["samplers"][tex["sampler"]]
                    if any(sampler.get(k,10497)!=10497 for k in ("wrapS","wrapT")):
                        raise ValueError("Portable projection needs repeat texture addressing.")
