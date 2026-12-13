import hashlib
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import docx
import pypdf
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

import base_report as base
from appendices import closing_index, mask_java
from compact_appendices import build_compact_appendices
from render_latex import compile_latex_pdf


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'


def source_method(relative, name):
    text = (ROOT / relative).read_text(encoding='utf-8')
    masked = mask_java(text)
    match = re.search(r'(?:(?:public|private|protected)\s+)?[A-Za-z0-9_<>,.?\[\]\s]+?\b' + re.escape(name) + r'\s*\(', masked)
    if match is None:
        raise ValueError(f'Method {name} missing from {relative}')
    start = masked.index('{', match.start())
    return text[match.start():closing_index(masked, start)]


def collect_evidence():
    destination = ASSETS / 'evidence'
    destination.mkdir(parents=True, exist_ok=True)
    for filename in ['backend-summary.txt', 'frontend-summary.txt', 'browser-historical.log', 'faults-historical.log', 'native-summary.txt']:
        assert (destination / filename).exists(), f'Missing saved evidence: {filename}'
    saved_xml = list((destination / 'junit').glob('TEST-*.xml'))
    validation_path = destination / 'validation-summary.json'
    if saved_xml and validation_path.exists():
        expected = json.loads(validation_path.read_text())['backend']
        archived = {key: 0 for key in ('tests', 'failures', 'errors', 'skipped')}
        for file in saved_xml:
            suite = ET.parse(file).getroot()
            for key in archived:
                archived[key] += int(suite.get(key, '0'))
        if any(archived[key] != expected[key] for key in archived):
            raise ValueError('Saved JUnit results differ from the validation summary; import the matching run first')
        return
    surefire = ROOT / 'backend/target/surefire-reports'
    if surefire.exists() and list(surefire.glob('TEST-*.xml')):
        xml_dir = destination / 'junit'
        xml_dir.mkdir(exist_ok=True)
        if validation_path.exists():
            expected = json.loads(validation_path.read_text())['backend']
            actual = {key: 0 for key in ('tests', 'failures', 'errors', 'skipped')}
            for file in surefire.glob('TEST-*.xml'):
                suite = ET.parse(file).getroot()
                for key in actual:
                    actual[key] += int(suite.get(key, '0'))
            if any(actual[key] != expected[key] for key in actual):
                raise ValueError('Target JUnit results differ from the saved default run; archive the matching run first')
        current_names = {file.name for file in surefire.glob('TEST-*.xml')}
        for file in xml_dir.glob('TEST-*.xml'):
            if file.name not in current_names:
                file.unlink()
        for file in surefire.glob('TEST-*.xml'):
            tree = ET.parse(file)
            suite = tree.getroot()
            for element in list(suite):
                if element.tag in ['properties', 'system-out', 'system-err']:
                    suite.remove(element)
                elif element.tag == 'testcase':
                    for child in list(element):
                        if child.tag in ['system-out', 'system-err']:
                            element.remove(child)
            tree.write(xml_dir / file.name, encoding='utf-8', xml_declaration=True)


def fix_table_parser():
    original = base.parse_migration_tables

    def parse():
        tables = original()
        corrected = []
        for migration, name, fields, constraints in tables:
            source = (ROOT / 'backend/db/migrations' / migration).read_text(encoding='utf-8')
            body = re.search(r'CREATE TABLE IF NOT EXISTS\s+' + name + r'\s*\((.*?)\)\s*;', source, re.S).group(1)
            rows = []
            for field_name, field_type, nullable, default, key, meaning in fields:
                line = next(line.strip().rstrip(',') for line in body.splitlines() if re.match(re.escape(field_name) + r'\s', line.strip()))
                default_match = re.search(r"DEFAULT\s+('[^']*'|\S+)", line)
                default = default_match.group(1) if default_match else ('AUTO_INCREMENT' if 'AUTO_INCREMENT' in line else '—')
                keys = [key] if key != '—' else []
                for constraint in constraints:
                    if re.search(r'\b' + field_name + r'\b', constraint):
                        keys.append('PK' if constraint.upper().startswith('PRIMARY') else 'UK' if constraint.upper().startswith('UNIQUE') else 'FK' if constraint.upper().startswith('FOREIGN') else 'INDEX')
                if 'PK' in keys:
                    nullable = 'NOT NULL（主键）'
                rows.append((field_name, field_type, nullable, default, '/'.join(dict.fromkeys(keys)) or '—', meaning))
            corrected.append((migration, name, rows, constraints))
        return corrected

    base.parse_migration_tables = parse


