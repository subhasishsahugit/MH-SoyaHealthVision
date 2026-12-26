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
FIG_DIR = ROOT / "final_submission" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
UAV_PHOTO = ROOT / "data" / "images" / "uav" / "healthy" / "uav_healthy_image_012_afcf0004.jpg"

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
    lat_deg = math.degrees(lat_rad)
    return lon_deg, lat_deg


def fetch_tile(url: str, retries: int = 5) -> Image.Image | None:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "MH-SoyaHealthVision-AcademicStudyMap/1.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            im = Image.open(BytesIO(data)).convert("RGBA")
            return im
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
    x0, y1 = deg2num(lat_min, lon_min, zoom)  # bottom-left tile
    x1, y0 = deg2num(lat_max, lon_max, zoom)  # top-right tile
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
    xticks = [lonlat_to_mercator(lo, 17.0)[0] for lo in lons]
    yticks = [lonlat_to_mercator(74.0, la)[1] for la in lats]
    ax.set_xticks(xticks)
    ax.set_xticklabels([f"{lo:.1f}°E" if abs(lo - round(lo)) > 1e-4 else f"{int(round(lo))}°E" for lo in lons], fontsize=8.5)
    ax.set_yticks(yticks)
    ax.set_yticklabels([f"{la:.1f}°N" if abs(la - round(la)) > 1e-4 else f"{int(round(la))}°N" for la in lats], fontsize=8.5)


