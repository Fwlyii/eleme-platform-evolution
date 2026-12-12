import os
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image
from content import standalone_diagram_size
import json


ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / 'docs/source'
BODY_DIR = SOURCE_DIR / 'body'
OUT_PDF = ROOT / 'docs/软件工程中级实践-饿了吧平台演进实验报告.pdf'

TEX_ESCAPES = {
    '\\': r'\textbackslash{}',
    '{': r'\{',
    '}': r'\}',
    '$': r'\$',
    '&': r'\&',
    '%': r'\%',
    '#': r'\#',
    '_': r'\_',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
    '→': r'$\rightarrow$',
}


def escape_tex(text, breakable=True):
    parts = []
    prev = ''
    for ch in text:
        if breakable and prev and (prev.islower() or prev.isdigit()) and ch.isupper():
            parts.append(r'\allowbreak ')
        if ch in TEX_ESCAPES:
            parts.append(TEX_ESCAPES[ch])
            if breakable and ch in ('_', '#'):
                parts.append(r'\allowbreak ')
        else:
            parts.append(ch)
            if ch in ('/', '_') or (breakable and (ch in ('-', ':', '=', ',', '(', '@') or (ch == '.' and prev.isalpha()))):
                parts.append(r'\allowbreak ')
        prev = ch
    return ''.join(parts)


def format_code_inline(text):
    return r'\code{' + escape_tex(text, breakable=True) + '}'


INLINE_TOKEN_RE = re.compile(r'(`[^`]+`|\*\*[^*\n]+?\*\*|\*[^\s*\n](?:[^*\n]*?[^\s*\n])?\*)')


def format_inline(text, in_table=False):
    tokens = INLINE_TOKEN_RE.split(text)
    out = []
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('`') and tok.endswith('`') and len(tok) >= 2:
            out.append(format_code_inline(tok[1:-1]))
        elif tok.startswith('**') and tok.endswith('**') and len(tok) >= 4:
            out.append(r'\textbf{' + escape_tex(tok[2:-2], breakable=in_table) + '}')
        elif tok.startswith('*') and tok.endswith('*') and len(tok) >= 3:
            out.append(r'\emph{' + escape_tex(tok[1:-1], breakable=in_table) + '}')
        else:
            out.append(escape_tex(tok, breakable=in_table))
    return ''.join(out)


def strip_heading_prefix(level, title):
    if level == 'h1':
        m = re.match(r'^第\s*\d+\s*章\s*(.+)$', title)
        if m:
            return 'chapter', m.group(1).strip()
        m = re.match(r'^附录\s*[A-Z]\s*(?:[:：]?\s*)(.+)$', title)
        if m:
            return 'appendix', m.group(1).strip()
        return 'chapter', title.strip()
    if level == 'h2':
        m = re.match(r'^(?:\d+\.\d+|[A-Z]\.\d+)\s+(.+)$', title)
        return 'section', (m.group(1).strip() if m else title.strip())
    m = re.match(r'^(?:\d+\.\d+\.\d+|[A-Z]\.\d+\.\d+)\s+(.+)$', title)
    if m:
        return 'subsection', m.group(1).strip()
    return 'subsection*', title.strip()


def strip_fig_prefix(caption):
    return re.sub(r'^图\s*\d+[-—.]\d+\s*', '', caption).strip()

def strip_table_prefix(caption):
    return re.sub(r'^表\s*\d+[-—.]\d+\s*', '', caption).strip()


