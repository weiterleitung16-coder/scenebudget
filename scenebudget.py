"""SceneBudget: a dependency-free asset budget checker for game projects."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

VERSION = "0.1.0"
DEFAULTS = {"max_triangles": 50000, "max_texture_dimension": 2048, "max_file_mib": 16}
MODEL_EXT = {".gltf", ".glb"}
IMAGE_EXT = {".png", ".jpg", ".jpeg"}

def load_gltf(path):
    if path.suffix.lower() == ".gltf":
        return json.loads(path.read_text(encoding="utf-8"))
    with path.open("rb") as f:
        header = f.read(12)
        if len(header) != 12:
            raise ValueError("Incomplete GLB header")
        magic, version, length = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2 or length != path.stat().st_size:
            raise ValueError("Invalid GLB v2 header")
        chunk = f.read(8)
        if len(chunk) != 8:
            raise ValueError("Missing JSON chunk")
        size, kind = struct.unpack("<I4s", chunk)
        if kind != b"JSON" or size > length - 20:
            raise ValueError("Invalid JSON chunk")
        return json.loads(f.read(size).decode("utf-8"))

def model_stats(doc):
    accessors = doc.get("accessors", [])
    triangles = 0
    primitives = 0
    for mesh in doc.get("meshes", []):
        for p in mesh.get("primitives", []):
            primitives += 1
            index = p.get("indices", p.get("attributes", {}).get("POSITION"))
            if index is None:
                continue
            count = int(accessors[index]["count"])
            mode = p.get("mode", 4)
            if mode == 4:
                triangles += count // 3
            elif mode in (5, 6):
                triangles += max(0, count - 2)
    return {"triangles": triangles, "meshes": len(doc.get("meshes", [])), "primitives": primitives,
            "materials": len(doc.get("materials", [])), "texture_slots": len(doc.get("textures", []))}

def image_size(path):
    with path.open("rb") as f:
        if path.suffix.lower() == ".png":
            header = f.read(24)
            if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
                raise ValueError("Invalid PNG header")
            return struct.unpack(">II", header[16:24])
        if f.read(2) != b"\xff\xd8":
            raise ValueError("Invalid JPEG header")
        while True:
            byte = f.read(1)
            if not byte:
                break
            if byte != b"\xff":
                continue
            marker = f.read(1)
            while marker == b"\xff":
                marker = f.read(1)
            if marker in (b"", b"\xd9", b"\xda"):
                break
            if marker == b"\x01" or 0xD0 <= marker[0] <= 0xD7:
                continue
            raw = f.read(2)
            if len(raw) != 2:
                break
            length = int.from_bytes(raw, "big")
            if length < 2:
                break
            if marker[0] in {0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF}:
                data = f.read(5)
                if length < 7 or len(data) != 5:
                    break
                height, width = struct.unpack(">HH", data[1:])
                return width, height
            f.seek(length - 2, 1)
        raise ValueError("JPEG dimensions not found")

def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def scan(root, budgets=None):
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    budgets = DEFAULTS | (budgets or {})
    for key in DEFAULTS:
        if not isinstance(budgets[key], (int, float)) or budgets[key] <= 0:
            raise ValueError(f"Invalid positive budget: {key}")
    assets, findings, hashes = [], [], {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in MODEL_EXT | IMAGE_EXT:
            continue
        name = path.relative_to(root).as_posix()
        try:
            size = path.stat().st_size
            item = {"path": name, "bytes": size}
            def flag(code, actual, limit):
                findings.append({"path": name, "code": code, "actual": actual, "limit": limit})
            if size > budgets["max_file_mib"] * 1024**2:
                flag("file_size", round(size / 1024**2, 2), budgets["max_file_mib"])
            if path.suffix.lower() in MODEL_EXT:
                item.update(model_stats(load_gltf(path)))
                if item["triangles"] > budgets["max_triangles"]:
                    flag("triangles", item["triangles"], budgets["max_triangles"])
            else:
                width, height = image_size(path)
                item.update(width=width, height=height, rgba8_bytes=width*height*4)
                if max(width, height) > budgets["max_texture_dimension"]:
                    flag("texture_dimension", max(width, height), budgets["max_texture_dimension"])
            assets.append(item)
            hashes.setdefault(file_hash(path), []).append(name)
        except (OSError, ValueError, KeyError, TypeError, IndexError, struct.error) as error:
            findings.append({"path": name, "code": "parse_error", "message": str(error)})
    duplicates = [paths for paths in hashes.values() if len(paths) > 1]
    return {"version": VERSION, "budgets": budgets, "assets": assets, "findings": findings,
            "duplicates": duplicates, "summary": {"assets": len(assets), "findings": len(findings),
                "duplicate_groups": len(duplicates), "bytes": sum(a["bytes"] for a in assets)}}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--config", type=Path, help="JSON file overriding default budgets")
    parser.add_argument("--output", type=Path, help="Write structured report to a JSON file")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when findings exist")
    args = parser.parse_args(argv)
    try:
        budgets = json.loads(args.config.read_text()) if args.config else None
        if budgets is not None and not isinstance(budgets, dict):
            raise ValueError("Config must be a JSON object")
        report = scan(args.directory, budgets)
        if args.output:
            args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(2, f"SceneBudget: {error}\n")
    print(f"SceneBudget {VERSION}: {report['summary']['assets']} assets, {report['summary']['findings']} findings, {report['summary']['duplicate_groups']} duplicate groups")
    for item in report["findings"]:
        detail = item.get("message", f"{item.get('actual')} > {item.get('limit')}")
        print(f"  {item['path']}: {item['code']} ({detail})")
    for group in report["duplicates"]:
        print("  Identical bytes: " + ", ".join(group))
    return int(args.strict and bool(report["findings"]))

if __name__ == "__main__":
    raise SystemExit(main())
