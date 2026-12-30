import pdfplumber
from collections import Counter
pdf = pdfplumber.open('/workspace/dnd-2024-srd/srd-5.2.1.pdf')
gaps = Counter()
big = []
for i,p in enumerate(pdf.pages):
    if i < 4: continue
    rects=[]
    for r in p.rects:
        col=r['non_stroking_color']
        if isinstance(col,tuple) and len(col)==4 and col[3] in (0.1,0.06,0.2) and r['height']<150:
            rects.append(r)
    for side in (0,1):
        rs=[r for r in rects if (r['x0']>300)==bool(side) or (r['x0']<300 and r['x1']>300)]
        # bands
        bands=[]
        for r in sorted(rs,key=lambda r:r['top']):
            for b in bands:
                if abs(b[0]-r['top'])<1.5:
                    b[1]=max(b[1],r['bottom']); break
            else:
                bands.append([r['top'], r['bottom']])
        for a,b in zip(bands, bands[1:]):
            g=round(b[0]-a[1],1)
            gaps[g]+=1
            if g>30:
                big.append((i+1, side, round(a[1]), round(b[0]), g))
for g,c in sorted(gaps.items()):
    print(g,c)
print('BIG')
for b in big: print(b)