def table_col_widths(headers, max_width=0.94):
    n = len(headers)
    if n == 2:
        return ['0.28\\linewidth', '0.66\\linewidth'], r'\small'
    if n == 3:
        if headers[0] in ('环境变量名称', '服务入口', '所属角色端'):
            return ['0.25\\linewidth', '0.28\\linewidth', '0.41\\linewidth'], r'\footnotesize'
        if headers[0] in ('核心领域术语', '设计模式', '监控环节 / 指标', '演进业务域'):
            return ['0.20\\linewidth', '0.26\\linewidth', '0.48\\linewidth'], r'\footnotesize'
        return ['0.22\\linewidth', '0.28\\linewidth', '0.44\\linewidth'], r'\footnotesize'
    if n == 4:
        if headers[0] == '方法':
            return ['0.09\\linewidth', '0.33\\linewidth', '0.16\\linewidth', '0.36\\linewidth'], r'\footnotesize'
        if headers[0] == '字段名':
            return ['0.17\\linewidth', '0.19\\linewidth', '0.20\\linewidth', '0.38\\linewidth'], r'\footnotesize'
        if headers[0] == '成员姓名':
            return ['0.14\\linewidth', '0.16\\linewidth', '0.24\\linewidth', '0.34\\linewidth'], r'\footnotesize'
        if headers[0] == '控制器类名':
            return ['0.21\\linewidth', '0.24\\linewidth', '0.17\\linewidth', '0.32\\linewidth'], r'\footnotesize'
        if headers[0] == '所属表域':
            return ['0.13\\linewidth', '0.24\\linewidth', '0.22\\linewidth', '0.35\\linewidth'], r'\footnotesize'
        if headers[0] == '测试场景与对应方法':
            return ['0.24\\linewidth', '0.26\\linewidth', '0.34\\linewidth', '0.10\\linewidth'], r'\footnotesize'
        return ['0.19\\linewidth', '0.23\\linewidth', '0.26\\linewidth', '0.26\\linewidth'], r'\footnotesize'
    if n == 5:
        return ['0.18\\linewidth', '0.16\\linewidth', '0.15\\linewidth', '0.17\\linewidth', '0.26\\linewidth'], r'\footnotesize'
    if n == 6:
        return ['0.17\\linewidth', '0.14\\linewidth', '0.11\\linewidth', '0.13\\linewidth', '0.09\\linewidth', '0.28\\linewidth'], r'\footnotesize'
    pct = round(max_width / max(n, 1), 2)
    return [f'{pct:.2f}\\linewidth'] * n, r'\footnotesize'


def render_table_rows(rows):
    out = []
    for row in rows:
        cells = []
        for cell in row:
            cell_text = str(cell)
            cell_lines = [format_inline(line, in_table=True) for line in cell_text.split('\n')]
            cells.append(r'\newline '.join(cell_lines))
        out.append(' & '.join(cells) + r' \\')
    return out


def render_table(headers, rows):
    # Compact 2-col metadata cards in appendices should stay intact instead of splitting as longtable
    if len(headers) == 2 and len(rows) <= 5 and headers[0] in ('契约维度', '检查维度'):
        widths, font_cmd = table_col_widths(headers)
        spec = ''.join(f'L{{{w}}}' for w in widths)
        header_row = ' & '.join(r'\textbf{' + format_inline(str(h), in_table=True) + '}' for h in headers) + r' \\'
        lines = [
            r'\needspace{6\baselineskip}',
            r'\begin{center}',
            font_cmd,
            r'\setlength{\tabcolsep}{3.5pt}',
            r'\renewcommand{\arraystretch}{1.14}',
            rf'\begin{{tabular}}{{{spec}}}',
            r'\toprule',
            header_row,
            r'\midrule',
            *render_table_rows(rows),
            r'\bottomrule',
            r'\end{tabular}',
            r'\end{center}',
        ]
        return '\n'.join(lines)

    widths, font_cmd = table_col_widths(headers)
    spec = ''.join(f'L{{{w}}}' for w in widths)
    header_row = ' & '.join(r'\textbf{' + format_inline(str(h), in_table=True) + '}' for h in headers) + r' \\'
    lines = [
        '{',
        font_cmd,
        r'\setlength{\tabcolsep}{2.8pt}',
        r'\renewcommand{\arraystretch}{1.15}',
        rf'\begin{{longtable}}{{{spec}}}',
        r'\toprule',
        header_row,
        r'\midrule',
        r'\endfirsthead',
        r'\toprule',
        header_row,
        r'\midrule',
        r'\endhead',
        r'\bottomrule',
        r'\endfoot',
        *render_table_rows(rows),
        r'\end{longtable}',
        '}',
    ]
    return '\n'.join(lines)


def render_compact_table(headers, rows, caption=None):
    widths, font_cmd = table_col_widths(headers)
    spec = ''.join(f'L{{{w}}}' for w in widths)
    header_row = ' & '.join(r'\textbf{' + format_inline(str(h), in_table=True) + '}' for h in headers) + r' \\'
    if len(rows) >= 6:
        cap_line = [rf'\caption{{{format_inline(strip_table_prefix(caption), in_table=True)}}}\\'] if caption else []
        lines = [
            '{',
            font_cmd,
            r'\setlength{\tabcolsep}{2.8pt}',
            r'\renewcommand{\arraystretch}{1.15}',
            rf'\begin{{longtable}}{{{spec}}}',
            *cap_line,
            r'\toprule',
            header_row,
            r'\midrule',
            r'\endfirsthead',
            r'\toprule',
            header_row,
            r'\midrule',
            r'\endhead',
            r'\bottomrule',
            r'\endfoot',
            *render_table_rows(rows),
            r'\end{longtable}',
            '}',
        ]
        return '\n'.join(lines)
    lines = [
        r'\begin{table}[htbp]',
        r'\centering',
    ]
    if caption:
        lines.append(rf'\caption{{{format_inline(strip_table_prefix(caption), in_table=True)}}}')
    lines.extend([
        font_cmd,
        r'\setlength{\tabcolsep}{3pt}',
        r'\renewcommand{\arraystretch}{1.15}',
        rf'\begin{{tabular}}{{{spec}}}',
        r'\toprule',
        header_row,
        r'\midrule',
        *render_table_rows(rows),
        r'\bottomrule',
        r'\end{tabular}',
        r'\end{table}',
    ])
    return '\n'.join(lines)


