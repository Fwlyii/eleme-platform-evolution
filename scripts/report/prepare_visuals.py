import hashlib
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
SCREENS = ASSETS / 'screens'
CROPS = [
    ('ui-local-wallet-withdraw-preview.png', 'ui-detail-wallet-withdraw.png', (0, 0, 1200, 460)),
    ('ui-live-wallet.png', 'ui-detail-wallet-loan.png', (20, 90, 880, 720)),
    ('ui-live-points-batches.png', 'ui-detail-points-batches.png', (25, 130, 800, 345)),
    ('ui-live-redemption.png', 'ui-detail-redemption.png', (20, 65, 808, 200)),
    ('ui-live-outbox.png', 'ui-detail-outbox.png', (22, 155, 805, 390)),
    ('ui-local-monitor-alerts.png', 'ui-detail-monitor-alert.png', (0, 0, 1200, 228)),
    ('ui-local-wallet-recharge.png', 'ui-detail-wallet-recharge.png', (0, 0, 1200, 780)),
    ('ui-local-wallet-withdraw-result.png', 'ui-detail-wallet-withdraw-result.png', (0, 0, 1200, 780)),
    ('ui-local-merchant-frozen.png', 'ui-detail-merchant-frozen.png', (0, 0, 1200, 710)),
    ('ui-local-merchant-unfrozen.png', 'ui-detail-merchant-unfrozen.png', (0, 0, 1200, 710)),
    ('ui-local-cancel-frozen.png', 'ui-detail-cancel-frozen.png', (0, 0, 1200, 710)),
    ('ui-local-cancel-merchant.png', 'ui-detail-cancel-merchant.png', (0, 1120, 1200, 1920)),
    ('ui-local-payment-points.png', 'ui-detail-payment-points.png', (0, 1800, 1200, 2480)),
    ('ui-local-payment-cash.png', 'ui-detail-payment-cash.png', (0, 1728, 1200, 2408)),
    ('ui-local-membership-before.png', 'ui-detail-membership-before.png', (0, 0, 1120, 470)),
    ('ui-local-membership-purchase.png', 'ui-detail-membership-purchase.png', (0, 0, 1120, 470)),
    ('ui-local-payment-success.png', 'ui-detail-payment-success.png', (0, 0, 840, 1016)),
    ('ui-local-mall-before.png', 'ui-detail-mall-before.png', (30, 290, 750, 590)),
    ('ui-local-mall-after.png', 'ui-detail-mall-after.png', (30, 290, 750, 590)),
    ('ui-local-mailpit-alert.png', 'ui-detail-mailpit-message.png', (640, 120, 1550, 740)),
    ('ui-local-apistat-alert.png', 'ui-detail-apistat-alert.png', (0, 0, 1500, 370)),
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def font(size):
    candidates = [os.environ.get('REPORT_CJK_FONT'),
                  str(Path.home() / '.local/share/fonts/NotoSansCJKsc-Regular.otf'),
                  '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    raise FileNotFoundError('Set REPORT_CJK_FONT to an installed CJK font')


def render_card(definition):
    body_font = font(23)
    lines = []
    for paragraph in definition['text'].splitlines():
        line = ''
        for char in paragraph.expandtabs(4):
            if body_font.getlength(line + char) > 1420:
                lines.append(line)
                line = ''
            line += char
        lines.append(line)
    height = 235 + len(lines) * 36
    image = Image.new('RGB', (1600, height), 'white')
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((20, 20, 1580, height - 20), radius=16, fill='#f5f8fb', outline='#cbd5e1', width=2)
    draw.text((52, 44), definition['title'], font=font(32), fill='#075985')
    draw.text((52, 96), definition['note'], font=font(22), fill='#475569')
    for index, line in enumerate(lines):
        draw.text((66, 151 + index * 36), line, font=body_font, fill='#0f172a')
    draw.text((52, height - 63), definition['provenance'], font=font(18), fill='#475569')
    image.save(ASSETS / 'diagrams' / definition['filename'])


def main():
    provenance = []
    for source, target, bounds in CROPS:
        with Image.open(SCREENS / source) as image:
            if not (0 <= bounds[0] < bounds[2] <= image.width and 0 <= bounds[1] < bounds[3] <= image.height):
                raise ValueError(f'Crop outside source image: {source}: {bounds}')
            image.crop(bounds).save(SCREENS / target)
            size = list(image.size)
        provenance.append({'path': f'docs/report-assets/screens/{target}',
                           'source': f'docs/report-assets/screens/{source}',
                           'source_dimensions': size, 'crop_box': list(bounds),
                           'source_sha256': sha256(SCREENS / source),
                           'sha256': sha256(SCREENS / target),
                           'operation': 'crop only',
                           'source_kind': '2026-12-07 local Docker Compose browser capture' if source.startswith('ui-local-')
                           else '2026-12-07 isolated H2 browser capture' if source.startswith('ui-live-')
                           else 'historical browser screenshot'})
    (ASSETS / 'figure-provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + '\n')
    cards = json.loads((ASSETS / 'evidence-cards.json').read_text())
    validation = json.loads((ASSETS / 'evidence/validation-summary.json').read_text())
    replacements = {
        'ev-test-backend-mvn.png': ('后端默认套件 · 本轮执行记录', 'backend-summary.txt'),
        'ev-test-frontend-node.png': ('前端测试与构建 · 本轮执行记录', 'frontend-summary.txt'),
        'ev-arch-repo-check.png': ('仓库与架构约束 · 本轮执行记录', 'architecture-final.txt'),
    }
    if validation.get('native_infrastructure', {}).get('executed'):
        replacements['ev-test-native-infra.png'] = ('真实基础设施 · 本机补测记录', 'native-summary.txt')
    for card in cards:
        if card['filename'] not in replacements:
            continue
        title, filename = replacements[card['filename']]
        source = ASSETS / 'evidence' / filename
        text = source.read_text()
        if filename == 'frontend-summary.txt':
            text += '\n' + (ASSETS / 'evidence/frontend-build-summary.txt').read_text()
        if filename == 'architecture-final.txt':
            text = '\n'.join(line for line in text.splitlines() if line.startswith(('Repository checks passed:', '[ OK ]', '架构约束检查通过。', '# tests ', '# pass ', '# fail ')))
        card.update(title=title, note=f"{validation['date']}；真实输出摘要排版，不是终端截图。", text=text,
                    provenance=f'来源 evidence/{filename} · SHA256 {sha256(source)[:24]}')
        render_card(card)
    (ASSETS / 'evidence-cards.json').write_text(json.dumps(cards, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()