def main() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.9,
        "savefig.dpi": 300,
    })

    # Exact GPS coordinates verified from Shinde & Attar (Data in Brief 60:111517, 2025)
    sangli_sites = [
        ("Chikhali", 17.33345, 74.38506666, (74.415, 17.392), "left"),
        ("Kadepur", 17.293703, 74.364642, (74.435, 17.292), "left"),
        ("Hingangaon", 17.26637, 74.3453593, (74.395, 17.185), "left"),
        ("Upavale", 16.9732274, 74.0937688, (74.195, 16.968), "left"),
    ]
    satara_sites = [
        ("Banawadi", 17.3179823, 74.1943023, (74.175, 17.402), "center"),
        ("Goware", 17.286995, 74.208238, (74.095, 17.205), "right"),
    ]

    reg_lon_min, reg_lon_max = 72.0, 81.0
    reg_lat_min, reg_lat_max = 15.5, 22.5
    rx0, ry0 = lonlat_to_mercator(reg_lon_min, reg_lat_min)
    rx1, ry1 = lonlat_to_mercator(reg_lon_max, reg_lat_max)
    ratio_a = (rx1 - rx0) / (ry1 - ry0)

    zm_lon_min, zm_lon_max = 73.92, 74.60
    zm_lat_min, zm_lat_max = 16.86, 17.46
    zx0, zy0 = lonlat_to_mercator(zm_lon_min, zm_lat_min)
    zx1, zy1 = lonlat_to_mercator(zm_lon_max, zm_lat_max)
    ratio_b = (zx1 - zx0) / (zy1 - zy0)

    fig = plt.figure(figsize=(15.6, 4.9), dpi=300)
    gs = fig.add_gridspec(1, 3, width_ratios=[ratio_a, ratio_b, 1.0], wspace=0.20)

    # ------------------------------------------------------------------
    # Panel (a): Regional Locator Map (Maharashtra / Western India)
    # ------------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0])
    reg_img, reg_ext = stitch_basemap(
        reg_lon_min, reg_lon_max, reg_lat_min, reg_lat_max, zoom=6,
        tile_url_template="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
    )
    if reg_img is not None:
        ax_a.imshow(reg_img, extent=[reg_ext[0], reg_ext[1], reg_ext[2], reg_ext[3]], interpolation="bilinear")
    else:
        ax_a.set_facecolor("#eef3f7")
        ax_a.grid(True, linestyle="--", alpha=0.4)

    ax_a.set_xlim(rx0, rx1)
    ax_a.set_ylim(ry0, ry1)

    # Study-area bounding box
    sb_lon0, sb_lon1 = 73.93, 74.58
    sb_lat0, sb_lat1 = 16.86, 17.46
    bx0, by0 = lonlat_to_mercator(sb_lon0, sb_lat0)
    bx1, by1 = lonlat_to_mercator(sb_lon1, sb_lat1)
    rect = mpatches.Rectangle(
        (bx0, by0), bx1 - bx0, by1 - by0,
        facecolor="#b23a48", fill=True, alpha=0.28,
        edgecolor="#b23a48", linewidth=2.0, zorder=5,
    )
    ax_a.add_patch(rect)
    rect_edge = mpatches.Rectangle(
        (bx0, by0), bx1 - bx0, by1 - by0,
        fill=False, edgecolor="#b23a48", linewidth=2.0, zorder=6,
    )
    ax_a.add_patch(rect_edge)

    # Pune reference marker
    px, py = lonlat_to_mercator(73.8567, 18.5204)
    ptx, pty = lonlat_to_mercator(75.05, 18.65)
    ax_a.scatter([px], [py], s=48, c="#1f2937", marker="s", edgecolor="white", linewidth=0.9, zorder=6)
    ax_a.annotate(
        "Pune", xy=(px, py), xytext=(ptx, pty),
        fontsize=8.3, fontweight="bold", color="#111827", ha="left", va="center",
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#6b7280", alpha=0.90, lw=0.6),
        arrowprops=dict(arrowstyle="-", color="#374151", lw=0.9), zorder=7,
    )

    # Study area callout arrow
    tx, ty = lonlat_to_mercator(77.35, 17.55)
    ax_a.annotate(
        "Study Area\n(Sangli & Satara;\nPanel b)",
        xy=(bx1, (by0 + by1) / 2.0),
        xytext=(tx, ty),
        fontsize=8.3, fontweight="bold", color="#8f1d2c", ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#b23a48", lw=1.0, alpha=0.94),
        arrowprops=dict(arrowstyle="-|>", color="#b23a48", lw=1.4, shrinkA=2, shrinkB=2),
        zorder=8,
    )

    # Maharashtra label
    mx, my = lonlat_to_mercator(76.7, 19.55)
    ax_a.text(
        mx, my, "MAHARASHTRA,\nINDIA", fontsize=9.2, fontweight="bold", color="#1f4e78", ha="center",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="none", alpha=0.78), zorder=7,
    )

    set_degree_ticks(ax_a, [72.0, 74.0, 76.0, 78.0, 80.0], [16.0, 18.0, 20.0, 22.0])
    ax_a.set_title("(a) Regional Locator (Western India)", fontsize=10.8, fontweight="bold", pad=8)
    ax_a.text(0.985, 0.015, "Basemap: Esri World Topo", transform=ax_a.transAxes,
              fontsize=6.5, ha="right", va="bottom", color="#333333",
              bbox=dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.72), zorder=9)

    # ------------------------------------------------------------------
    # Panel (b): Zoomed-in Study-Area Map (6 Villages with Exact GPS)
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(gs[1])

    sat_img, sat_ext = stitch_basemap(
        zm_lon_min, zm_lon_max, zm_lat_min, zm_lat_max, zoom=11,
        tile_url_template="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    )
    lbl_img, lbl_ext = stitch_basemap(
        zm_lon_min, zm_lon_max, zm_lat_min, zm_lat_max, zoom=11,
        tile_url_template="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
    )
    if sat_img is not None:
        ax_b.imshow(sat_img, extent=[sat_ext[0], sat_ext[1], sat_ext[2], sat_ext[3]], interpolation="bilinear")
        if lbl_img is not None:
            ax_b.imshow(lbl_img, extent=[lbl_ext[0], lbl_ext[1], lbl_ext[2], lbl_ext[3]], interpolation="bilinear", alpha=0.78)
    else:
        ax_b.set_facecolor("#dfe8df")
        ax_b.grid(True, linestyle="--", alpha=0.4)

    ax_b.set_xlim(zx0, zx1)
    ax_b.set_ylim(zy0, zy1)

    for name, lat, lon, (clon, clat), ha in sangli_sites:
        sx, sy = lonlat_to_mercator(lon, lat)
        cx, cy = lonlat_to_mercator(clon, clat)
        ax_b.scatter([sx], [sy], s=92, c="#1f5f8b", marker="o", edgecolor="white", linewidth=1.4, zorder=8)
        ax_b.annotate(
            f"{name}\n({lat:.2f}°N, {lon:.2f}°E)",
            xy=(sx, sy), xytext=(cx, cy),
            ha=ha, va="center", fontsize=7.6, fontweight="bold", color="#0f2f47",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#1f5f8b", lw=1.0, alpha=0.93),
            arrowprops=dict(arrowstyle="-|>", color="#1f5f8b", lw=1.15, shrinkA=2, shrinkB=4),
            zorder=9,
        )

    for name, lat, lon, (clon, clat), ha in satara_sites:
        sx, sy = lonlat_to_mercator(lon, lat)
        cx, cy = lonlat_to_mercator(clon, clat)
        ax_b.scatter([sx], [sy], s=105, c="#b23a48", marker="^", edgecolor="white", linewidth=1.4, zorder=8)
        ax_b.annotate(
            f"{name}\n({lat:.2f}°N, {lon:.2f}°E)",
            xy=(sx, sy), xytext=(cx, cy),
            ha=ha, va="center", fontsize=7.6, fontweight="bold", color="#691520",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#b23a48", lw=1.0, alpha=0.93),
            arrowprops=dict(arrowstyle="-|>", color="#b23a48", lw=1.15, shrinkA=2, shrinkB=4),
            zorder=9,
        )

    # Legend cleanly placed at bottom-right above scale bar
    h_sangli = ax_b.scatter([], [], s=85, c="#1f5f8b", marker="o", edgecolor="white", linewidth=1.3, label="Sangli District (4 villages)")
    h_satara = ax_b.scatter([], [], s=95, c="#b23a48", marker="^", edgecolor="white", linewidth=1.3, label="Satara District (2 villages)")
    leg = ax_b.legend(
        handles=[h_sangli, h_satara],
        loc="lower right", bbox_to_anchor=(0.985, 0.13),
        fontsize=7.6, frameon=True, facecolor="white", edgecolor="#555555", framealpha=0.93,
    )
    leg.set_zorder(10)

    # North arrow at top-left
    ax_b.annotate(
        "N", xy=(0.06, 0.94), xytext=(0.06, 0.83),
        xycoords="axes fraction", textcoords="axes fraction",
        ha="center", va="center", fontsize=10, fontweight="bold", color="white",
        bbox=dict(boxstyle="round,pad=0.16", facecolor="#111827", edgecolor="white", lw=0.8, alpha=0.75),
        arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color="white", lw=2.0),
        zorder=10,
    )

    # 10 km scale bar at bottom-right
    # In EPSG:3857 at lat 17.16 deg, 1 ground meter = 1 / cos(lat) Mercator meters
    scale_m_merc = 10000.0 / math.cos(math.radians(17.16))
    sb_x1 = zx1 - 0.03 * (zx1 - zx0)
    sb_x0 = sb_x1 - scale_m_merc
    sb_y = zy0 + 0.055 * (zy1 - zy0)
    ax_b.add_patch(mpatches.Rectangle(
        (sb_x0 - 3000, sb_y - 2500), scale_m_merc + 6000, 6800,
        facecolor="white", edgecolor="#333333", alpha=0.9, lw=0.7, zorder=9,
    ))
    ax_b.plot([sb_x0, sb_x1], [sb_y, sb_y], color="#111827", lw=2.8, solid_capstyle="butt", zorder=10)
    ax_b.plot([sb_x0, sb_x0], [sb_y - 900, sb_y + 900], color="#111827", lw=1.6, zorder=10)
    ax_b.plot([sb_x1, sb_x1], [sb_y - 900, sb_y + 900], color="#111827", lw=1.6, zorder=10)
    ax_b.text((sb_x0 + sb_x1) / 2.0, sb_y + 1300, "10 km", ha="center", va="bottom",
              fontsize=7.8, fontweight="bold", color="#111827", zorder=10)

    set_degree_ticks(ax_b, [74.0, 74.2, 74.4], [16.9, 17.1, 17.3])
    ax_b.set_title("(b) Study Sites in Sangli & Satara Districts", fontsize=10.8, fontweight="bold", pad=8)
    ax_b.text(0.015, 0.015, "Basemap: Esri World Imagery / Boundaries", transform=ax_b.transAxes,
              fontsize=6.5, ha="left", va="bottom", color="#111827",
              bbox=dict(boxstyle="square,pad=0.14", facecolor="white", edgecolor="none", alpha=0.82), zorder=10)

    # ------------------------------------------------------------------
    # Panel (c): Representative Field Context (UAV Soybean Canopy)
    # ------------------------------------------------------------------
    ax_c = fig.add_subplot(gs[2])
    im = Image.open(UAV_PHOTO).convert("RGB")
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    im_crop = im.crop((left, top, left + side, top + side))
    ax_c.imshow(np.asarray(im_crop))
    ax_c.set_xticks([])
    ax_c.set_yticks([])
    ax_c.set_title("(c) Field Soybean Canopy (DJI Mini 4 Pro UAV)", fontsize=10.8, fontweight="bold", pad=8)
    ax_c.text(
        0.025, 0.028,
        "Healthy Kharif Soybean Canopy\nSangli–Satara Agro-Ecological Zone",
        transform=ax_c.transAxes, ha="left", va="bottom",
        fontsize=8.0, fontweight="bold", color="white",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#111827", edgecolor="white", lw=0.8, alpha=0.78),
        zorder=8,
    )

    fig.subplots_adjust(left=0.045, right=0.99, top=0.91, bottom=0.09, wspace=0.18)
    out_png = FIG_DIR / "fig_study_area_maharashtra.png"
    out_pdf = FIG_DIR / "fig_study_area_maharashtra.pdf"
    fig.savefig(out_png, dpi=300, bbox_inches="tight", pad_inches=0.06)
    fig.savefig(out_pdf, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"Saved: {out_png} ({out_png.stat().st_size} B)")
    print(f"Saved: {out_pdf} ({out_pdf.stat().st_size} B)")


if __name__ == "__main__":
    main()
