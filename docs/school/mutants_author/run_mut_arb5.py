"""Мои мутанты правки по арбитру 5, находка B, случай S4 (ворота 5): строка 3 docs/school/phone_brain.txt — адрес репозитория
и ветки; сверка цепочки требует SRC страницы = строка 3 + строка 2 (docs/school/jobs/make_day.py, chain()).
Прогон — как run_mut_r3fix.py (копия дерева; сначала kid/test_school_r3fix.py, для выживших — остальные самопроверки дня).
После этой правки мутант C04 из run_mut_r3fix.py не применяется: его строка изменилась (запятая ушла за новое условие).
Запуск из корня: python3 docs/school/mutants_author/run_mut_arb5.py [имена через запятую]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_mut_r3fix as R
F = "docs/school/jobs/make_day.py"
NEW = '\n             and (len(L) < 3 or src[0] == L[2].rstrip("/") + "/" + L[1]),'
R.M = [
 ("A01", F, NEW, ",", "сверки репозитория и ветки нет (как до правки)"),
 ("A02", F, 'and (len(L) < 3 or src[0] ==', 'and (len(L) < 4 or src[0] ==', "строка 3 есть, а сверка выключена"),
 ("A03", F, 'src[0] == L[2].rstrip("/") + "/" + L[1]),', 'src[0].startswith(L[2])),', "адрес — только начало: лишний сегмент между адресом и путём проходит"),
 ("A04", F, 'src[0] == L[2].rstrip("/") + "/" + L[1]),', 'src[0] == L[2] + "/" + L[1]),', "без rstrip: двойная косая — верная страница не проходит"),
 ("A05", F, 'src[0] == L[2].rstrip("/") + "/" + L[1]),', 'src[0].endswith(L[2].rstrip("/") + "/" + L[1])),', "мусор перед адресом проходит"),
 ("A06", F, 'and (len(L) < 3 or src[0] ==', 'and (len(L) >= 3 or src[0] ==', "условие перевёрнуто: при трёх строках сверки нет"),
]
if __name__ == "__main__":
    R.main()
