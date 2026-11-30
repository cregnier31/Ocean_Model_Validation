#!/usr/bin/env python3
"""Index scientific plots and videos from the local imgs tree into Vite public assets."""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend" / "public"
EXT_IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
EXT_VIDEO = {".mp4", ".webm", ".ogv", ".ogg", ".mov", ".m4v"}
REGIONS = ["Antarctic_Circumpolar", "Arctic_Ocean", "Baltic_Sea", "Full_Domain",
           "Global_60S_60N", "Iberian_Biscay_Irish", "Indian_Ocean", "Mediterranean_Sea",
           "North_Atlantic_Ocean", "North_Pacific_Ocean", "North_Sea",
           "South_Atlantic_Ocean", "South_Pacific_Ocean", "Tropical_Atlantic_Ocean",
           "Tropical_Pacific_Ocean"]
FOLDERS = {
    "CLASS3": "class3",
    "CLASS1": "class1",
    "CLASS1/timeseries": "class1_timeseries",
    "CLASS1/maps": "class1_maps",
    "CLASS4/profiles/Error_profiles": "error_profiles",
    "CLASS4/profiles": "profiles", "CLASS4/radar": "radar",
    "CLASS4/SST_drifters": "sst_drifters", "CLASS4/UV_drifters": "uv_drifters",
    "CLASS4/aice": "aice",
    "lagrangian": "lagrangian", "eddy_tracking": "eddy_tracking",
    "ocean_dynamics": "ocean_dynamics",
    "surface-dynamics-diagnostics/PSD": "psd",
    "surface_dynamics_diagnostics/PSD": "psd",
    "surface-dynamics-diagnostics/global_velocity/maps": "surface_maps",
    "surface-dynamics-diagnostics/global_velocity/timeseries": "surface_timeseries",
    "surface_dynamics_diagnostics/global_velocity/maps": "surface_maps",
    "surface_dynamics_diagnostics/global_velocity/timeseries": "surface_timeseries",
}
VIDEO_FOLDERS = {
    "class1": "class1", "class1_timeseries": "class1_timeseries", "class1_maps": "class1_maps", "class4": "profiles", "profiles": "profiles",
    "radar": "radar", "sst_drifters": "sst_drifters", "uv_drifters": "uv_drifters",
    "aice": "aice", "lagrangian": "lagrangian", "eddy_tracking": "eddy_tracking",
    "eddy-tracking": "eddy_tracking", "ocean_dynamics": "ocean_dynamics",
    "surface-dynamics-diagnostics": "ocean_dynamics",
    "dynamics": "ocean_dynamics", "intercomparison": "sst_drifters",
    "overview": "overview"
}

def variable(name):
    n = Path(name).stem.lower()
    # Recognize standalone CF variable names regardless of filename position.
    # For example: uo_map.png, GLOBCURRENT-vo.png, and SST_timeseries.png.
    if re.search(r"(?<![a-z0-9])uo(?![a-z0-9])", n):
        return "Zonal current (uo)"
    if re.search(r"(?<![a-z0-9])vo(?![a-z0-9])", n):
        return "Meridional current (vo)"
    for key, value in [
        ("horizontal_divergence", "Horizontal divergence"),
        ("kinetic_energy", "Kinetic energy"),
        ("okubo_weiss", "Okubo–Weiss parameter"),
        ("relative_vorticity", "Relative vorticity"),
        ("rossby_number", "Rossby number"),
        ("strain", "Strain"),
        ("thetao", "Temperature (thetao)"),
        ("_so_", "Salinity (so)"),
        ("filtr_uo", "Zonal current (uo)"),
        ("filtr_vo", "Meridional current (vo)"),
        ("_uo_", "Zonal current (uo)"),
        ("siconc", "Sea-ice concentration"),
        ("aice", "Sea-ice concentration"),
        ("sst", "Sea surface temperature"),
        ("liu_score", "Liu score"),
        ("nobs", "Observation count"),
        ("sep-dist", "Separation distance"),
        ("separation", "Separation distance"),
        ("hist_sep", "Separation distance"),
        ("hist_stats", "Trajectory statistics"),
    ]:
        if key in n:
            return value
    return "Unspecified"

# Extend this list when new reference products are introduced.
CLASS1_PRODUCTS = ["OSTIA", "CMC", "OSCAR", "GLOBCURRENT", "GLORYS", "DUACS", "OISST"]

