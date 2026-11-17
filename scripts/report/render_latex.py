import os
import re
import shutil
import subprocess
from pathlib import Path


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
            if breakable and (ch in ('/', '_', '-', ':', '=', ',', '(', '@') or (ch == '.' and prev.isalpha())):
                parts.append(r'\allowbreak ')
        prev = ch
    return ''.join(parts)


def format_code_inline(text):
    return r'\code{' + escape_tex(text, breakable=True) + '}'


def format_inline(text, in_table=False):
    tokens = re.split(r'(`[^`]+`|\*\*[^*]+\*\*)', text)
    out = []
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('`') and tok.endswith('`') and len(tok) >= 2:
            out.append(format_code_inline(tok[1:-1]))
        elif tok.startswith('**') and tok.endswith('**') and len(tok) >= 4:
            out.append(r'\textbf{' + escape_tex(tok[2:-2], breakable=in_table) + '}')
        else:
            out.append(escape_tex(tok, breakable=in_table))
    return ''.join(out)


def strip_heading_prefix(level, title):
    if level == 'h1':
        m = re.match(r'^第\s*\d+\s*章\s*(.+)$', title)
        if m:
            return 'chapter', m.group(1).strip()
        m = re.match(r'^附录\s*[A-E]\s*(.+)$', title)
        if m:
            return 'appendix', m.group(1).strip()
        return 'chapter', title.strip()
    if level == 'h2':
        m = re.match(r'^(?:\d+\.\d+|[A-E]\.\d+)\s+(.+)$', title)
        return 'section', (m.group(1).strip() if m else title.strip())
    m = re.match(r'^(?:\d+\.\d+\.\d+|[A-E]\.\d+\.\d+)\s+(.+)$', title)
    if m:
        return 'subsection', m.group(1).strip()
    return 'subsection*', title.strip()


def strip_fig_prefix(caption):
    return re.sub(r'^图\s*\d+[-—.]\d+\s*', '', caption).strip()


def table_col_widths(headers):
    n = len(headers)
    if n == 2:
        if headers[0] in ('契约维度', '检查维度', '历史验收序号'):
            return ['0.22\\linewidth', '0.72\\linewidth'], r'\small'
        return ['0.34\\linewidth', '0.60\\linewidth'], r'\small'
    if n == 3:
        return ['0.22\\linewidth', '0.28\\linewidth', '0.42\\linewidth'], r'\small'
    if n == 4:
        if '字段数' in headers:
            return ['0.22\\linewidth', '0.24\\linewidth', '0.09\\linewidth', '0.35\\linewidth'], r'\small'
        return ['0.16\\linewidth', '0.22\\linewidth', '0.24\\linewidth', '0.28\\linewidth'], r'\small'
    if n == 5:
        return ['0.14\\linewidth', '0.22\\linewidth', '0.11\\linewidth', '0.20\\linewidth', '0.23\\linewidth'], r'\footnotesize'
    if n == 6:
        return ['0.16\\linewidth', '0.18\\linewidth', '0.08\\linewidth', '0.13\\linewidth', '0.09\\linewidth', '0.24\\linewidth'], r'\footnotesize'
    pct = round(0.90 / max(n, 1), 2)
    return [f'{pct:.2f}\\linewidth'] * n, r'\footnotesize'


def render_table(headers, rows):
    widths, font_cmd = table_col_widths(headers)
    spec = ''.join(f'L{{{w}}}' for w in widths)
    header_row = ' & '.join(r'\textbf{' + format_inline(str(h), in_table=True) + '}' for h in headers) + r' \\'
    lines = [
        '{',
        font_cmd,
        r'\setlength{\tabcolsep}{3.5pt}',
        r'\renewcommand{\arraystretch}{1.25}',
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
    ]
    for row in rows:
        cells = []
        for cell in row:
            cell_text = str(cell)
            cell_lines = [format_inline(line, in_table=True) for line in cell_text.split('\n')]
            cells.append(r'\newline '.join(cell_lines))
        lines.append(' & '.join(cells) + r' \\')
    lines.extend([r'\end{longtable}', '}'])
    return '\n'.join(lines)