def word_navigation():
    document = docx.Document(base.OUT_DOCX)
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if re.match(r'^(第\s*\d+\s*章|附录\s*[A-Z])\s', text) and paragraph.style.name == 'Normal' and any(run.font.size and run.font.size.pt >= 16 for run in paragraph.runs):
            paragraph.style = 'Heading 1'
        elif re.match(r'^(\d+\.\d+)\s', text) and paragraph.style.name == 'Normal' and any(run.font.size and run.font.size.pt >= 13 for run in paragraph.runs):
            paragraph.style = 'Heading 2'
        elif re.match(r'^(\d+\.\d+\.\d+)\s', text) and paragraph.style.name == 'Normal':
            paragraph.style = 'Heading 3'
    paragraphs = document.paragraphs
    toc_start = next(index for index, paragraph in enumerate(paragraphs) if paragraph.text == '目    录')
    first_heading = next(index for index, paragraph in enumerate(paragraphs) if paragraph.style.name == 'Heading 1')
    cached = paragraphs[toc_start + 1]
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    instruction = OxmlElement('w:instrText'); instruction.set(qn('xml:space'), 'preserve'); instruction.text = ' TOC \\o "1-2" \\h \\z \\u '
    separator = OxmlElement('w:fldChar'); separator.set(qn('w:fldCharType'), 'separate')
    run = OxmlElement('w:r'); run.extend([begin, instruction, separator]); cached._p.insert(0, run)
    last = paragraphs[first_heading - 2]
    end_run = OxmlElement('w:r'); end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end'); end_run.append(end); last._p.append(end_run)
    settings = document.settings.element
    update = OxmlElement('w:updateFields'); update.set(qn('w:val'), 'true'); settings.append(update)
    for section in document.sections:
        section.page_width = docx.shared.Cm(21)
        section.page_height = docx.shared.Cm(29.7)
    # Word 自动适应内容时，长 Java 标识符会把旁边的中文列挤成单字竖排。
    for table in document.tables:
        if table.cell(0, 0).text.strip() != "测试类":
            continue
        table.autofit = False
        widths = [docx.shared.Cm(cm) for cm in (4.1, 7.1, 5.3)]
        for column, width in zip(table.columns, widths):
            column.width = width
            for cell in column.cells:
                cell.width = width
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.text = re.sub(r"(?<=[a-z])(?=[A-Z])", "\u200b", run.text)
    for level in ("TOC 1", "TOC 2"):
        fmt = document.styles[level].paragraph_format
        fmt.space_after = docx.shared.Pt(0)
        fmt.space_before = docx.shared.Pt(2 if level == "TOC 1" else 0)
        fmt.line_spacing = docx.shared.Pt(14)
        fmt.keep_together = True
        fmt.keep_with_next = False
        fmt.widow_control = False
    document.save(base.OUT_DOCX)


def stats(path):
    document = docx.Document(path)
    paragraph_chars = sum(len(paragraph.text.strip()) for paragraph in document.paragraphs)
    cell_chars = sum(len(cell.text.strip()) for table in document.tables for row in table.rows for cell in row.cells)
    xml_chars = sum(len(node.text or '') for node in document.element.iter(qn('w:t')))
    chinese = sum(len(re.findall(r'[\u4e00-\u9fff]', node.text or '')) for node in document.element.iter(qn('w:t')))
    image_ids = [node.get(qn('r:embed')) for node in document.element.iter(qn('a:blip'))]
    return {
        'paragraph_characters': paragraph_chars,
        'table_characters': cell_chars,
        'comparable_characters': paragraph_chars + cell_chars,
        'xml_unique_characters': xml_chars,
        'chinese_characters': chinese,
        'illustrations': len(image_ids),
        'unique_image_relationships': len(set(image_ids)),
        'tables_including_layout': len(document.tables),
        'heading_styles': dict(Counter(paragraph.style.name for paragraph in document.paragraphs if paragraph.style.name.startswith('Heading'))),
    }


def main():
    collect_evidence()
    fix_table_parser()
    base.DIAG = ASSETS / 'diagrams'
    base.SCRN = ASSETS / 'screens'
    body_blocks = list(base.build_sections())
    tables = base.parse_migration_tables()
    app_blocks, api_inventory, test_inventory = build_compact_appendices(ROOT, tables)
    blocks = body_blocks + app_blocks

    figures = []
    for block in blocks:
        if block[0] == 'fig':
            pairs = [(block[1], block[2])]
        elif block[0] == 'fig_pair':
            pairs = [(block[1], block[2]), (block[3], block[4])]
        elif block[0] == 'fig_trio':
            pairs = [(block[1], block[2]), (block[3], block[4]), (block[5], block[6])]
        elif block[0] in ('wrap_fig', 'fig_text', 'fig_table'):
            pairs = [(block[1], block[2])]
        else:
            continue
        for path, caption in pairs:
            figures.append({
                'path': path.relative_to(ROOT).as_posix(),
                'caption': caption,
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'kind': '运行页面截图' if '/screens/' in str(path) else '日志与实录图' if path.name.startswith('ev-') else '架构与UML图',
            })
    validation = json.loads((ASSETS / 'evidence/validation-summary.json').read_text())
    manifest = {'date': validation['date'], 'endpoints': api_inventory, 'tests': test_inventory, 'figures': figures}
    (ASSETS / 'inventory.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    base.generate_docx(blocks)
    word_navigation()
    compile_latex_pdf(blocks)
    summary = {
        'current': stats(base.OUT_DOCX),
        'references': {file.stem: stats(file) for file in sorted((ROOT / 'guide').glob('*.docx'))},
        'pdf_pages': len(pypdf.PdfReader(base.OUT_PDF).pages),
        'api_endpoints': len(api_inventory),
        'test_methods': len(test_inventory),
    }
    (ASSETS / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
