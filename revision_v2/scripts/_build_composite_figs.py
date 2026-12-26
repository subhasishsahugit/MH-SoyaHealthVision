from io import BytesIO
from pathlib import Path
from PIL import Image
import docx

SRC_DOCX = Path(r"D:\MHsoy2\final_submission\Soybean_Leaf_Disease_FINAL.docx")
OUT_DIR = Path(r"D:\MHsoy2\revision_v2\results\composite_figs")
OUT_DIR.mkdir(parents=True, exist_ok=True)

GROUPS = {
    "fig01": [12, 13, 14],      # 3-panel
    "fig03": [19, 20, 21],      # 3-panel
    "fig04": [41, 42],          # 2-panel
    "fig05": [46, 47],          # 2-panel
    "fig06": [49, 50],          # 2-panel
    "fig07": [54, 55],          # 2-panel
    "fig08": [62, 63, 64],      # 3-panel
    "fig09": [69, 70],          # 2-panel
    "fig11": [77, 78, 79],      # 3-panel
}

def extract_img(d, p_idx):
    p = d.paragraphs[p_idx]
    b = p._element.xpath('.//*[local-name()="blip"]')[0]
    rid = b.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
    return Image.open(BytesIO(d.part.rels[rid].target_part.blob)).convert("RGB")

def stitch_2panel(im_a, im_b, gap=36):
    # Match height cleanly (if identical height, zero scaling!)
    h = max(im_a.height, im_b.height)
    if im_a.height != h:
        im_a = im_a.resize((int(round(im_a.width * h / im_a.height)), h), Image.Resampling.LANCZOS)
    if im_b.height != h:
        im_b = im_b.resize((int(round(im_b.width * h / im_b.height)), h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (im_a.width + gap + im_b.width, h), (255, 255, 255))
    canvas.paste(im_a, (0, 0))
    canvas.paste(im_b, (im_a.width + gap, 0))
    return canvas

def stitch_3panel_2plus1(im_a, im_b, im_c, gap_x=36, gap_y=36):
    # Top row: (a) + (b) equal height; Bottom row: (c) centered at matching panel scale
    h_top = max(im_a.height, im_b.height)
    if im_a.height != h_top:
        im_a = im_a.resize((int(round(im_a.width * h_top / im_a.height)), h_top), Image.Resampling.LANCZOS)
    if im_b.height != h_top:
        im_b = im_b.resize((int(round(im_b.width * h_top / im_b.height)), h_top), Image.Resampling.LANCZOS)
    if im_c.height != h_top:
        im_c = im_c.resize((int(round(im_c.width * h_top / im_c.height)), h_top), Image.Resampling.LANCZOS)
    top_w = im_a.width + gap_x + im_b.width
    tot_w = max(top_w, im_c.width)
    tot_h = h_top + gap_y + im_c.height
    canvas = Image.new("RGB", (tot_w, tot_h), (255, 255, 255))
    canvas.paste(im_a, ((tot_w - top_w) // 2, 0))
    canvas.paste(im_b, ((tot_w - top_w) // 2 + im_a.width + gap_x, 0))
    canvas.paste(im_c, ((tot_w - im_c.width) // 2, h_top + gap_y))
    return canvas

d = docx.Document(str(SRC_DOCX))
for name, p_idxs in GROUPS.items():
    ims = [extract_img(d, idx) for idx in p_idxs]
    if len(ims) == 2:
        comp = stitch_2panel(ims[0], ims[1])
    else:
        comp = stitch_3panel_2plus1(ims[0], ims[1], ims[2])
    out_p = OUT_DIR / f"{name}_comp.png"
    comp.save(out_p, dpi=(300, 300))
    print(f"Saved {out_p.name}: {comp.size} ({out_p.stat().st_size} B)")
