import argparse
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/report-assets/evidence'


def node_summary(text):
    fields = {}
    for key in ('tests', 'pass', 'fail', 'skipped'):
        fields[key] = int(re.search(r'^# ' + key + r' (\d+)$', text, re.M).group(1))
    return {'tests': fields['tests'], 'passed': fields['pass'],
            'failures': fields['fail'], 'skipped': fields['skipped']}


def archive_suites(suites, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for path in destination.glob('TEST-*.xml'):
        path.unlink()
    for suite in suites:
        for element in list(suite):
            if element.tag in ('properties', 'system-out', 'system-err'):
                suite.remove(element)
            elif element.tag == 'testcase':
                for child in list(element):
                    if child.tag in ('system-out', 'system-err'):
                        element.remove(child)
        ET.ElementTree(suite).write(destination / f"TEST-{suite.attrib['name']}.xml",
                                   encoding='utf-8', xml_declaration=True)


def main():
    parser = argparse.ArgumentParser()
    for label in ('backend', 'frontend', 'build', 'checks'):
        parser.add_argument(f'--{label}-log', type=Path, required=True)
    parser.add_argument('--date', default=date.today().isoformat())
    parser.add_argument('--junit-dir', type=Path, default=ROOT / 'backend/target/surefire-reports')
    parser.add_argument('--native-junit-dir', type=Path)
    parser.add_argument('--native-log', type=Path)
    args = parser.parse_args()
    logs = {name: getattr(args, name + '_log').read_text() for name in ('backend', 'frontend', 'build', 'checks')}
    suites = [ET.parse(path).getroot() for path in sorted(args.junit_dir.glob('TEST-*.xml'))]
    if not suites or 'BUILD SUCCESS' not in logs['backend'] or 'DONE  Build complete.' not in logs['build']:
        raise ValueError('Expected completed successful test and build logs')
    backend = {name: sum(int(suite.get(name, '0')) for suite in suites)
               for name in ('tests', 'failures', 'errors', 'skipped')}
    backend['passed'] = backend['tests'] - backend['failures'] - backend['errors'] - backend['skipped']
    totals = re.findall(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', logs['backend'])
    if not totals or tuple(map(int, totals[-1])) != tuple(backend[key] for key in ('tests', 'failures', 'errors', 'skipped')):
        raise ValueError('Backend log totals do not match the current JUnit XML')
    frontend = node_summary(logs['frontend'])
    scripts = node_summary(logs['checks'])
    if backend['failures'] or backend['errors'] or frontend['failures'] or scripts['failures']:
        raise ValueError('Validation contains failures')
    if 'Repository checks passed:' not in logs['checks'] or '架构约束检查通过。' not in logs['checks']:
        raise ValueError('Missing repository or architecture checks')
    native = {'executed': False, 'reason': '真实中间件测试尚未补测'}
    if args.native_junit_dir or args.native_log:
        if not args.native_junit_dir or not args.native_log:
            raise ValueError('Provide both --native-junit-dir and --native-log')
        native_suites = [ET.parse(path).getroot() for path in sorted(args.native_junit_dir.glob('TEST-*.xml'))]
        matching = [suite for suite in native_suites if suite.get('name', '').endswith('NativeInfrastructureJourneyTest')]
        if len(matching) != 1:
            raise ValueError('Expected exactly one NativeInfrastructureJourneyTest result')
        suite = matching[0]
        native = {key: int(suite.get(key, '0')) for key in ('tests', 'failures', 'errors', 'skipped')}
        native['passed'] = native['tests'] - native['failures'] - native['errors'] - native['skipped']
        native['executed'] = native['tests'] > native['skipped']
        native['date'] = args.date
        native_text = args.native_log.read_text()
        if native['tests'] != 4 or native['skipped'] or native['failures'] or native['errors'] or 'BUILD SUCCESS' not in native_text:
            raise ValueError('Native suite must execute four successful tests without skips')
        selected_native = [suite for suite in native_suites if suite.get('name', '').endswith(
            ('NativeInfrastructureJourneyTest', 'EvolutionJourneyTest', 'OrderNameSnapshotJourneyTest'))]
        archive_suites(selected_native, EVIDENCE / 'native-junit')
        native_lines = [line for line in native_text.splitlines() if ('Tests run:' in line and ' -- in ' not in line) or any(marker in line for marker in ('BUILD SUCCESS', 'Total time:', 'Finished at:'))]
        (EVIDENCE / 'native-summary.txt').write_text('\n'.join(native_lines) + '\n')
    summary = {
        'date': args.date,
        'business_source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'backend': backend, 'frontend': frontend, 'scripts': scripts,
        'architecture_checks': logs['checks'].count('[ OK ]'),
        'build': {'success': True, 'warnings': 'bundle size and entrypoint size'},
        'native_infrastructure': native,
        'input_sha256': {name: hashlib.sha256(text.encode()).hexdigest() for name, text in logs.items()},
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    archive_suites(suites, EVIDENCE / 'junit')
    (EVIDENCE / 'validation-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    backend_lines = [line for line in logs['backend'].splitlines() if
                     ('Tests run:' in line and ' -- in ' not in line) or
                     any(marker in line for marker in ('BUILD SUCCESS', 'Total time:', 'Finished at:'))]
    (EVIDENCE / 'backend-summary.txt').write_text('\n'.join(backend_lines) + '\n')
    (EVIDENCE / 'frontend-summary.txt').write_text('\n'.join(line for line in logs['frontend'].splitlines() if re.match(r'^# (tests|pass|fail|skipped|cancelled|todo|duration_ms) ', line)) + '\n')
    (EVIDENCE / 'architecture-final.txt').write_text(logs['checks'])
    (EVIDENCE / 'frontend-build-summary.txt').write_text('\n'.join(line for line in logs['build'].splitlines() if any(marker in line for marker in ('WARNING', 'warning', 'Build at:', 'DONE', 'Hash:', 'asset size limit:', 'entrypoint size limit:'))) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
