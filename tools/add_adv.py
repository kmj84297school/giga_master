"""심화 문제(adv)를 work/qsrc/<단원>.json 끝에 붙인다. 같은 id가 있으면 바꾼다(다시 실행해도 안전).
사용법: python -I tools/add_adv.py work/adv/I.json [work/adv/III.json …]
파일 이름(I, III, IV, V, VI)으로 단원을 정한다. "adv"가 없으면 true로 넣는다."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in sys.argv[1:]:
    new = json.load(open(path, encoding='utf-8'))
    unit = os.path.basename(path).split('.')[0]
    num = {'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5', 'VI': '6'}[unit]
    dst = os.path.join(ROOT, 'work', 'qsrc', num + '.json')
    qs = json.load(open(dst, encoding='utf-8'))
    pos = {q['id']: i for i, q in enumerate(qs)}
    for q in new:
        q.setdefault('adv', True)
        assert len(q['c']) == 5 and 1 <= q['a'] <= 5, q['id']
        if q['t'] == 'combo':
            assert q.get('bx') or q['c'][0].endswith('개'), q['id']
        if q['id'] in pos:
            qs[pos[q['id']]] = q
        else:
            qs.append(q)
    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write('[\n' + ',\n'.join(json.dumps(q, ensure_ascii=False) for q in qs) + '\n]\n')
    print(unit, '심화', len(new), '→ 전체', len(qs))
