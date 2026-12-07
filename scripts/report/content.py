from pathlib import Path
import json
import xml.etree.ElementTree as ET


def standalone_diagram_size(diagram):
    width_ratio = min(0.92, 10.5 * diagram['width_pt'] / (diagram['minimum_font_pt'] * 415.56))
    return width_ratio, 0.54


def native_regression_stats(root):
    suites = [ET.parse(path).getroot() for path in sorted(
        (root / 'docs/report-assets/evidence/native-junit').glob('TEST-*.xml'))]
    totals = {key: sum(int(suite.get(key, '0')) for suite in suites)
              for key in ('tests', 'failures', 'errors', 'skipped')}
    totals['passed'] = totals['tests'] - totals['failures'] - totals['errors'] - totals['skipped']
    totals['suites'] = {suite.get('name'): {key: int(suite.get(key, '0'))
                       for key in ('tests', 'failures', 'errors', 'skipped')} for suite in suites}
    return totals


class ReportContent:
    def __init__(self, root, diagrams, screens, chapter):
        self.root = root
        self.diagrams = diagrams
        self.screens = screens
        self.chapter = chapter
        self.figure_number = 0
        self.blocks = []
        manifest_path = root / 'docs/report-assets/diagram-manifest.json'
        self.diagrams_info = {item['name']: item for item in json.loads(manifest_path.read_text())} if manifest_path.exists() else {}

    def add(self, kind, *values):
        self.blocks.append((kind, *values))

    def caption(self, title):
        self.figure_number += 1
        return f"图 {self.chapter}-{self.figure_number} {title}"

    def asset(self, filename):
        directory = self.screens if filename.startswith('ui-') else self.diagrams
        path = directory / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    def figure(self, filename, title, width=5.8, place=None):
        self.add('fig', self.asset(filename), self.caption(title), width, *([place] if place else []))

    def pair(self, first, first_title, second, second_title):
        for filename in (first, second):
            diagram = self.diagrams_info.get(Path(filename).stem)
            if diagram:
                scale = min(199 / diagram['width_pt'], 230 / diagram['height_pt'])
                if scale * diagram['minimum_font_pt'] < 8.5:
                    self.figure(first, first_title)
                    self.figure(second, second_title)
                    return
        self.add('fig_pair', self.asset(first), self.caption(first_title),
                 self.asset(second), self.caption(second_title))

    def detail(self, filename, title, paragraphs, side='left', ratio=0.47):
        if filename.startswith('ui-refresh-'):
            self.figure(filename, title)
            self.add('h4', '业务观察与实现边界')
            self.add('bullets', paragraphs)
            return
        self.add('fig_text', self.asset(filename), self.caption(title),
                 side, '业务观察与实现边界', paragraphs, ratio)

    def method(self, relative, name):
        from base_report import _extract_java_method
        self.add('code', f'{Path(relative).name} — {name}',
                 _extract_java_method(relative, name))
