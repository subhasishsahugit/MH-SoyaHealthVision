"""
Scan D:\\MHsoy2\\paper\\main.tex for:
1. Banned LLM words
2. Trailing ', verb-ing' patterns
3. Paragraph count per section
"""
from pathlib import Path
import re
import sys

with open(Path(__file__).resolve().parent / "main.tex", 'r', encoding='utf-8') as f:
    text = f.read()

banned = [
   'indispensable', 'disparate', 'fundamentally', 'encompasses', 'encompass', 'opaque',
   'aggravated', 'acute', 'witnessed', 'convergence', 'paradigm', 'paradigms', 'topology',
   'topologies', 'notably', 'furthermore', 'moreover', 'additionally', 'rigorous',
   'rigorously', 'comprehensive', 'exhaustive', 'exhaustively', 'crucial', 'pivotal',
   'underscores', 'highlight', 'highlighting', 'delve', 'landscape', 'significantly advance',
   'actionable', 'exceptional', 'seamless', 'robust', 'robustness', 'utilize', 'utilized',
   'facilitate', 'mitigate', 'leverage', 'state-of-the-art', 'breakthroughs', 'autonomous drone edge payloads'
]

# Remove comments
clean_text = re.sub(r'%.*', '', text)

print("=== SCANNING FOR BANNED LLM WORDS ===")
found_banned = []
for b in banned:
    pattern = r'\b' + re.escape(b) + r'\b'
    m = re.findall(pattern, clean_text, re.IGNORECASE)
    if m:
        found_banned.append((b, len(m)))
        print(f"  FOUND BANNED: '{b}' ({len(m)} occurrences)")

if not found_banned:
    print("PASS: ZERO banned LLM words found in main.tex!")
else:
    print(f"FAIL: Found {len(found_banned)} banned words/phrases.")

print("\n=== SCANNING FOR TRAILING ', verb-ing' CLAUSES ===")
trailing_ing = re.findall(r',\s+(?:demonstrating|confirming|revealing|establishing|providing|reflecting|incorporating)\b', clean_text, re.IGNORECASE)
if not trailing_ing:
    print("PASS: ZERO trailing ', verb-ing' clauses found!")
else:
    print(f"FAIL: Found trailing ', verb-ing' clauses: {trailing_ing}")

print("\n=== VERIFYING EXACTLY ONE PARAGRAPH PER HEADING ===")
# Split text by sections
section_names = re.findall(r'(\\section\*?\{[^}]+\}|\\begin\{abstract\})', text)

multi_para = False
for name in section_names:
    pattern = re.escape(name) + r'(.*?)(?=\\section|\Z)'
    match = re.search(pattern, text, re.DOTALL)
    if match:
        content = match.group(1)
        # Strip environments (figure, table, tabular, equation)
        prose = re.sub(r'\\begin\{equation\*?\}.*?\\end\{equation\*?\}', ' ', content, flags=re.DOTALL)
        prose = re.sub(r'\\begin\{(figure|table|tabular)\*?\}.*?\\end\{\1\*?\}', '', prose, flags=re.DOTALL)
        prose = re.sub(r'\\(input|caption|label|FloatBarrier|bibliographystyle|bibliography)\{[^}]*\}', '', prose)
        prose = re.sub(r'\\FloatBarrier', '', prose)
        prose = re.sub(r'\\end\{abstract\}|\\begin\{keyword\}.*?\\end\{keyword\}|\\end\{frontmatter\}|\\end\{document\}', '', prose, flags=re.DOTALL)
        prose = re.sub(r'%.*', '', prose)
        paras = [p.strip() for p in prose.split('\n\n') if p.strip()]
        status = "PASS (1 para)" if len(paras) == 1 else f"FAIL ({len(paras)} paras)"
        if len(paras) != 1:
            multi_para = True
        print(f"  {name:35s} -> {status}")
        if len(paras) > 1:
            for i, p in enumerate(paras, 1):
                print(f"     [Para {i}]: {p[:60]}...")

if found_banned or trailing_ing or multi_para:
    sys.exit(1)
