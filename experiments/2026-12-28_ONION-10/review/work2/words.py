import difflib,re,sys
a=open('snap/REPORT.md').read().splitlines()
for f in (0,1):
    b=open(f'snap/REHEARSAL-{f}-left.md').read().splitlines()
    print('#### репетиция',f)
    s=difflib.SequenceMatcher(None,a,b,autojunk=False)
    for tag,i1,i2,j1,j2 in s.get_opcodes():
        if tag=='equal': continue
        A,B=a[i1:i2],b[j1:j2]
        if any('| photocraft' in x for x in B): print('  [таблица §5 — пропускаю]'); continue
        ta=re.findall(r'\S+|\n','\n'.join(A)); tb=re.findall(r'\S+|\n','\n'.join(B))
        w=difflib.SequenceMatcher(None,ta,tb,autojunk=False)
        for t,x1,x2,y1,y2 in w.get_opcodes():
            if t!='equal': print(f'  строка {i1+1}: «{" ".join(ta[max(0,x1-6):x1])}» −[{" ".join(ta[x1:x2])}] +[{" ".join(tb[y1:y2])}]')
