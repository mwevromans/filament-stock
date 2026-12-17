"""Builds custom_components/ams_filament_stock/www/filament-colors.json from BambuStudio's filaments_color_codes.json.

Usage: python3 tools/filament_colors.py <filaments_color_codes.json> custom_components/ams_filament_stock/www/filament-colors.json
"""
import json
import sys


def main(src: str, dst: str) -> int:
    with open(src, encoding="utf-8") as f:
        data = json.load(f)["data"]
    out = []
    for e in data:
        cols = [c[:7].upper() for c in e["fila_color"]]
        names = e["fila_color_name"]
        out.append({
            "fid": e["fila_id"],
            "type": e["fila_type"],
            "hex": cols[0],
            "cols": cols,
            "name": names.get("en") or next(iter(names.values())),
            "code": e["fila_color_code"],
        })
    out.sort(key=lambda c: (c["type"], c["name"]))
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return len(out)


if __name__ == "__main__":
    print(main(sys.argv[1], sys.argv[2]))
