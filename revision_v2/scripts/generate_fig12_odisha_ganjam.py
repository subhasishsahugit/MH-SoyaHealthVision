import json
import math
import time
import urllib.request
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from PIL import Image


ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
FIG_DIR = ROOT / "final_submission" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

ORIG_ODISHA = RES / "orig_fig12_odisha.png"
GEOJSON_PATH = RES / "odisha_districts.geojson"
R_EARTH = 6378137.0


def lonlat_to_mercator(lon: float, lat: float) -> tuple[float, float]:
    x = R_EARTH * math.radians(lon)
    lat_c = max(min(lat, 85.05112878), -85.05112878)
    y = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(lat_c) / 2.0))
    return x, y


def deg2num(lat_deg: float, lon_deg: float, zoom: int) -> tuple[int, int]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def num2lonlat(xtile: int, ytile: int, zoom: int) -> tuple[float, float]:
    n = 2.0 ** zoom
    lon_deg = xtile / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1.0 - 2.0 * ytile / n)))
    return lon_deg, math.degrees(lat_rad)


def fetch_tile(url: str, retries: int = 5) -> Image.Image | None:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "MH-SoyaHealthVision-OdishaStudyMap/1.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            return Image.open(BytesIO(data)).convert("RGBA")
        except Exception:
            if attempt < retries - 1:
                time.sleep(0.6 * (attempt + 1))
    return None


def stitch_basemap(
    lon_min: float,
    lon_max: float,
    lat_min: float,
    lat_max: float,
    zoom: int,
    tile_url_template: str,
) -> tuple[Image.Image | None, tuple[float, float, float, float]]:
    x0, y1 = deg2num(lat_min, lon_min, zoom)
    x1, y0 = deg2num(lat_max, lon_max, zoom)
    nx = x1 - x0 + 1
    ny = y1 - y0 + 1
    canvas = Image.new("RGBA", (nx * 256, ny * 256), (242, 244, 247, 255))
    ok = 0
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            url = tile_url_template.format(z=zoom, x=tx, y=ty)
            tile = fetch_tile(url, retries=5)
            if tile is not None:
                ok += 1
                canvas.paste(tile, ((tx - x0) * 256, (ty - y0) * 256))
    print(f"Basemap z={zoom}: fetched {ok}/{nx * ny} tiles")
    if ok < nx * ny:
        return None, (0.0, 0.0, 0.0, 0.0)
    lon_tl, lat_tl = num2lonlat(x0, y0, zoom)
    lon_br, lat_br = num2lonlat(x1 + 1, y1 + 1, zoom)
    xmin_m, ymax_m = lonlat_to_mercator(lon_tl, lat_tl)
    xmax_m, ymin_m = lonlat_to_mercator(lon_br, lat_br)
    return canvas, (xmin_m, xmax_m, ymin_m, ymax_m)


def set_degree_ticks(ax, lons: list[float], lats: list[float]) -> None:
    xticks = [lonlat_to_mercator(lo, 19.5)[0] for lo in lons]
    yticks = [lonlat_to_mercator(84.6, la)[1] for la in lats]
    ax.set_xticks(xticks)
    ax.set_xticklabels([f"{lo:.1f}°E" for lo in lons], fontsize=8.5)
    ax.set_yticks(yticks)
    ax.set_yticklabels([f"{la:.1f}°N" for la in lats], fontsize=8.5)


def plot_district_outlines(ax, geojson_path: Path) -> None:
    if not geojson_path.exists():
        return
    gj = json.loads(geojson_path.read_text(encoding="utf-8"))
    for feat in gj.get("features", []):
        props = feat.get("properties", {})
        name = str(props.get("district") or props.get("DISTRICT") or "").strip()
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        polys = coords if gtype == "MultiPolygon" else [coords]
        is_ganjam = ("ganjam" in name.lower())
        for poly in polys:
            for ring in poly:
                pts = [lonlat_to_mercator(lon, lat) for lon, lat in ring]
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                if is_ganjam:
                    ax.fill(xs, ys, facecolor="#1f5f8b", alpha=0.07, zorder=4)
                    ax.plot(xs, ys, color="#1f5f8b", lw=2.3, zorder=6)
                else:
                    ax.plot(xs, ys, color="#6b7280", lw=0.8, ls="--", alpha=0.65, zorder=5)


