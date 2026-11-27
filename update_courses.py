from pathlib import Path
import argparse, csv, json, re, subprocess, sys, tempfile
from datetime import datetime
from collections import Counter
from extract_courses import extract, header

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--offline', nargs=2, type=Path, metavar=('SUMMER1','SUMMER2'))
parser.add_argument('--visible', action='store_true')
parser.add_argument('--output', type=Path, default=BASE/'published')
args = parser.parse_args()

with tempfile.TemporaryDirectory() as work:
    stage = Path(work)
    if args.offline:
        paths = args.offline
    else:
        subprocess.run([sys.executable, str(BASE/'download_courses_v7.py'), '--output', str(stage)] + (['--visible'] if args.visible else []), check=True)
        paths = [stage/'summer1.pdf', stage/'summer2.pdf']
    rows = []
    for path, session, expected in zip(paths, ['Summer I','Summer II'], ['Summer I','Summer II']):
        raw = subprocess.check_output(['pdftotext','-layout',str(path),'-'], text=True)
        if not re.search(r'Academic Year\s+'+expected+r'\s*$',raw,re.M):
            raise ValueError(f'Unexpected session in {path.name}')
        records = extract(path,session)
        expected_count = sum(bool(header.match(line.strip())) for line in raw.splitlines())
        if not records or len(records) != expected_count:
            raise ValueError(f'{session}: course count mismatch')
        for r in records:
            if not all(r[k] for k in ('area','subject','title','professor','description','days')):
                raise ValueError(f'Missing data: {r["code"]}')
            if any(datetime.strptime(r[k],'%m/%d/%Y').year != 2027 for k in ('start_date','end_date')):
                raise ValueError('Unexpected course year')
        keys = [(r['code'],r['section']) for r in records]
        if len(keys) != len(set(keys)):
            raise ValueError(f'Duplicate section in {session}')
        rows.extend(records)
        print(f'{session}: {len(records)} validated sections')
    out = args.output.resolve()
    payload = json.dumps(rows,ensure_ascii=False,indent=2)
    old = out/'summer_courses.json'
    if old.exists():
        previous = json.loads(old.read_text())
        if previous == rows:
            print('No changes to course data.')
        else:
            print('Course data changed. Previous/current counts:', dict(Counter(r['session'] for r in previous)),dict(Counter(r['session'] for r in rows)))
            for session in ('Summer I','Summer II'):
                a = sum(r['session']==session for r in previous)
                b = sum(r['session']==session for r in rows)
                if a and b < a/2:
                    raise ValueError(f'{session}: unusually large decline; review manually before publishing')
    html = (BASE/'directory_template.html').read_text().replace('__UPDATED__',datetime.now().astimezone().strftime('%Y-%m-%d')).replace('__COURSE_DATA__',payload.replace('<','\\u003c'))
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp = Path(tmp)
        (tmp/'summer_courses.json').write_text(payload,encoding='utf-8')
        (tmp/'summer_course_directory.html').write_text(html,encoding='utf-8')
        with (tmp/'summer_courses.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
        for name,path in zip(('summer1.pdf','summer2.pdf'),paths):
            (tmp/name).write_bytes(path.read_bytes())
        for f in tmp.iterdir():
            f.replace(out/f.name)
    print(f'SUCCESS: {len(rows)} course sections published locally in {out}')
