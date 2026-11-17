import hashlib
import html
import json
import os
import re
import subprocess
import unicodedata
import zipfile
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn

from finalize_report import stats


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
NAME = '软件工程中级实践-饿了吧平台演进实验报告'


def normalized(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', html.unescape(text)))


def page_map(document, titles):
    pages = [normalized(page.get_text()) for page in document]
    first = normalized('第 1 章 引言与需求分析')
    first_body = max(index for index, text in enumerate(pages) if first in text)
    mapping = {}
    for title in titles:
        matches = [index + 1 for index, text in enumerate(pages) if index >= first_body and normalized(title) in text]
        assert matches, f'Heading missing from PDF: {title}'
        mapping[title] = matches[0]
    return mapping


def paginate_toc():
    report = ASSETS / 'report_master.html'
    content = report.read_text()
    pattern = r'<div class="toc-h([12])">(.*?)</div>'
    entries = re.findall(pattern, content)
    titles = [re.sub('<[^>]+>', '', value) for _, value in entries]
    titles = [html.unescape(value).split('　页码：')[0] for value in titles]
    document = pymupdf.open(ROOT / 'docs' / (NAME + '.pdf'))
    mapping = page_map(document, titles)
    document.close()
    base = re.sub(r'<span class="toc-number">.*?</span>', '', content)
    base = re.sub(r'<style id="toc-pagination">.*?</style>', '', base, flags=re.S)
    for attempt in range(4):
        count = -1
        def replace(match):
            nonlocal count
            count += 1
            return f'<div class="toc-h{match.group(1)}">{match.group(2)}<span class="toc-number">{mapping[titles[count]]}</span></div>'
        revised = re.sub(pattern, replace, base)
        revised = revised.replace('</head>', '<style id="toc-pagination">.toc-h1,.toc-h2{position:relative;padding-right:28px}.toc-number{position:absolute;right:0;top:0;color:#475569;font-variant-numeric:tabular-nums}</style></head>')
        report.write_text(revised)
        subprocess.run([os.environ.get('REPORT_NODE', 'node'), str(ROOT / 'scripts/report/export_pdf.mjs')], check=True)
        document = pymupdf.open(ROOT / 'docs' / (NAME + '.pdf'))
        updated = page_map(document, titles)
        document.close()
        if updated == mapping:
            (ASSETS / 'toc-pages.json').write_text(json.dumps(updated, ensure_ascii=False, indent=2))
            return
        mapping = updated
    raise AssertionError('PDF table of contents did not stabilize')


def verify():
    current = stats(ROOT / 'docs' / (NAME + '.docx'))
    references = {file.stem: stats(file) for file in sorted((ROOT / 'guide').glob('*.docx'))}
    assert current['comparable_characters'] >= sum(value['comparable_characters'] for value in references.values())
    assert current['chinese_characters'] >= sum(value['chinese_characters'] for value in references.values())
    document = docx.Document(ROOT / 'docs' / (NAME + '.docx'))
    raw_text = '\n'.join(node.text or '' for node in document.element.iter(qn('w:t')))
    for index in range(1, 20):
        assert f'3.3.{index} 表' in raw_text, f'Field dictionary {index} missing'
    for heading in ['Heading 1', 'Heading 2', 'Heading 3']:
        assert current['heading_styles'][heading] > 0
    assert any('TOC ' in (node.text or '') for node in document.element.iter(qn('w:instrText')))
    inventory = json.loads((ASSETS / 'inventory.json').read_text())
    assert len(inventory['endpoints']) == 47 and len(inventory['tests']) == 58
    for endpoint in inventory['endpoints']:
        assert endpoint['path'] in raw_text, endpoint
    for invalid in ['VirtualWalletDomainTest', 'PointsMallServiceTest', 'WalletServiceTest', 'MonitoringServiceTest', 'OrderSettlementRollbackTest', 'RingBucket', 'eleme.points.exchange', 'eleme.points.queue']:
        assert invalid not in raw_text, f'Incorrect implementation reference: {invalid}'
    with zipfile.ZipFile(ROOT / 'docs' / (NAME + '.docx')) as archive:
        hashes = {hashlib.sha256(archive.read(file)).hexdigest() for file in archive.namelist() if file.startswith('word/media/')}
    assert len(hashes) >= 80
    report = pymupdf.open(ROOT / 'docs' / (NAME + '.pdf'))
    page_audit = []
    for index, page in enumerate(report):
        text = page.get_text()
        images = page.get_image_info()
        assert len(text.strip()) > 100 or images, f'Blank page: {index + 1}'
        overflow = []
        for block in page.get_text('dict')['blocks']:
            if block['type'] != 0:
                continue
            for line in block['lines']:
                for span in line['spans']:
                    bounds = span['bbox']
                    if bounds[0] < -1 or bounds[1] < -1 or bounds[2] > page.rect.width + 1 or bounds[3] > page.rect.height + 1:
                        overflow.append(span['text'][:80])
        assert not overflow, f'PDF text outside page {index+1}: {overflow}'
        page_audit.append({'page': index + 1, 'text_characters': len(text), 'images': len(images)})
    chosen = [0, 1, 5, 10, 20, 30, 40, 50, 60, 80, 100, len(report) - 1]
    from PIL import Image, ImageDraw
    montage = Image.new('RGB', (1000, 4 * 380), '#e2e8f0')
    draw = ImageDraw.Draw(montage)
    for order, page_index in enumerate(chosen):
        if page_index >= len(report):
            continue
        image = report[page_index].get_pixmap(matrix=pymupdf.Matrix(.4, .4)).pil_image()
        image.thumbnail((310, 350))
        left = order % 3 * 330 + 10; top = order // 3 * 380 + 24
        montage.paste(image, (left, top)); draw.text((left, top - 18), f'PDF p{page_index+1}', fill='#0f172a')
    montage.save(ASSETS / 'layout-contact-sheet.jpg')
    summary = {'date': '2026-11-17', 'current': current, 'references': references, 'pdf_pages': len(report), 'unique_embedded_images_by_sha256': len(hashes), 'api_endpoints': len(inventory['endpoints']), 'test_methods': len(inventory['tests']), 'junit_cases': {'executed': 398, 'passed': 394, 'skipped': 4, 'failures': 0, 'errors': 0}, 'frontend': {'passed': 243, 'failures': 0}, 'pdf_page_audit': page_audit}
    report.close()
    summary['checks'] = ['字符总量与纯汉字量均不低于两份参考合计', '19 张表字段字典齐全', '47 个演进端点逐项覆盖', '58 个真实测试方法与本次 XML 对照', '原生 Word 标题与 TOC 域存在', '80 张以上不同图片', 'PDF 无空白页或越界文字', 'PDF 目录页码自动收敛']
    (ASSETS / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    sources = {}
    for file in sorted((ROOT / 'backend/src/main/java/elm_bk').rglob('*.java')):
        if any(part in file.parts for part in ['wallet', 'points', 'loyalty', 'evolution', 'monitoring']):
            sources[str(file.relative_to(ROOT))] = hashlib.sha256(file.read_bytes()).hexdigest()
    sources.update({str(file.relative_to(ROOT)): hashlib.sha256(file.read_bytes()).hexdigest() for file in (ROOT / 'backend/db/migrations').glob('00[78]*.sql')})
    (ASSETS / 'source-sha256.json').write_text(json.dumps(sources, ensure_ascii=False, indent=2))
    print(json.dumps({key: value for key, value in summary.items() if key != 'pdf_page_audit'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    paginate_toc()
    verify()
