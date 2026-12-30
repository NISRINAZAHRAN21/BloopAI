"""Clean PDF page boundaries and create 500-word/50-overlap passages."""
import re
from collections import Counter
import math

CHAPTER=re.compile(r"^(?:BAB\s+(?:[IVXLCDM]+|\d+)|BAGIAN\s+(?:[IVXLCDM]+|\d+)|PASAL\s+\d+)(?:\b.*)$", re.I)

def clean(text):
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ",text.replace("\x00"," ").replace("\ufeff"," "))).strip()

def clean_pdf_pages(raw_pages):
    """Only remove repeating marginal lines and standalone page labels.

    Retain physical PDF page numbers as metadata even if printed numbers differ.
    Detect explicit chapter headings when present.
    """
    lines=[[line.strip() for line in clean(text).splitlines() if line.strip()] for text in raw_pages]
    patterns=Counter()
    for page in lines:
        patterns.update(set(line.casefold() for line in page[:2]+page[-2:]
                            if 5<=len(line)<=160 and not CHAPTER.match(line)))
    threshold=max(3,math.ceil(len(lines)*0.60))
    repeating={line for line,n in patterns.items() if n>=threshold}
    result=[]; chapter=None
    for page_no,page in enumerate(lines,1):
        kept=[]
        for i,line in enumerate(page):
            edge=i<2 or i>=len(page)-2
            printed_page=(i==len(page)-1 and bool(re.fullmatch(r"(?:halaman|page)?\s*[-–]?\s*\d{1,4}\s*[-–]?",line,re.I)))
            if printed_page or edge and line.casefold() in repeating:
                continue
            kept.append(line)
            if CHAPTER.fullmatch(line):
                chapter=line[:160]
        result.append({"text":"\n".join(kept),"page":page_no,"chapter":chapter})
    return result

def chunk(sections, size=500, overlap=50):
    """Split each page/section into overlapping logical passages."""
    if overlap < 0 or size <= overlap:
        raise ValueError("Ukuran potongan tidak valid")
    records=[]
    for section in sections:
        words=clean(section["text"]).split()
        for start in range(0,len(words),size-overlap):
            records.append({**section,"text":" ".join(words[start:start+size])})
            if start+size >= len(words):
                break
    return records