def render_code(title, body):
    safe_title = format_inline(title, in_table=True)
    safe_body = body.replace('\r\n', '\n').replace('\r', '\n').rstrip('\n')
    if '\\end{lstlisting}' in safe_body:
        safe_body = safe_body.replace('\\end{lstlisting}', '\\end {lstlisting}')
    return '\n'.join([
        rf'\begin{{lstlisting}}[caption={{{safe_title}}}]',
        safe_body,
        r'\end{lstlisting}',
    ])


def fig_rel_path(path_obj):
    rel = Path(path_obj).resolve().relative_to(ROOT / 'docs')
    return '../' + rel.as_posix()


def render_block(block):
    kind = block[0]
    if kind == 'h2':
        _, text = strip_heading_prefix('h2', block[1])
        return rf'\section{{{format_inline(text, in_table=True)}}}'
    if kind == 'h3':
        cmd, text = strip_heading_prefix('h3', block[1])
        return rf'\{cmd}{{{format_inline(text, in_table=True)}}}'
    if kind == 'p':
        return format_inline(block[1]) + '\n'
    if kind == 'bullets':
        items = '\n'.join(r'\item ' + format_inline(item) for item in block[1])
        return '\n'.join([r'\begin{itemize}', items, r'\end{itemize}'])
    if kind == 'callout':
        return rf'\reportcallout{{{format_inline(block[1])}}}{{{format_inline(block[2])}}}'
    if kind == 'table':
        return render_table(block[1], block[2])
    if kind == 'code':
        return render_code(block[1], block[2])
    if kind == 'fig':
        _, path_obj, cap, w = block
        width_ratio = min(0.95, max(0.55, float(w) / 6.4))
        clean_cap = format_inline(strip_fig_prefix(cap))
        return '\n'.join([
            r'\begin{figure}[H]',
            r'\centering',
            rf'\includegraphics[width={width_ratio:.2f}\linewidth,height=0.68\textheight,keepaspectratio]{{{fig_rel_path(path_obj)}}}',
            rf'\caption{{{clean_cap}}}',
            r'\end{figure}',
        ])
    if kind == 'fig_pair':
        _, p1, c1, p2, c2 = block
        return '\n'.join([
            r'\begin{figure}[H]',
            r'\centering',
            r'\begin{minipage}[t]{0.48\linewidth}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.42\textheight,keepaspectratio]{{{fig_rel_path(p1)}}}',
            rf'\caption{{{format_inline(strip_fig_prefix(c1))}}}',
            r'\end{minipage}\hfill',
            r'\begin{minipage}[t]{0.48\linewidth}',
            r'\centering',
            rf'\includegraphics[width=\linewidth,height=0.42\textheight,keepaspectratio]{{{fig_rel_path(p2)}}}',
            rf'\caption{{{format_inline(strip_fig_prefix(c2))}}}',
            r'\end{minipage}',
            r'\end{figure}',
        ])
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
                        r'\ctexset{chapter/name={附录\space,},chapter/number=\Alph{chapter}}',
                        r'\renewcommand{\prechaptername}{附录~}',
                        r'\renewcommand{\postchaptername}{}',
                        '',
                    ])
                current = (fname, [prefix + rf'\chapter{{{format_inline(title)}}}'])
            else:
                ch_idx += 1
                fname = f'ch_{ch_idx:02d}.tex'
                current = (fname, [rf'\chapter{{{format_inline(title)}}}'])
            chapters.append(current)
        else:
            if current is None:
                current = ('ch_00.tex', [])
                chapters.append(current)
            current[1].append(render_block(block))

    index_lines = []
    for fname, lines in chapters:
        (BODY_DIR / fname).write_text('\n\n'.join(lines) + '\n', encoding='utf-8')
        stem = fname[:-4]
        index_lines.append(rf'\input{{body/{stem}}}')
    (BODY_DIR / 'index.tex').write_text('\n'.join(index_lines) + '\n', encoding='utf-8')


def find_tectonic():
    candidates = [
        os.environ.get('REPORT_TECTONIC'),
        shutil.which('tectonic'),
        '/home/wenli/.local/share/course-report-tools/tectonic/tectonic',
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def compile_latex_pdf(blocks):
    write_latex_sources(blocks)
    build_dir = Path(os.environ.get('REPORT_LATEX_BUILD', '/tmp/eleme-report-latex-build'))
    build_dir.mkdir(parents=True, exist_ok=True)
    tectonic = find_tectonic()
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
