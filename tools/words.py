import pymupdf, sys
doc = pymupdf.open('srd-5.2.1.pdf')
n=int(sys.argv[1])
p=doc[n-1]
ws=p.get_text('words')
ws.sort(key=lambda w:(w[0]>300, round(w[3]), w[0]))
for w in ws:
    if w[3]>735: continue
    print(f"{w[0]:6.1f} {w[2]:6.1f} y{w[1]:6.1f}-{w[3]:6.1f} b{w[5]} l{w[6]} w{w[7]} | {w[4]}")
