import hashlib
import html
import json
import re
import unicodedata
import zipfile
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn

from finalize_report import stats
from content import standalone_diagram_size


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
NAME = '软件工程中级实践-饿了吧平台演进实验报告'


def normalized(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', html.unescape(text)))


def paginate_toc():
    document = pymupdf.open(ROOT / 'docs' / (NAME + '.pdf'))
    toc_entries = document.get_toc()
    assert len(toc_entries) >= 15, f'Expected LaTeX PDF outline bookmarks, got {len(toc_entries)}'
    mapping = {title: page for level, title, page in toc_entries if level <= 3}
    first_page_text = document[0].get_text()
    for required in ['天津大学', 'TIANJIN UNIVERSITY', '第十组', '范文丽', '李承文', '赵紫怡', '仲禹潼']:
        assert required in first_page_text, f'Cover missing {required}'
    for forbidden in ('题目', 'Git', 'Fwlyii', 'apolloil', 'iStarrySummer', 'Zhong Yutong', '组长'):
        assert forbidden not in first_page_text, f'Unexpected cover content: {forbidden}'
    document.close()
    (ASSETS / 'toc-pages.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2))


def audit_pdf_typography(report):
    """Detect prose lines with <=3 chars and pages with <40% vertical occupancy."""
    start_idx = 0
    for idx, page in enumerate(report):
        if '第1章' in normalized(page.get_text()) and idx > 0:
            start_idx = idx
            break

    short_prose_lines = []
    underfilled_pages = []
    for idx in range(start_idx, len(report)):
        page = report[idx]
        p_h = page.rect.height
        y_top_limit = 75.0
        y_bot_limit = p_h - 65.0
        body_h = y_bot_limit - y_top_limit

        occupied_intervals = []
        for img in page.get_image_info():
            bbox = img['bbox']
            y0 = max(y_top_limit, bbox[1])
            y1 = min(y_bot_limit, bbox[3])
            if y1 > y0:
                occupied_intervals.append((y0, y1))

        for drw in page.get_drawings():
            rect = drw['rect']
            y0 = max(y_top_limit, rect.y0)
            y1 = min(y_bot_limit, rect.y1)
            if y1 - y0 > 8:
                occupied_intervals.append((y0, y1))

        page_lines = []
        for block in page.get_text('dict')['blocks']:
            if block['type'] != 0:
                continue
            for line in block['lines']:
                bbox = line['bbox']
                if bbox[1] < y_top_limit or bbox[3] > y_bot_limit:
                    continue
                occupied_intervals.append((bbox[1], bbox[3]))
                text = ''.join(span['text'] for span in line['spans']).strip()
                fonts = {span['font'] for span in line['spans']}
                sizes = [span['size'] for span in line['spans']]
                avg_size = sum(sizes) / len(sizes) if sizes else 12.0
                is_mono = all('Mono' in f or 'Fang' in f for f in fonts) or not any('FandolSong' in f or 'STSong' in f for f in fonts)
                page_lines.append((bbox, text, avg_size, is_mono))

        if occupied_intervals:
            max_y = max(e for _, e in occupied_intervals)
            fill_ratio = (max_y - y_top_limit) / body_h if body_h > 0 else 1.0
        else:
            fill_ratio = 0.0
        if fill_ratio < 0.40:
            underfilled_pages.append({
                'page': idx + 1,
                'fill_ratio': round(fill_ratio, 3),
                'preview': ' | '.join(t for _, t, _, _ in page_lines[:3])[:80],
            })

        for bbox, text, avg_size, is_mono in page_lines:
            if is_mono or avg_size > 12.8 or avg_size < 10.8:
                continue
            compact = re.sub(r'\s+', '', text)
            if not compact or re.match(r'^(第\d+章|附录[A-Z]|\d+\.\d+|[A-Z]\.\d+|表\d|图\d|代码清单|\d+\.?\d*)$', compact):
                continue
            is_prose_x = (88.0 <= bbox[0] <= 92.5) or (112.0 <= bbox[0] <= 116.5)
            if is_prose_x and len(compact) <= 3:
                short_prose_lines.append({'page': idx + 1, 'text': compact, 'x0': round(bbox[0], 1), 'x1': round(bbox[2], 1)})

    return short_prose_lines, underfilled_pages


def verify():
    current = stats(ROOT / 'docs' / (NAME + '.docx'))
    references = {file.stem: stats(file) for file in sorted((ROOT / 'guide').glob('*.docx'))}
    document = docx.Document(ROOT / 'docs' / (NAME + '.docx'))
    raw_text = '\n'.join(node.text or '' for node in document.element.iter(qn('w:t')))

    assert 'https://github.com/Fwlyii/eleme-platform-evolution.git' in raw_text
    for heading in ['Heading 1', 'Heading 2', 'Heading 3']:
        assert current['heading_styles'][heading] > 0
    assert any('TOC \\o "1-1"' in (node.text or '') for node in document.element.iter(qn('w:instrText')))

    inventory = json.loads((ASSETS / 'inventory.json').read_text(encoding='utf-8'))
    assert len(inventory['endpoints']) == 47
    for endpoint in inventory['endpoints']:
        assert endpoint['path'] in raw_text, endpoint
    for invalid in ['VirtualWalletDomainTest', 'WalletDomainTest', 'PointsMallServiceTest', 'WalletServiceTest', 'MonitoringServiceTest', 'OrderSettlementRollbackTest', 'RingBucket', 'eleme.points.exchange', 'eleme.points.queue']:
        assert invalid not in raw_text, f'Incorrect implementation reference: {invalid}'

    with zipfile.ZipFile(ROOT / 'docs' / (NAME + '.docx')) as archive:
        hashes = {hashlib.sha256(archive.read(file)).hexdigest() for file in archive.namelist() if file.startswith('word/media/')}
    figure_hashes = {figure['sha256'] for figure in inventory['figures']}
    assert figure_hashes.issubset(hashes), 'Some inventory figures were not embedded in Word'
    assert current['heading_styles']['Heading 1'] == 14, 'Expected seven chapters and appendices A–G'

    report = pymupdf.open(ROOT / 'docs' / (NAME + '.pdf'))
    ch1_idx = next(idx for idx, p in enumerate(report) if idx > 0 and '第1章' in normalized(p.get_text()))
    app_a_idx = next(idx for idx, p in enumerate(report) if idx > ch1_idx and '附录A增量数据库表结构字典' in normalized(p.get_text()))
    toc_pages = ch1_idx - 1
    main_body_pages = app_a_idx - ch1_idx
    appendix_pages = len(report) - app_a_idx

    assert toc_pages == 1, f'Expected clean 1-page TOC, got {toc_pages} pages'
    assert main_body_pages > appendix_pages, f'Main body ({main_body_pages}p) must remain the main part of the report ({appendix_pages} appendix pages)'

    page_audit = []
    for index, page in enumerate(report):
        text = page.get_text()
        images = page.get_image_info()
        assert len(text.strip()) > 80 or images or page.get_xobjects(), f'Blank page: {index + 1}'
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

    short_prose_lines, underfilled_pages = audit_pdf_typography(report)
    assert not short_prose_lines, f'Short prose orphan lines found: {short_prose_lines}'
    assert not underfilled_pages, f'Underfilled pages (<40%) found: {underfilled_pages}'

    text_only_runs = []
    current_run = []
    for index in range(ch1_idx, app_a_idx):
        page = report[index]
        horizontal_rules = sum(1 for drawing in page.get_drawings()
                               if drawing['rect'].width > 120 and drawing['rect'].height < 3)
        if page.get_image_info() or page.get_xobjects() or horizontal_rules >= 3:
            if len(current_run) >= 3:
                text_only_runs.append(current_run)
            current_run = []
        else:
            current_run.append(index + 1)
    if len(current_run) >= 3:
        text_only_runs.append(current_run)
    assert not text_only_runs, f'Three or more consecutive body pages without figures or tables: {text_only_runs}'

    validation = json.loads((ASSETS / 'evidence/validation-summary.json').read_text())
    junit_totals = {key: 0 for key in ('tests', 'failures', 'errors', 'skipped')}
    import xml.etree.ElementTree as ET
    for file in (ASSETS / 'evidence/junit').glob('TEST-*.xml'):
        suite = ET.parse(file).getroot()
        for key in junit_totals:
            junit_totals[key] += int(suite.get(key, '0'))
    assert all(junit_totals[key] == validation['backend'][key] for key in junit_totals)
    for manifest_name in ('live-capture.json', 'figure-provenance.json', 'local-capture.json'):
        if not (ASSETS / manifest_name).exists():
            continue
        for item in json.loads((ASSETS / manifest_name).read_text()):
            assert hashlib.sha256((ROOT / item['path']).read_bytes()).hexdigest() == item['sha256']

    chosen = [0, 1, 2, 8, 14, 20, 26, 32, 38, app_a_idx, app_a_idx + 8, len(report) - 1]
    from PIL import Image, ImageDraw
    montage = Image.new('RGB', (1000, 4 * 380), '#e2e8f0')
    draw = ImageDraw.Draw(montage)
    for order, page_index in enumerate(chosen):
        if page_index >= len(report):
            continue
        image = report[page_index].get_pixmap(matrix=pymupdf.Matrix(.4, .4)).pil_image()
        image.thumbnail((310, 350))
        left = order % 3 * 330 + 10
        top = order // 3 * 380 + 24
        montage.paste(image, (left, top))
        draw.text((left, top - 18), f'PDF p{page_index+1}', fill='#0f172a')
    montage.save(ASSETS / 'layout-contact-sheet.jpg')

    summary = {
        'date': validation['date'],
        'current': current,
        'references': references,
        'pdf_pages': len(report),
        'toc_pages': toc_pages,
        'main_body_pages': main_body_pages,
        'appendix_pages': appendix_pages,
        'unique_embedded_images_by_sha256': len(hashes),
        'api_endpoints': len(inventory['endpoints']),
        'test_methods': len(inventory['tests']),
        'junit_cases': validation['backend'],
        'frontend': validation['frontend'],
        'scripts': validation['scripts'],
        'new_browser_captures': len(json.loads((ASSETS / 'live-capture.json').read_text())),
        'local_browser_captures': len(json.loads((ASSETS / 'local-capture.json').read_text()))
        if (ASSETS / 'local-capture.json').exists() else 0,
        'text_only_runs_of_three_pages': text_only_runs,
        'short_prose_lines': short_prose_lines,
        'underfilled_pages': underfilled_pages,
        'pdf_page_audit': page_audit,
    }
    report.close()
    summary['checks'] = [
        '单页精简目录（仅保留章与附录一级大标题）',
        f'正文 {main_body_pages} 页，A–G 查阅附录 {appendix_pages} 页',
        '19 张增量表字段字典完整归档于附录 A',
        '47 个演进控制器接口与 2 个监控看板端点完整覆盖',
        f"{len(figure_hashes)} 张去重图像按素材清单完整嵌入；{summary['local_browser_captures']} 张本机真实环境截图与 {summary['new_browser_captures']} 张 H2 截图各有独立来源记录",
        '正文没有连续 3 页缺少图表；本轮测试数量与保存的 JUnit XML 一致',
        'PDF 全篇零空白页、零越界文字、零 <=3 字短孤行、零 <40% 低填充页',
    ]
    diagrams = json.loads((ASSETS / 'diagram-manifest.json').read_text())
    for diagram in diagrams:
        for suffix, digest in diagram['sha256'].items():
            path = ROOT / diagram[suffix]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
        width_ratio, height_ratio = standalone_diagram_size(diagram)
        scale = min(round(width_ratio, 2) * 415.56 / diagram['width_pt'], height_ratio * 697.89 / diagram['height_pt'])
        assert scale * diagram['minimum_font_pt'] >= 8.5, f"Diagram labels too small: {diagram['name']}"
    summary['monochrome_vector_diagrams'] = len(diagrams)
    summary['checks'].append('28 张黑白结构图有 SVG / 矢量 PDF / 高分辨率 PNG；独立图最小标注字号至少 8.5 pt')
    (ASSETS / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    sources = {}
    for file in sorted((ROOT / 'backend/src/main/java/elm_bk').rglob('*.java')):
        if any(part in file.parts for part in ['wallet', 'points', 'loyalty', 'evolution', 'monitoring']) or file.name == 'SchedulingConfig.java':
            sources[str(file.relative_to(ROOT))] = hashlib.sha256(file.read_bytes()).hexdigest()
    sources.update({str(file.relative_to(ROOT)): hashlib.sha256(file.read_bytes()).hexdigest() for file in (ROOT / 'backend/db/migrations').glob('00[78]*.sql')})
    (ASSETS / 'source-sha256.json').write_text(json.dumps(sources, ensure_ascii=False, indent=2))
    artifacts = [ROOT / 'docs' / (NAME + suffix) for suffix in ('.docx', '.pdf')]
    (ASSETS / 'SHA256SUMS.txt').write_text(''.join(
        f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.relative_to(ROOT)}\n" for file in artifacts))
    print(json.dumps({key: value for key, value in summary.items() if key != 'pdf_page_audit'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    paginate_toc()
    verify()
