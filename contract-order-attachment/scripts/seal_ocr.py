import os,sys,json
import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
os.environ.setdefault('OMP_NUM_THREADS','4')
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR
sys.path.insert(0, P.SEAL_ENGINE_DIR)
from engine import prep_seal
m=json.load(open(os.path.join(P.WORK,'sealmap9.json'),encoding='utf8'))
ocr=RapidOCR()
out={}
for cust,p in sorted(m.items()):
    if not p: out[cust]=None; continue
    try:
        im=Image.open(prep_seal(p)).convert('RGBA')
        bg=Image.new('RGB',im.size,(255,255,255))
        bg.paste(im,(0,0),im)
        if bg.width<420:
            s=420/bg.width; bg=bg.resize((420,int(bg.height*s)),Image.LANCZOS)
        res,_=ocr(np.asarray(bg))
        txt=' '.join(t for _,t,_ in (res or []) if t).replace(' ','')
    except Exception as e:
        txt='ERR'+str(e)
    out[cust]=txt
    print(f'{os.path.basename(p):22s} | {txt[:60]} | {cust[:22]}',flush=True)
json.dump(out,open(os.path.join(P.WORK,'seal_ocr.json'),'w',encoding='utf8'),ensure_ascii=False,indent=1)
