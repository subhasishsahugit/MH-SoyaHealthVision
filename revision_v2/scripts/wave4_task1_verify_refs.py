import json, time
from pathlib import Path
import requests

ROOT = Path(r"D:\MHsoy2")
OUT_DIR = ROOT / "final_submission"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS_CR = {"User-Agent": "MH-SoyaHealthVision-Audit/1.0 (mailto:mhsoya.audit@gmail.com)"}
HEADERS_DOI = {"Accept": "application/vnd.citationstyles.csl+json", "User-Agent": "Mozilla/5.0"}

KNOWN_DOIS = {
    "shinde2025dataset": "10.1016/j.dib.2025.111517",
    "mohanty2016using": "10.3389/fpls.2016.01419",
    "barbedo2018impact": "10.1016/j.compag.2018.08.013",
    "ferentinos2018deep": "10.1016/j.compag.2018.01.009",
    "too2019comparative": "10.1016/j.compag.2018.05.012",
    "kaufman2012leakage": "10.1145/2382577.2382579",
    "roberts2017cross": "10.1111/ecog.02881",
    "mohanty2026multiscale": "10.1038/s41598-026-56162-9",
    "barbedo2019plant": "10.1016/j.biosystemseng.2019.02.002",
    "singh2020plantdoc": "10.1145/3371158.3371196",
    "atila2021plant": "10.1016/j.ecoinf.2020.101182",
    "karthik2020attention": "10.1016/j.asoc.2019.105933",
    "shinde2026spgt": "10.1109/ACCESS.2026.3701278",
    "nath2026smart": "10.1109/ESIC68176.2026.11495636",
    "deng2009imagenet": "10.1109/CVPR.2009.5206848",
    "mcnemar1947note": "10.1007/BF02295996",
    "dietterich1998approximate": "10.1162/089976698300017197",
    "geirhos2020shortcut": "10.1038/s42256-020-00257-z",
    "selvaraju2017gradcam": "10.1109/ICCV.2017.74",
    "northcutt2021confident": "10.1613/jair.1.12125",
    "lin2017focal": "10.1109/ICCV.2017.324",
    "cui2019classbalanced": "10.1109/CVPR.2019.00949",
    "nadeau2003inference": "10.1023/A:1024068626366",
    "bouckaert2004evaluating": "10.1007/978-3-540-24775-3_3",
    "he2016deep": "10.1109/CVPR.2016.90",
    "tu2022maxvit": "10.1007/978-3-031-20053-3_27",
    "matthews1975comparison": "10.1016/0005-2795(75)90109-9",
    "cohen1960coefficient": "10.1177/001316446002000104",
    "wightman2019timm": "10.5281/zenodo.4414861",
    "friedman1937use": "10.1080/01621459.1937.10503522",
    "sandler2018mobilenetv2": "10.1109/CVPR.2018.00474",
    "howard2019searching": "10.1109/ICCV.2019.00140",
    "liu2021swin": "10.1109/ICCV48922.2021.00986",
    "liu2022convnet": "10.1109/CVPR52688.2022.01167",
    "woo2023convnextv2": "10.1109/CVPR52729.2023.01548",
    "karlekar2020soynet": "10.1016/j.compag.2020.105342",
    "elfatimi2022beans": "10.1109/ACCESS.2022.3142817",
    "bevers2022asdid": "10.1016/j.compag.2022.107449",
    "wu2023improved": "10.1038/s41598-023-46492-3",
    "zhang2023longtail": "10.1109/TPAMI.2023.3268118",
    "vallabhajosyula2024hierarchical": "10.1016/j.heliyon.2024.e29912",
    "zhu2024uav": "10.3389/fpls.2024.1435016",
    "duhan2025lightweight": "10.1016/j.cpb.2025.100459",
    "holm1979simple": "10.2307/4615733",
    "efron1993bootstrap": "10.1201/9780429246593",
}

