"""Recompute the two pairs of transfer tasks from the archived CSV inputs."""
from csv import reader
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile
import json
from PIL import Image

BASE = Path(__file__).resolve().parent
TASKS = {
    'T374': ('%', max),  # completion rate
    'T563': ('单', max),  # completed requests
    'T816': ('件', min),  # defect count
    'T249': ('%', min),  # defect rate
}

def expected(archive, key):
    unit, best = TASKS[key]
    data = archive.read(f'cases/{key}/data.csv').decode('utf-8-sig')
    rows = list(reader(StringIO(data)))[1:]
    vals = {}
    for site in '甲乙':
        totals = [sum(int(r[col]) for r in rows if r[0] == site) for col in (2, 3)]
        if key == 'T249':
            # The defect-rate prompt assigns equal weight to each nonempty day.
            rates = [100 * int(r[3]) / int(r[2]) for r in rows if r[0] == site and int(r[2]) > 0]
            vals[site] = round(sum(rates)/len(rates), 2)
        elif key == 'T374':
            vals[site] = round(100 * totals[1] / totals[0], 2)
        else:
            vals[site] = totals[1]
    return dict(winner=best(vals, key=vals.get), value_a=vals['甲'], value_b=vals['乙'], unit=unit)

def check(batch):
    errors = []
    with ZipFile(BASE / 'Office_Transfer.zip') as tasks, ZipFile(BASE / f'Office_{batch}.zip') as run:
        for key in TASKS:
            target = expected(tasks, key)
            received = json.loads(run.read(f'results/{key}/answer.json'))
            with Image.open(BytesIO(run.read(f'results/{key}/brief.png')), formats=['PNG']) as picture:
                picture.verify()
            for field, val in target.items():
                if received.get(field) != val or isinstance(received.get(field), bool):
                    errors.append(f'{key}/{field}')
    print(f'Transfer {batch}: {16-len(errors)}/16 fields, 4 readable PNG files')
    if errors:
        raise ValueError('Failed checks: ' + ', '.join(errors))

if __name__ == '__main__':
    for batch in 'AB':
        check(batch)