def main() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.9,
        "savefig.dpi": 300,
    })

    # Panel (b) Ganjam extent (Lat 19.00-20.20 N, Lon 84.10-85.20 E)
    lon_min, lon_max = 84.10, 85.20
    lat_min, lat_max = 19.00, 20.20
    zx0, zy0 = lonlat_to_mercator(lon_min, lat_min)
    zx1, zy1 = lonlat_to_mercator(lon_max, lat_max)
    ratio_b = (zx1 - zx0) / (zy1 - zy0)

    # Panel (a) original Odisha image aspect ratio
    orig_im = Image.open(ORIG_ODISHA).convert("RGB")
    ratio_a = orig_im.width / orig_im.height

    fig = plt.figure(figsize=(13.6, 6.2), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[ratio_a, ratio_b], wspace=0.14)

    # ------------------------------------------------------------------
    # Panel (a): Odisha District Soil-Group Map
    # ------------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0])
    ax_a.imshow(np.asarray(orig_im))
    ax_a.set_xticks([])
    ax_a.set_yticks([])
    for sp in ax_a.spines.values():
        sp.set_visible(False)
    ax_a.set_title("(a) Odisha District Soil-Group Classification", fontsize=11.0, fontweight="bold", pad=8)

    # ------------------------------------------------------------------
    # Panel (b): Zoomed-in Ganjam District Reference Sites Map
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(gs[1])
    base_img, base_ext = stitch_basemap(
        lon_min, lon_max, lat_min, lat_max, zoom=9,
        tile_url_template="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
    )
    if base_img is not None:
        ax_b.imshow(base_img, extent=[base_ext[0], base_ext[1], base_ext[2], base_ext[3]], interpolation="bilinear")
    else:
        ax_b.set_facecolor("#f3f6f4")
        ax_b.grid(True, linestyle="--", alpha=0.4)

    plot_district_outlines(ax_b, GEOJSON_PATH)
    ax_b.set_xlim(zx0, zx1)
    ax_b.set_ylim(zy0, zy1)

    # Verified Ganjam Reference GPS Sites
    sites = [
        # (Label, lat, lon, category, (callout_lon, callout_lat), ha)
        ("Kusumi–Bagalati (KVK-II FLD)\n(19.2716°N, 84.7370°E)", 19.2716, 84.7370, "exp", (84.42, 19.12), "center"),
        ("Ratanpur (OUAT CPR / KVK-II)\n(19.3539°N, 84.7708°E)", 19.3539, 84.7708, "exp", (84.33, 19.44), "center"),
        ("Palur Hills (Rangeilunda)\n(19.3150°N, 84.7941°E)", 19.3150, 84.7941, "ref", (84.97, 19.23), "center"),
        ("Chhatrapur (District HQ)\n(19.3550°N, 84.9860°E)", 19.3550, 84.9860, "hq", (85.00, 19.53), "center"),
        ("Aska (Rushikulya Plains)\n(19.6078°N, 84.6713°E)", 19.6078, 84.6713, "ref", (84.34, 19.67), "center"),
        ("Bellaguntha (CGWB)\n(19.8658°N, 84.6497°E)", 19.8658, 84.6497, "ref", (84.96, 19.77), "center"),
        ("Bhanjanagar (KVK-I)\n(19.9247°N, 84.5817°E)", 19.9247, 84.5817, "exp", (84.86, 20.02), "center"),
    ]

    styles = {
        "exp": dict(c="#b23a48", marker="D", s=74, ec="white", lw=1.2, box_ec="#b23a48", txt_c="#6e1722"),
        "ref": dict(c="#2a9d8f", marker="^", s=84, ec="white", lw=1.2, box_ec="#1e756b", txt_c="#114d46"),
        "hq":  dict(c="#1f5f8b", marker="s", s=68, ec="white", lw=1.2, box_ec="#1f5f8b", txt_c="#103652"),
    }

    for lbl, lat, lon, cat, (clon, clat), ha in sites:
        st = styles[cat]
        sx, sy = lonlat_to_mercator(lon, lat)
        cx, cy = lonlat_to_mercator(clon, clat)
        ax_b.scatter([sx], [sy], s=st["s"], c=st["c"], marker=st["marker"], edgecolor=st["ec"], linewidth=st["lw"], zorder=9)
        ax_b.annotate(
            lbl, xy=(sx, sy), xytext=(cx, cy),
            ha=ha, va="center", fontsize=7.4, fontweight="bold", color=st["txt_c"],
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor=st["box_ec"], lw=0.95, alpha=0.94),
            arrowprops=dict(arrowstyle="-|>", color=st["box_ec"], lw=1.1, shrinkA=2, shrinkB=4),
            zorder=10,
        )

    # Legend at top-left
    h_exp = ax_b.scatter([], [], s=68, c="#b23a48", marker="D", edgecolor="white", lw=1.0, label="KVK Experimental / FLD Sites")
    h_ref = ax_b.scatter([], [], s=76, c="#2a9d8f", marker="^", edgecolor="white", lw=1.0, label="Reference Validation Corridors")
    h_hq = ax_b.scatter([], [], s=64, c="#1f5f8b", marker="s", edgecolor="white", lw=1.0, label="Chhatrapur District HQ")
    h_bnd, = ax_b.plot([], [], color="#1f5f8b", lw=2.2, label="Ganjam District Boundary")
    leg = ax_b.legend(
        handles=[h_exp, h_ref, h_hq, h_bnd],
        loc="upper left", bbox_to_anchor=(0.015, 0.985),
        fontsize=7.3, frameon=True, facecolor="white", edgecolor="#555555", framealpha=0.94,
    )
    leg.set_zorder(11)

    # North Arrow top-right
    ax_b.annotate(
        "N", xy=(0.945, 0.945), xytext=(0.945, 0.845),
        xycoords="axes fraction", textcoords="axes fraction",
        ha="center", va="center", fontsize=9.8, fontweight="bold", color="#111827",
        bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="#333333", lw=0.8, alpha=0.92),
        arrowprops=dict(arrowstyle="-|>,head_width=0.32,head_length=0.52", color="#111827", lw=1.9),
        zorder=11,
    )

    # 20 km scale bar at bottom-right (in EPSG:3857 at lat 19.6 deg)
    scale_m_merc = 20000.0 / math.cos(math.radians(19.6))
    sb_x1 = zx1 - 0.03 * (zx1 - zx0)
    sb_x0 = sb_x1 - scale_m_merc
    sb_y = zy0 + 0.062 * (zy1 - zy0)
    ax_b.add_patch(mpatches.Rectangle(
        (sb_x0 - 4500, sb_y - 3800), scale_m_merc + 9000, 10800,
        facecolor="white", edgecolor="#333333", alpha=0.92, lw=0.7, zorder=9,
    ))
    ax_b.plot([sb_x0, sb_x1], [sb_y, sb_y], color="#111827", lw=2.6, solid_capstyle="butt", zorder=10)
    ax_b.plot([sb_x0, sb_x0], [sb_y - 1400, sb_y + 1400], color="#111827", lw=1.5, zorder=10)
    ax_b.plot([sb_x1, sb_x1], [sb_y - 1400, sb_y + 1400], color="#111827", lw=1.5, zorder=10)
    ax_b.text((sb_x0 + sb_x1) / 2.0, sb_y + 2000, "20 km", ha="center", va="bottom",
              fontsize=7.8, fontweight="bold", color="#111827", zorder=10)

    set_degree_ticks(ax_b, [84.2, 84.5, 84.8, 85.1], [19.2, 19.5, 19.8, 20.1])
    ax_b.set_xlabel("Longitude (°E)", fontsize=9.2)
    ax_b.set_ylabel("Latitude (°N)", fontsize=9.2)
    ax_b.set_title("(b) Zoomed-In Ganjam Reference Validation Sites", fontsize=11.0, fontweight="bold", pad=8)
    ax_b.text(
        0.015, 0.015, "Basemap: Esri World Topo | Boundary: india-maps-data (2011)",
        transform=ax_b.transAxes, fontsize=6.4, ha="left", va="bottom", color="#222222",
        bbox=dict(boxstyle="square,pad=0.14", facecolor="white", edgecolor="none", alpha=0.84), zorder=11,
    )

    fig.subplots_adjust(left=0.02, right=0.985, top=0.92, bottom=0.10, wspace=0.14)
    out_png = FIG_DIR / "fig12_odisha_ganjam_map.png"
    out_pdf = FIG_DIR / "fig12_odisha_ganjam_map.pdf"
    fig.savefig(out_png, dpi=300, bbox_inches="tight", pad_inches=0.06)
    fig.savefig(out_pdf, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"Saved: {out_png} ({out_png.stat().st_size} B)")
    print(f"Saved: {out_pdf} ({out_pdf.stat().st_size} B)")


if __name__ == "__main__":
    main()
