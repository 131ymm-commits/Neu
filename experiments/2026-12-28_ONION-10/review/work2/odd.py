import json,re,difflib,base64
from pathlib import Path
G=Path('/home/user/Neu/gha_out'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
print('=== 1. негодные у отдельной программы (пробный прогон judge_own): где первое отличие')
for c in ('cadcraft','effectcraft','photocraft','wordcraft','designcraft','materialcraft','filmcraft','lightcraft','texturecraft'):
    bad=R(f'ask_{c}','judge_own')['вопросы']['негодные']
    print('--',c,len(bad))
    for q,(a,b) in list(bad.items())[:16]:
        i=next((k for k,(x,y) in enumerate(zip(a,b)) if x!=y),0); print('   ',re.sub(r'\s+',' ',q)[:60],'|',re.sub(r'\s+',' ',a[max(0,i-34):i+14]),'≠',re.sub(r'\s+',' ',b[max(0,i-34):i+14]))
print('=== 2. О и Х на спорных вопросах (пять повторов)')
for c in ('photocraft','vectorcraft','soundcraft','designcraft','deckcraft','effectcraft','texturecraft'):
    j=R(f'again1_{c}','again'); print('--',c,'раз',j['раз'],'у самой Р непостоянны:',[q[:60] for q in j['у самой Р непостоянны']],'всегда иначе Х:',len(j['всегда иначе, чем у Р']['обычная']),'О:',len(j['всегда иначе, чем у Р']['О']),'только сжатие:',len(j['только сжатие']))
    for q,t in j['вопросы'].items():
        s={k:sorted((a,n) for n,a in t[k]) for k in ('Р','О','обычная')}
        if q in j['всегда иначе, чем у Р']['обычная']: print('    ',q[:80],'| Х==О:',s['О']==s['обычная'],'| ответов Р/О/Х:',[len(s[k]) for k in s])
j=R('again1_deckcraft','again')
q=[q for q in j['вопросы'] if 'saveBytes' in q][0]; t=j['вопросы'][q]
a,b=t['Р'][0][1],t['обычная'][0][1]; print('=== 3. deckcraft', q, len(a),len(b)); 
i=next((k for k,(x,y) in enumerate(zip(a,b)) if x!=y),0); print(re.sub(r'\s+',' ',a[:200])); print('   Р:',a[max(0,i-80):i+60]); print('   Х:',b[max(0,i-80):i+60]); print('обрезано до 20000:', a.endswith('…'), b.endswith('…'))
print('=== 4. wordcraft'); w=R('again2_wordcraft','again')
for q,t in w['вопросы'].items():
    x=t['обычная']; print('  ',q[:70],{k:[n for n,_ in t[k]] for k in t}, 'частый ответ Х==Р:', x[0][1]==t['Р'][0][1], 'О==Р:', t['О'][0][1]==t['Р'][0][1])
    if len(x)>1:
        for l in difflib.unified_diff(x[0][1].replace('\\n','\n').splitlines(),x[1][1].replace('\\n','\n').splitlines(),lineterm='',n=0): print('        ',l[:170])
print((G/'onion10_again2_wordcraft/log.txt').read_text()[-900:])
