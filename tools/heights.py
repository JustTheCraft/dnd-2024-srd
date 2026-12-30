import pdfplumber
from collections import Counter
pdf = pdfplumber.open('srd-5.2.1.pdf')
c=Counter()
for i,p in enumerate(pdf.pages):
    for r in p.rects:
        col=r['non_stroking_color']
        if isinstance(col,tuple) and len(col)==4 and round(col[3],2) in (0.1,0.06,0.2):
            h=round(r['height'],1)
            if h>32:
                c[(i+1,h,round(r['width']),round(col[3],2))]+=1
for k,v in sorted(c.items()): print(v,k)
