# свой счёт кругов судьи из сырых ответов
import json,re,difflib
from pathlib import Path
from collections import Counter
G=Path('/home/user/Neu/gha_out'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]; print(len(names))
TIME=re.compile(r'"(?:\w*[mM]s|\w*[sS]econds|render_fps|fps|elapsed\w*)\\?"|render_fps|layoutMs|openSeconds|"ms|seconds',re.I)
tot=[0,0]; left=Counter()
for c in names:
    row=[]; 
    for r in (1,2):
        x=R(f'judge{r}_{c}','judge_обычная'); o=R(f'judge{r}_{c}','judge_О'); q=x['вопросы']; t=x['проверки'].get('сравнение',{}); u=set(q['негодные']); 
        row.append(dict(годн=q['годных'],всего=q['вопросов'],негодн=u,разошл=q['разошлись'],смысл=set(q['разошлись по смыслу']),всеРазошл=set(q.get('где разошлись',{})),тож=q['то так, то эдак'],Отож=o['вопросы']['то так, то эдак'],Оразошл=o['вопросы']['разошлись'],Осм=set(o['вопросы']['разошлись по смыслу']),лом=t.get('какие сломались'),Олом=o['проверки'].get('сравнение',{}).get('какие сломались'),св=t.get('проверок, проходящих на своей',0),ключи=[k for k in q]))
    a,b=row; tot[0]+=len(a['негодн']); tot[1]+=len(b['негодн'])
    print(f"{c:15} годных {a['годн']+a['св']}→{b['годн']+b['св']}  негодных {len(a['негодн'])}→{len(b['негодн'])} (ушло {len(a['негодн']-b['негодн'])}, пришло {len(b['негодн']-a['негодн'])})  разошлось Х {a['разошл']}→{b['разошл']} О {a['Оразошл']}→{b['Оразошл']}  то так Х {a['тож']}→{b['тож']} О {a['Отож']}→{b['Отож']}  сломано {a['лом']}→{b['лом']} О {a['Олом']}→{b['Олом']}")
    if b['негодн']: print('      остались негодными:', Counter(re.sub(r'\{.*','{…}',q)[:70] for q in b['негодн']).most_common(5))
    if a['негодн']-b['негодн']: print('      стали годными:', sorted(re.sub(r'\s+',' ',q)[:90] for q in a['негодн']-b['негодн'])[:12])
    if b['смысл'] or b['разошл']: print('      расходится во 2-м прогоне:', sorted(b['смысл'])[:8], '| в 1-м те же:', b['смысл']<=a['смысл'], '| О тоже:', b['Осм']==b['смысл'])
print('негодных всего', tot); print('ключи', row[0]['ключи'])
