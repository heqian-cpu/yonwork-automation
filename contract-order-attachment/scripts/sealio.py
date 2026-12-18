"""印章图加载：统一输出透明 RGBA；自动识别三种图源（alpha电子章/彩色扫描/黑白扫描），
并对偏淡印章做对比度拉伸与不透明度提升，保证公司名称可辨认。"""
import os, hashlib
import numpy as np
from PIL import Image

PREP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prep9c')
os.makedirs(PREP, exist_ok=True)
RED = np.array([198, 36, 40], dtype=np.float32)
VER = 'v9'


def _mask(path):
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im).astype(np.float32)
    alpha = a[:, :, 3]
    rgb = a[:, :, :3]
    mx = rgb.max(2); mn = rgb.min(2)
    sat = float((mx - mn).mean())
    lum = rgb.mean(2)
    if alpha.std() > 12 and alpha.min() < 120:
        return alpha, rgb, 'alpha'
    if sat >= 10:
        return np.clip((mx - mn) * 1.9, 0, 255), rgb, 'color'
    lo = float(np.percentile(lum, 2)); hi = float(np.percentile(lum, 72))
    span = max(hi - lo, 6.0)
    m = np.clip((hi - lum) / span * 255.0, 0, 255)
    return m, rgb, 'mono'


def analyze(path):
    m, rgb, kind = _mask(path)
    ink = float((m > 80).mean())
    mean = float(m[m > 20].mean()) if (m > 20).any() else 0.0
    return ink, mean, kind


def load(path, boost=True):
    key = hashlib.md5((path + str(os.path.getmtime(path)) + VER).encode('utf8', 'ignore')).hexdigest()[:12]
    out = os.path.join(PREP, key + '.png')
    if os.path.exists(out):
        return out
    m, rgb, kind = _mask(path)
    ink = float((m > 80).mean())
    if ink < 0.030:
        raise ValueError('seal-too-blank: %s ink=%.4f' % (path, ink))
    if boost:
        mean = float(m[m > 20].mean()) if (m > 20).any() else 0.0
        if mean < 205:                      # 不透明度不足 → 提升，保证落纸清晰
            k = min(2.6, 205.0 / max(mean, 10))
            m = np.clip(m * k, 0, 255)
        if kind == 'mono':
            rgb = np.broadcast_to(RED, rgb.shape).copy()
            if ink < 0.122:                 # 极淡黑白扫描章：连续加粗（不断笔）
                m = 255.0 * np.clip((m / 255.0) ** 0.38, 0, 1)
        elif ink < 0.122:                   # 极淡印章：连续加粗 + 统一印章红（不断笔）
            m = 255.0 * np.clip((m / 255.0) ** 0.38, 0, 1)
            rgb = np.broadcast_to(RED, rgb.shape).copy()
    img = Image.fromarray(np.dstack([rgb, m]).astype(np.uint8), 'RGBA')
    bb = img.split()[3].getbbox()
    if not bb:
        raise ValueError('empty seal ' + path)
    img = img.crop(bb)
    w2, h2 = img.size
    s = max(w2, h2)
    canvas = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    canvas.paste(img, ((s - w2) // 2, (s - h2) // 2))
    canvas.save(out)
    return out


if __name__ == '__main__':
    import _paths as P  # 统一路径配置（换月只改 config/run_config.json）
    D = P.SEAL_LIB + '/'
    for rel in ['章/欧培德电子章.png', '江西华瑞.png', '东莞福彩佳.png', '章/富彩佳电子章.png']:
        try:
            print(rel, analyze(D + rel), load(D + rel))
        except Exception as e:
            print(rel, 'ERR', e)