def render_code(title, body):
    safe_title = format_inline(title, in_table=True)
    safe_body = body.replace('\r\n', '\n').replace('\r', '\n').rstrip('\n')
    if '\\end{lstlisting}' in safe_body:
        safe_body = safe_body.replace('\\end{lstlisting}', '\\end {lstlisting}')
    return '\n'.join([
        r'\needspace{6\baselineskip}',
        rf'\begin{{lstlisting}}[caption={{{safe_title}}}]',
        safe_body,
        r'\end{lstlisting}',
    ])


def fig_rel_path(path_obj):
    image = Path(path_obj).resolve()
    if image.stem.startswith('diag-') and image.with_suffix('.pdf').exists():
        image = image.with_suffix('.pdf')
    rel = image.relative_to(ROOT / 'docs')
    return '../' + rel.as_posix()


def render_block(block):
    kind = block[0]
    if kind == 'h2':
        _, text = strip_heading_prefix('h2', block[1])
        return rf'\section{{{format_inline(text, in_table=True)}}}'
    if kind == 'h3':
        cmd, text = strip_heading_prefix('h3', block[1])
        return rf'\{cmd}{{{format_inline(text, in_table=True)}}}'
    if kind == 'h4':
        return rf'\paragraph{{{format_inline(block[1], in_table=True)}}}'
    if kind == 'p':
        return format_inline(block[1]) + '\n'
    if kind == 'bullets':
        items = '\n'.join(r'\item ' + format_inline(item) for item in block[1])
        return '\n'.join([r'\begin{itemize}', items, r'\end{itemize}'])
    if kind == 'callout':
        return rf'\reportcallout{{{format_inline(block[1])}}}{{{format_inline(block[2])}}}'
    if kind == 'table':
        return render_table(block[1], block[2])
    if kind == 'compact_table':
        cap = block[3] if len(block) > 3 else None
        return render_compact_table(block[1], block[2], cap)
    if kind == 'code':
        return render_code(block[1], block[2])
    if kind == 'fig':
        _, path_obj, cap, w, *placement = block
        is_diagram = Path(path_obj).stem.startswith('diag-')
        if is_diagram:
            manifest = json.loads((ROOT / 'docs/report-assets/diagram-manifest.json').read_text())
            diagram = next(item for item in manifest if item['name'] == Path(path_obj).stem)
            width_ratio, height_ratio = standalone_diagram_size(diagram)
        else:
            width_ratio = min(0.92, max(0.50, float(w) / 6.4))
            height_ratio = 0.40
        clean_cap = format_inline(strip_fig_prefix(cap))
        return '\n'.join([
            rf'\begin{{figure}}[{placement[0] if placement else "htb"}]',
            r'\centering',
            rf'\includegraphics[width={width_ratio:.2f}\linewidth,height={height_ratio:.2f}\textheight,keepaspectratio]{{{fig_rel_path(path_obj)}}}',
            rf'\caption{{{clean_cap}}}',
            r'\end{figure}',
        ])
    if kind == 'fig_pair':
        _, p1, c1, p2, c2 = block
        screenshots = all(Path(p).name.startswith('ui-') for p in (p1,p2))
        ratios = []
        for image in (p1, p2):
            with Image.open(image) as im:
                ratios.append(im.height / im.width)
        height = max(ratios)

        def paired_image(image):
            path = fig_rel_path(image)
            if not screenshots:
                return rf'\includegraphics[width=\linewidth,height=0.33\textheight,keepaspectratio]{{{path}}}'
            # Keep both screenshots at the same scale and center within equal frames.
            return (r'\setlength{\fboxsep}{2pt}\setlength{\fboxrule}{0.35pt}'
                    r'\fcolorbox{black!22}{white}{'
                    rf'\begin{{minipage}}[c][{height*.97:.4f}\linewidth][c]{{0.97\linewidth}}'
                    rf'\centering\includegraphics[width=\linewidth]{{{path}}}'
                    r'\end{minipage}}')

        return '\n'.join([
            r'\begin{figure}[htb]',
            r'\centering',
            r'\begin{minipage}[t]{0.48\linewidth}',
            r'\centering',
            paired_image(p1),
            rf'\caption{{{format_inline(strip_fig_prefix(c1))}}}',
            r'\end{minipage}\hfill',
            r'\begin{minipage}[t]{0.48\linewidth}',
            r'\centering',
            paired_image(p2),
            rf'\caption{{{format_inline(strip_fig_prefix(c2))}}}',
            r'\end{minipage}',
            r'\end{figure}',
        ])
    if kind == 'fig_trio':
        _, p1, c1, p2, c2, p3, c3 = block
        return '\n'.join([
            r'\begin{figure}[htb]',
            r'\centering',
            r'\begin{minipage}[t]{0.315\linewidth}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.25\textheight,keepaspectratio]{{{fig_rel_path(p1)}}}',
            rf'\caption{{{format_inline(strip_fig_prefix(c1))}}}',
            r'\end{minipage}\hfill',
            r'\begin{minipage}[t]{0.315\linewidth}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.25\textheight,keepaspectratio]{{{fig_rel_path(p2)}}}',
            rf'\caption{{{format_inline(strip_fig_prefix(c2))}}}',
            r'\end{minipage}\hfill',
            r'\begin{minipage}[t]{0.315\linewidth}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.25\textheight,keepaspectratio]{{{fig_rel_path(p3)}}}',
            rf'\caption{{{format_inline(strip_fig_prefix(c3))}}}',
            r'\end{minipage}',
            r'\end{figure}',
        ])
    if kind == 'wrap_fig':
        _, path_obj, cap, width_ratio, side, paras = block
        place = 'r' if side == 'right' else 'l'
        clean_cap = format_inline(strip_fig_prefix(cap))
        body_paras = '\n\n'.join(format_inline(p) for p in paras)
        return '\n'.join([
            r'\needspace{11\baselineskip}',
            rf'\begin{{wrapfigure}}{{{place}}}{{{width_ratio:.2f}\linewidth}}',
            r'\vspace{-6pt}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.32\textheight,keepaspectratio]{{{fig_rel_path(path_obj)}}}',
            rf'\caption{{{clean_cap}}}',
            r'\vspace{-8pt}',
            r'\end{wrapfigure}',
            body_paras,
            r'\par\medskip',
        ])
    if kind == 'fig_text':
        _, path_obj, cap, side, box_title, items, fig_ratio = block
        text_ratio = round(0.96 - fig_ratio, 2)
        clean_cap = format_inline(strip_fig_prefix(cap))
        if isinstance(items, (list, tuple)):
            inner = '\n'.join([r'\begin{itemize}[leftmargin=1.4em,itemsep=2pt,topsep=2pt]', *[r'\item ' + format_inline(x) for x in items], r'\end{itemize}'])
        else:
            inner = format_inline(str(items))
        fig_box = '\n'.join([
            rf'\begin{{minipage}}[c]{{{fig_ratio:.2f}\linewidth}}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.25\textheight,keepaspectratio]{{{fig_rel_path(path_obj)}}}',
            rf'\caption{{{clean_cap}}}',
            r'\end{minipage}',
        ])
        txt_box = '\n'.join([
            rf'\begin{{minipage}}[c]{{{text_ratio:.2f}\linewidth}}',
            r'{\setlength{\fboxsep}{7pt}%',
            r'\fcolorbox{black!25}{black!3}{%',
            r'\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}{\raggedright%',
            rf'\wuhao\textbf{{{format_inline(box_title)}}}\par\smallskip {inner}',
            r'}}',
            r'}',
            r'\end{minipage}',
        ])
        pair = (fig_box + r'\hfill' + '\n' + txt_box) if side == 'left' else (txt_box + r'\hfill' + '\n' + fig_box)
        return '\n'.join([r'\begin{figure}[htb]', r'\centering', pair, r'\end{figure}'])
    if kind == 'fig_table':
        _, path_obj, cap, headers, rows, side, fig_ratio = block
        tbl_ratio = round(0.97 - fig_ratio, 2)
        clean_cap = format_inline(strip_fig_prefix(cap))
        # Build compact table fitting inside tbl_ratio minipage
        n = len(headers)
        col_w = [round(0.90 / n, 2)] * n if n != 2 else [0.24, 0.70]
        if n == 3:
            col_w = [0.24, 0.28, 0.40]
        spec = ''.join(f'L{{{w:.2f}\\linewidth}}' for w in col_w)
        header_row = ' & '.join(r'\textbf{' + format_inline(str(h), in_table=True) + '}' for h in headers) + r' \\'
        fig_box = '\n'.join([
            rf'\begin{{minipage}}[c]{{{fig_ratio:.2f}\linewidth}}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.35\textheight,keepaspectratio]{{{fig_rel_path(path_obj)}}}',
            rf'\caption{{{clean_cap}}}',
            r'\end{minipage}',
        ])
        tbl_box = '\n'.join([
            rf'\begin{{minipage}}[c]{{{tbl_ratio:.2f}\linewidth}}',
            r'\footnotesize',
            r'\setlength{\tabcolsep}{2.5pt}',
            r'\renewcommand{\arraystretch}{1.18}',
            rf'\begin{{tabular}}{{{spec}}}',
            r'\toprule',
            header_row,
            r'\midrule',
            *render_table_rows(rows),
            r'\bottomrule',
            r'\end{tabular}',
            r'\end{minipage}',
        ])
        pair = (fig_box + r'\hfill' + '\n' + tbl_box) if side == 'left' else (tbl_box + r'\hfill' + '\n' + fig_box)
        return '\n'.join([r'\begin{figure}[htb]', r'\centering', pair, r'\end{figure}'])
    raise ValueError(f'Unknown block type: {kind}')