def class1_metadata(path):
    name = path.as_posix()
    metric = re.search(r"(?<![a-z0-9])(RMSD|MAE)(?![a-z0-9])", name, re.I)
    product = next((p for p in CLASS1_PRODUCTS if re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", name, re.I)), None)
    if product is None and re.search(r"(?<![a-z0-9])glocurrent(?![a-z0-9])", name, re.I):
        product = "GLOBCURRENT"
    # Arbitrary product names can be supplied as products/<name>/ folders.
    for i, part in enumerate(path.parts[:-1]):
        if part.lower() in ("product", "products") and i + 1 < len(path.parts) - 1:
            product = path.parts[i + 1]
            break
    return {"statistic": metric.group(1).upper() if metric else "Unspecified",
            "product": product.upper() if product else "Unspecified"}

def forecast_day(path):
    """Find a forecast day in a filename or directory (day01, day03, lead05)."""
    for part in reversed(path.parts):
        match = re.search(r"(?<![a-z0-9])(?:day|lead)[_-]?(\d+)(?![a-z0-9])", part.lower())
        if match:
            return int(match.group(1))
    return None

def main():
    options = [Path(sys.argv[1]).expanduser().resolve()] if len(sys.argv) > 1 else [
        ROOT / "imgs", ROOT / "frontend" / "imgs"]
    source = next((p for p in options if p.is_dir() and any(
        (p / folder).is_dir() for folder in [*FOLDERS, "videos"])), None)
    if source is None:
        raise SystemExit("No supported media directories found. Usage: python scripts/sync_figures.py /path/to/imgs")
    catalog = {group: [] for group in set(FOLDERS.values()) | {"overview"}}
    seen = set()
    counts = {"image": 0, "video": 0}

    def add(src, group):
        if not src.is_file() or src.suffix.lower() not in EXT_IMAGE | EXT_VIDEO:
            return
        key = (str(src.resolve()), group)
        if key in seen:
            return
        seen.add(key)
        relative = Path("imgs") / src.relative_to(source)
        dest = PUBLIC / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        kind = "video" if src.suffix.lower() in EXT_VIDEO else "image"
        region = next((r.replace("_", " ") for r in REGIONS if r.lower() in src.stem.lower()), "All regions")
        day = forecast_day(src.relative_to(source))
        detected_variable = variable(src.name) if kind == "image" else "Video"
        if group == "class3":
            match = re.search(r"(?<![a-z0-9])fcst[_-]?(\d+)(?![a-z0-9])", src.stem, re.I)
            if match:
                day = int(match.group(1))
            if kind == "image":
                for token, label in [("temperature", "Temperature (thetao)"), ("salinity", "Salinity (so)")]:
                    if re.search(r"(?<![a-z0-9])" + token + r"(?![a-z0-9])", src.stem, re.I):
                        detected_variable = label
                        break
        extra = {}
        if group == "psd":
            detected_variable = {"SSH": "Sea surface height (SSH)", "SST": "Sea surface temperature"}.get(src.parent.name.upper(), detected_variable)
            match = re.match(r"(.+?)_lead[_-]?\d+(?:_|$)", src.stem, re.I)
            if match:
                region = match.group(1).replace("_", " ")
            extra["spectral_range"] = "500–50 km zoom" if "_zoom_500_50km" in src.stem.lower() else "Full spectrum"
        if group == "error_profiles":
            match = re.search(r"(?<![a-z0-9])lt[_-]?(\d+)(?![a-z0-9])", src.stem, re.I)
            if match:
                day = int(match.group(1))
        lead = f"Day {day:02d}" if day is not None else "All leads"
        catalog.setdefault(group, []).append({
            "type": kind, "url": "/" + relative.as_posix(), "file": src.name,
            "label": src.stem.replace("_", " "), "region": region, "lead": lead,
            "forecast_day": day,
            **extra,
            **(class1_metadata(src.relative_to(source)) if group.startswith("class1") else {}),
            "variable": detected_variable
        })
        counts[kind] += 1

    for folder, group in FOLDERS.items():
        base = source / folder
        if base.is_dir():
            for src in sorted(base.rglob("*")):
                # CLASS1 is a legacy catch-all: route named subfolders to their own galleries.
                if folder == "CLASS1" and src.is_relative_to(source / "CLASS1" / "maps"):
                    continue
                if folder == "CLASS1" and src.is_relative_to(source / "CLASS1" / "timeseries"):
                    continue
                if folder == "CLASS4/profiles" and src.is_relative_to(source / "CLASS4/profiles/Error_profiles"):
                    continue
                add(src, group)

    # Videos may be placed in imgs/videos/<section>/ or in nested section folders.
    videos = source / "videos"
    if videos.is_dir():
        for src in sorted(videos.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in EXT_VIDEO:
                continue
            parts = src.relative_to(videos).parts
            category = parts[0].lower() if len(parts) > 1 else "overview"
            add(src, VIDEO_FOLDERS.get(category, "overview"))

    # Accept an optional separate videos directory beside imgs.
    sibling_videos = source.parent / "videos"
    if sibling_videos.is_dir() and sibling_videos != videos:
        for src in sorted(sibling_videos.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in EXT_VIDEO:
                continue
            parts = src.relative_to(sibling_videos).parts
            category = parts[0].lower() if len(parts) > 1 else "overview"
            group = VIDEO_FOLDERS.get(category, "overview")
            # Preserve the original media without requiring it to be inside imgs.
            relative = Path("imgs") / "external_videos" / src.relative_to(sibling_videos)
            dest = PUBLIC / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            catalog.setdefault(group, []).append({
                "type": "video", "url": "/" + relative.as_posix(),
                "file": src.name, "label": src.stem.replace("_", " "),
                "region": "All regions", "variable": "Video"
            })
            counts["video"] += 1

    for group in catalog:
        catalog[group].sort(key=lambda x: (x.get("forecast_day") is None, x.get("forecast_day") if x.get("forecast_day") is not None else 0, x["file"].lower()))
        print(f"{group}: {len(catalog[group])} media files")
    output = PUBLIC / "figures-manifest.json"
    output.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Indexed {counts['image']} images and {counts['video']} videos in {output}")

if __name__ == "__main__":
    main()