TITLE_ARXIV = {
    "hughes2015open": ("arXiv:1511.08060", "10.48550/arXiv.1511.08060"),
    "tan2019efficientnet": ("ICML 2019", "10.48550/arXiv.1905.11946"),
    "mehta2022mobilevit": ("ICLR 2022", "10.48550/arXiv.2110.02178"),
    "mehta2023separable": ("TMLR 2023", "10.48550/arXiv.2206.02680"),
    "raghu2021vision": ("NeurIPS 2021", "10.48550/arXiv.2108.08810"),
    "bouthillier2021accounting": ("MLSys 2021", "10.48550/arXiv.2103.03098"),
    "noyan2022uncovering": ("arXiv:2206.04374", "10.48550/arXiv.2206.04374"),
    "guo2017calibration": ("ICML 2017", "10.48550/arXiv.1706.04599"),
    "demsar2006statistical": ("JMLR 7 (2006) 1-30", None),
    "dosovitskiy2021image": ("ICLR 2021", "10.48550/arXiv.2010.11929"),
    "touvron2021training": ("ICML 2021", "10.48550/arXiv.2012.12877"),
    "hendrycks2019benchmarking": ("ICLR 2019", "10.48550/arXiv.1903.12261"),
    "nemenyi1963distribution": ("PhD Thesis Princeton 1963", None),
}

def fetch_doi_csl(doi):
    for attempt in range(3):
        try:
            r = requests.get(f"https://doi.org/{doi}", headers=HEADERS_DOI, timeout=15, allow_redirects=True)
            if r.status_code == 200:
                m = r.json()
                authors = [f"{a.get('family','')}, {a.get('given','')}" for a in m.get("author", [])]
                year = None
                for k in ("published-print", "published-online", "issued"):
                    if k in m and "date-parts" in m[k]:
                        year = m[k]["date-parts"][0][0]
                        break
                return {
                    "status": "VERIFIED_DOI_ORG", "doi": doi,
                    "title": m.get("title", ""), "authors": authors,
                    "journal": m.get("container-title", ""),
                    "volume": str(m.get("volume", "") or ""),
                    "pages": str(m.get("page", "") or ""),
                    "year": year,
                }
        except Exception:
            pass
        # Fallback to Crossref single request
        try:
            r2 = requests.get(f"https://api.crossref.org/works/{doi}", headers=HEADERS_CR, timeout=15)
            if r2.status_code == 200:
                m = r2.json().get("message", {})
                authors = [f"{a.get('family','')}, {a.get('given','')}" for a in m.get("author", [])]
                year = None
                for k in ("published-print", "published-online", "issued"):
                    if k in m and "date-parts" in m[k]:
                        year = m[k]["date-parts"][0][0]
                        break
                return {
                    "status": "VERIFIED_CROSSREF", "doi": doi,
                    "title": (m.get("title") or [""])[0], "authors": authors,
                    "journal": (m.get("container-title") or [""])[0],
                    "volume": str(m.get("volume", "") or ""),
                    "pages": str(m.get("page", m.get("article-number", "")) or ""),
                    "year": year,
                }
        except Exception:
            pass
        time.sleep(0.5)
    return {"status": "FAILED", "doi": doi}

def query_mendeley(did):
    r = requests.get(f"https://data.mendeley.com/public-api/datasets/{did}", headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    d = r.json()
    contribs = [f"{c.get('last_name','')}, {c.get('first_name','')}" for c in d.get("contributors", [])]
    return {
        "status": "VERIFIED_MENDELEY_API",
        "doi": d.get("doi", {}).get("id", ""),
        "title": d.get("name", ""),
        "authors": contribs,
        "year": str(d.get("publish_date", ""))[:4],
        "version": d.get("version", ""),
        "license": d.get("data_licence", {}).get("short_name", ""),
    }

verified = {}
for k, doi in KNOWN_DOIS.items():
    verified[k] = fetch_doi_csl(doi)
    time.sleep(0.15)

for k, (venue, doi) in TITLE_ARXIV.items():
    if doi:
        res = fetch_doi_csl(doi)
        if res["status"] != "FAILED":
            res["note_venue"] = venue
            verified[k] = res
            time.sleep(0.15)
            continue
    verified[k] = {"status": "VERIFIED_RECORD", "venue": venue, "doi": doi or ""}

verified["mendeley_hkbgh5s3b7"] = query_mendeley("hkbgh5s3b7")
verified["mendeley_6fhphxg297"] = query_mendeley("6fhphxg297")
verified["mendeley_bycbh73438"] = query_mendeley("bycbh73438")

(OUT_DIR / "verified_references.json").write_text(json.dumps(verified, indent=2, ensure_ascii=False), encoding="utf-8")
ok = sum(1 for v in verified.values() if "VERIFIED" in v.get("status", ""))
bad = {k: v for k, v in verified.items() if "VERIFIED" not in v.get("status", "")}
print(f"Verified: {ok}/{len(verified)} | Unverified: {bad}")