def write_latex_sources(blocks):
    BODY_DIR.mkdir(parents=True, exist_ok=True)
    for old in BODY_DIR.glob('*.tex'):
        old.unlink()

    chapters = []
    current = None
    appendix_started = False
    app_idx = 0
    ch_idx = 0

    for block in blocks:
        if block[0] == 'h1':
            kind, title = strip_heading_prefix('h1', block[1])
            if kind == 'appendix':
                app_idx += 1
                fname = f'app_{chr(64 + app_idx)}.tex'
                prefix = ''
                if not appendix_started:
                    appendix_started = True
                    prefix = '\n'.join([
                        r'\appendix',
                        r'\addtocontents{toc}{\protect\reporttocappendices}',
                        r'\ctexset{chapter/name={附录\space,},chapter/number=\Alph{chapter}}',
                        r'\renewcommand{\prechaptername}{附录~}',
                        r'\renewcommand{\postchaptername}{}',
                        '',
                    ])
                current = (fname, [prefix + rf'\chapter{{{format_inline(title)}}}'])
            else:
                ch_idx += 1
                fname = f'ch_{ch_idx:02d}.tex'
                prefix = ''
                current = (fname, [prefix + rf'\chapter{{{format_inline(title)}}}'])
            chapters.append(current)
        else:
            if current is None:
                current = ('ch_00.tex', [])
                chapters.append(current)
            current[1].append(render_block(block))

    index_lines = []
    for fname, lines in chapters:
        (BODY_DIR / fname).write_text('\n\n'.join(lines).rstrip() + '\n', encoding='utf-8')
        stem = fname[:-4]
        index_lines.append(rf'\input{{body/{stem}}}')
    (BODY_DIR / 'index.tex').write_text('\n'.join(index_lines) + '\n', encoding='utf-8')


