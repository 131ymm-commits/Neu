import json,re,base64,zipfile,io
from pathlib import Path
from collections import Counter,defaultdict
G=Path('/home/user/Neu/gha_out'); E=Path('/home/user/Neu/experiments/2026-12-28_ONION-10'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]
print('=== 1. негодные у остальных программ: где первое отличие')
for c in ('boxcraft','figcraft','loopcraft','vectorcraft','soundcraft'):
    bad=R(f'ask_{c}','judge_own')['вопросы']['негодные']; print('--',c,len(bad))
    for q,(a,b) in list(bad.items())[:5]:
        i=next((k for k,(x,y) in enumerate(zip(a,b)) if x!=y),0); print('   ',re.sub(r'\s+',' ',q)[:66],'|',re.sub(r'\s+',' ',a[max(0,i-36):i+16]),'≠',re.sub(r'\s+',' ',b[max(0,i-36):i+16]))
s=R('ask_cadcraft','said')['чертёж: папка/report/report.json']; print('=== 2. cadcraft report.json (первые 700 знаков):',re.sub(r'\s+',' ',s)[:700])
print('=== 3. deckcraft file.saveBytes: содержимое')
t=R('again1_deckcraft','again')['вопросы']['команды 1: run_command {"command": "file.saveBytes"}']; z=[]
for k in ('Р','обычная'):
    d=json.loads(json.loads(t[k][0][1])['content'][0]['text']); f=zipfile.ZipFile(io.BytesIO(base64.b64decode(d['data']))); z.append({i.filename:f.read(i) for i in f.infolist()}); print(k,d['bytes'],len(z[-1]),'файлов внутри')
print('внутри то же:',z[0]==z[1])
print('=== 4. слова сломавшейся проверки soundcraft')
for j,n in (('judge2_soundcraft','judge_обычная'),('judge2_soundcraft','judge_О'),('cause_soundcraft_own','judge_причина')):
    w=R(j,n)['проверки'].get('что сказали сломавшиеся'); print(j,n,re.sub(r'\s+',' ',json.dumps(w,ensure_ascii=False))[:560])
print('=== 5. порчи'); h=R('harms','harm'); print({k:v for k,v in h.items() if not isinstance(v,(list,dict))}, 'пропущены',len(h.get('пропущены',[])))
for x in h['порчи']: print('  ',json.dumps(x,ensure_ascii=False)[:330])
print('=== 6. подмены в химере'); toml=(G/'onion10_chimera/chimera.toml').read_text() if (G/'onion10_chimera/chimera.toml').exists() else ''
for l in toml.splitlines():
    if re.search(r'^\s*"?(egui-wgpu|wgpu-hal|egui-phosphor)|^\[patch',l): print('  ',l[:200])
print('=== 7. две ревизии и двойные записи в chimera.lock'); lock=(G/'onion10_chimera/chimera.lock').read_text(); P=[dict(re.findall(r'^(name|version|source) = "([^"]*)"',b,re.M)) for b in lock.split('[[package]]')[1:]]
rev=defaultdict(list)
for p in P:
    if 'storytold' in p.get('source',''): rev[p['source'].split('#')[0][-90:]].append(p['name'])
for k,v in rev.items(): print('  ',k,len(v),v[:6] if len(v)<12 else '')
d=Counter((p['name'],p['version']) for p in P); print('   одно имя и версия дважды:',[k for k,v in d.items() if v>1]); print('   egui-wgpu и др.:',[(p['name'],p['version'],p.get('source','ПАПКА')[-60:]) for p in P if p['name'] in('egui-wgpu','wgpu-hal','egui-phosphor')])
