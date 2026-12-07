from pathlib import Path
import json


def standalone_diagram_size(diagram):
    width_ratio = min(0.92, 10.5 * diagram['width_pt'] / (diagram['minimum_font_pt'] * 415.56))
    return width_ratio, 0.54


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

    def figure(self, filename, title, width=5.8):
        self.add('fig', self.asset(filename), self.caption(title), width)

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
        self.add('fig_text', self.asset(filename), self.caption(title),
                 side, '业务观察与实现边界', paragraphs, ratio)

    def method(self, relative, name):
        from base_report import _extract_java_method
        self.add('code', f'{Path(relative).name} — {name}',
                 _extract_java_method(relative, name))