def find_tectonic():
    candidates = [
        os.environ.get('REPORT_TECTONIC'),
        shutil.which('tectonic'),
        str(Path.home() / '.local/share/course-report-tools/tectonic/tectonic'),
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def compile_latex_pdf(blocks):
    write_latex_sources(blocks)
    build_dir = Path(os.environ.get('REPORT_LATEX_BUILD', '/tmp/eleme-report-latex-build'))
    build_dir.mkdir(parents=True, exist_ok=True)
    tectonic = None if os.environ.get('REPORT_ENGINE') == 'xelatex' else find_tectonic()
    if tectonic:
        cmd = [tectonic]
        if os.environ.get('REPORT_TECTONIC_OFFLINE', '1') == '1':
            cmd.append('-C')
        cmd.extend(['-o', str(build_dir), 'tjumain.tex'])
        subprocess.run(cmd, cwd=SOURCE_DIR, check=True)
        built_pdf = build_dir / 'tjumain.pdf'
    else:
        xelatex = shutil.which('xelatex')
        if not xelatex:
            raise RuntimeError('Neither tectonic nor xelatex was found')
        for _ in range(2):
            subprocess.run(
                [xelatex, '-interaction=nonstopmode', '-halt-on-error', f'-output-directory={build_dir}', 'tjumain.tex'],
                cwd=SOURCE_DIR,
                check=True,
            )
        built_pdf = build_dir / 'tjumain.pdf'
    shutil.copy2(built_pdf, OUT_PDF)
    print(f'Saved LaTeX PDF: {OUT_PDF} ({OUT_PDF.stat().st_size // 1024} KB)')
