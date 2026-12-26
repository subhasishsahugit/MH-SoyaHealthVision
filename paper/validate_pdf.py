r"""
Comprehensive validation of paper/main.pdf:
1. Total page count
2. Unresolved references (??)
3. Heading structure (exact 10 sections)
4. Figure and Table counts
5. Verifies zero appendices
"""
from pathlib import Path
import re
import sys
try:
    import pymupdf as fitz
except ImportError:
    import fitz

doc = fitz.open(str(Path(__file__).resolve().parent / "main.pdf"))
print("=== PDF VALIDATION REPORT ===")
print(f"Total pages: {len(doc)}")

full_txt = ""
for p_no, page in enumerate(doc):
    t = page.get_text()
    full_txt += f"\n--- PAGE {p_no+1} ---\n" + t

ok = True
qmarks = re.findall(r'\?\?', full_txt)
if qmarks:
    ok = False
print(f"Unresolved references (??): {len(qmarks)} -> {'PASS' if len(qmarks) == 0 else 'FAIL'}")

headings = [
    'Abstract',
    '1. Introduction',
    '2. Related Work',
    '3. Data',
    '4. Methodology',
    '5. Results',
    '6. Contribution',
    '7. Conclusion',
    'Data and Code Availability',
    'References'
]

print("\n--- Heading Verification ---")
for h in headings:
    pos = full_txt.find(h)
    if pos == -1:
        ok = False
    print(f"  {h:30s} : {'PASS (Found)' if pos != -1 else 'FAIL (Missing)'}")

print("\n--- Obsolete Headings Check ---")
no_disc = "\nDiscussion\n" not in full_txt and "\n6. Discussion" not in full_txt
no_lim = "\nLimitations\n" not in full_txt and "\n7. Limitations" not in full_txt
no_app = "Appendix" not in full_txt
if not (no_disc and no_lim and no_app):
    ok = False
print("  Section 'Discussion' heading    :", "PASS (Removed)" if no_disc else "FAIL")
print("  Section 'Limitations' heading   :", "PASS (Removed)" if no_lim else "FAIL")
print("  Appendix heading                :", "PASS (Removed)" if no_app else "FAIL")

# Figures count
figs = set(re.findall(r'Figure \d+:', full_txt))
sorted_figs = sorted(figs, key=lambda x: int(re.search(r'\d+', x).group()))
print(f"\n--- Figures Count: {len(sorted_figs)} ---")
print(" ", ", ".join(sorted_figs))

# Tables count
tabs = set(re.findall(r'Table \d+:', full_txt))
sorted_tabs = sorted(tabs, key=lambda x: int(re.search(r'\d+', x).group()))
print(f"\n--- Tables Count: {len(sorted_tabs)} ---")
print(" ", ", ".join(sorted_tabs))

print("\n==============================")
if ok:
    print("ALL VALIDATION CRITERIA PASSED!")
    print("==============================")
else:
    print("VALIDATION FAILED!")
    print("==============================")
    sys.exit(1)
