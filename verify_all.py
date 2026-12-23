"""Replay the three supplied runs locally. No model connection is needed."""
from pathlib import Path
import subprocess
import sys
import csv
import json
from collections import Counter

ROOT = Path(__file__).resolve().parent
def run(*args):
    subprocess.run([sys.executable, '-B', *args], cwd=ROOT, check=True)

def main():
    if not __debug__:
        raise SystemExit('Use Python without -O so the original checks stay enabled.')
    run('bench/eval/keygen.py')
    run('bench/eval/checks.py','inputs/Office_Run.zip','recheck/checks')
    run('repro/evidence.py','recheck/measure')
    run('bench/eval/stress.py','recheck/stress.json')
    stress = json.loads((ROOT/'recheck/stress.json').read_text(encoding='utf8'))
    tests = [case for case in stress if case['condition'] != '原样']
    counts = [sum(t[mode] for t in tests) for mode in ('old_flag','new_flag')]
    assert len(tests) == 60 and counts == [12,48]
    run('transfer/verify.py')
    run('comparison/verify.py')
    with (ROOT/'comparison/checks/核对结果.csv').open(encoding='utf-8-sig',newline='') as f:
        fields=list(csv.DictReader(f))
    assert Counter(r['组别'] for r in fields)=={'A':16,'B':16}
    assert all(r['一致']=='True' for r in fields)
    with (ROOT/'comparison/checks/逐页评审.csv').open(encoding='utf-8-sig',newline='') as f:
        reviews=list(csv.DictReader(f))
    assert len(reviews)==8
    for group, expected in [('A',(0,0)),('B',(4,1))]:
        pages=[x for x in reviews if x['组别']==group]
        direct=sum(x['主图判读']=='直接读出' for x in pages)
        passed=sum(x['整页判定']=='可直接用' for x in pages)
        assert len(pages)==4 and (direct,passed)==expected
        print(f'{group} · 16/16 fields · archived ratings: {direct}/4 readable comparisons, {passed}/4 ready for use')
    print('Replay complete. Ratings are archived inputs, not new reviews.')

if __name__=='__main__':
    main()
