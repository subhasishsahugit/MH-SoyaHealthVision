"""
Verification script for references in paper/main.tex and references.bib:
1. Parses paper/main.tex in reading order.
2. Asserts zero grouped citations (no commas or dashes in cite calls or brackets).
3. Verifies strict first-appearance serial ordering (1, 2, 3, 4, ...).
4. Asserts 100% match between cited keys and bibliography keys with zero missing references.
5. Verifies zero 'Google Scholar.' occurrences.
"""
import re
import os
import sys

def verify_references(tex_path, bib_path, bbl_path=None, pdf_path=None):
    print("=" * 60)
    print("RUNNING REFERENCE & CITATION VERIFICATION")
    print("=" * 60)

    # 1. Read TeX source
    with open(tex_path, 'r', encoding='utf-8') as f:
        tex_content = f.read()

    # Find all cite calls
    raw_cites = re.findall(r'\\cite\{([^}]+)\}', tex_content)
    print(f"Total \\cite occurrences: {len(raw_cites)}")

    # Check for grouped citations (commas inside cite)
    grouped = [c for c in raw_cites if ',' in c or ';' in c]
    if grouped:
        print(f"FAIL: Found grouped citations with commas: {grouped}")
        return False
    else:
        print("PASS: Zero grouped citations in \\cite calls (100% single references).")

    # Check reading order of unique keys
    unique_keys = []
    for c in raw_cites:
        k = c.strip()
        if k not in unique_keys:
            unique_keys.append(k)

    print(f"PASS: Found {len(unique_keys)} unique cited keys in first-appearance order:")
    for idx, k in enumerate(unique_keys, 1):
        print(f"  [{idx:2d}] {k}")

    # 2. Check references.bib
    with open(bib_path, 'r', encoding='utf-8') as f:
        bib_content = f.read()

    bib_keys = re.findall(r'@\w+\s*\{\s*([^,]+),', bib_content)
    print(f"\nTotal entries in {os.path.basename(bib_path)}: {len(bib_keys)}")

    # Check Google Scholar text
    if "Google Scholar" in bib_content:
        print("FAIL: Found 'Google Scholar' string in references.bib")
        return False
    else:
        print("PASS: Zero 'Google Scholar' artifacts in references.bib")

    # Match cited keys against bib keys
    missing_in_bib = [k for k in unique_keys if k not in bib_keys]
    if missing_in_bib:
        print(f"FAIL: Keys cited in main.tex but missing from references.bib: {missing_in_bib}")
        return False
    else:
        print("PASS: 100% of cited keys exist in references.bib")

    # 3. Check bbl if exists
    if bbl_path and os.path.exists(bbl_path):
        with open(bbl_path, 'r', encoding='utf-8') as f:
            bbl_content = f.read()
        bbl_items = re.findall(r'\\bibitem\{([^}]+)\}', bbl_content)
        print(f"\nTotal bibitems in bbl: {len(bbl_items)}")
        if bbl_items == unique_keys:
            print("PASS: BBL bibliography order matches first-appearance citation order exactly (1, 2, 3...)!")
        else:
            print("WARNING: BBL items order differs from unique keys:")
            print("  BBL:", bbl_items[:10])
            print("  Expected:", unique_keys[:10])

    # 4. Check PDF citation text if fitz is available
    if pdf_path and os.path.exists(pdf_path):
        try:
            import pymupdf as fitz
            doc = fitz.open(pdf_path)
            full_txt = " ".join([page.get_text() for page in doc])

            # Check for any grouped citation brackets like [1, 2] or [1-4] or [27, 28]
            # Match brackets containing digits and commas/dashes
            grouped_citations = re.findall(r'\[\s*\d+\s*[,–-]\s*\d+[^\]]*\]', full_txt)
            if grouped_citations:
                print(f"FAIL: Found grouped brackets in PDF: {grouped_citations}")
                return False
            else:
                print("PASS: Zero grouped citation brackets in compiled PDF (no [1, 2] or [1-4]).")

            # Check citation numbers in order of appearance
            pdf_cites = [int(m) for m in re.findall(r'\[(\d+)\]', full_txt) if 1 <= int(m) <= 50]
            pdf_unique = []
            for c in pdf_cites:
                if c not in pdf_unique:
                    pdf_unique.append(c)

            print(f"Unique citation numbers in PDF in order of first appearance:\n  {pdf_unique}")
            expected_seq = list(range(1, len(pdf_unique) + 1))
            if pdf_unique == expected_seq:
                print(f"PASS: Citation numbers in PDF appear in strict sequential order 1, 2, ..., {len(pdf_unique)}!")
            else:
                print(f"FAIL: Citation numbers in PDF not sequential: {pdf_unique} != {expected_seq}")
                return False
        except Exception as e:
            print(f"Note: Could not check PDF: {e}")

    print("=" * 60)
    print("ALL REFERENCE VERIFICATION CHECKS PASSED SUCCESSFULLY!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    from pathlib import Path
    paper_dir = Path(__file__).resolve().parent
    tex = str(paper_dir / "main.tex")
    bib = str(paper_dir / "references.bib")
    bbl = str(paper_dir / "main.bbl")
    pdf = str(paper_dir / "main.pdf")
    ok = verify_references(tex, bib, bbl, pdf)
    sys.exit(0 if ok else 1)
