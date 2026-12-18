import os,sys,json,re
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
os.environ.setdefault('OMP_NUM_THREADS','4')
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR
rows=json.load(open(os.path.join(P.WORK,'list.json'),encoding='utf8'))
imgs=[r for r in rows if r['ext'] in ('.jpg','.png')]
ocr=RapidOCR()
PAT=re.compile(r'XZ[\s\-－]*XS[\s\-－]*(\d{8})[\s\-－]*(\d{2,4})')
out={}
for i,r in enumerate(imgs):
    im=Image.open(r['p']).convert('RGB')
    W,H=im.size
    im2=im.copy(); im2.thumbnail((1400,1400))
    res,_=ocr(np.asarray(im2))
    lines=[]
    for box,txt,sc in (res or []):
        try: sc=float(sc)
        except: sc=1.0
        if sc<0.45: continue
        xs=[p[0] for p in box]; ys=[p[1] for p in box]
        k=W/im2.width
        lines.append([[min(xs)*k,min(ys)*k,max(xs)*k,max(ys)*k],txt])
    txt=' '.join(t for _,t in lines).replace(' ','')
    m=PAT.search(txt)
    no=f'XZ-XS-{m.group(1)}-{m.group(2)}' if m else None
    out[r['rel']]={'no':no,'w':W,'h':H,'lines':lines,'text':txt[:1200]}
    print(i,r['rel'].split('/')[-1][:30],'=>',no,flush=True)
json.dump(out,open(os.path.join(P.WORK,'img_ocr.json'),'w',encoding='utf8'),ensure_ascii=False)
