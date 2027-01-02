"""Второй заход REG32-01 р3: раннер run_mut_r3.py со списком mutants_r3b.M (мои мутанты против моего патча р3).
python3 run_mut_r3b.py <вывод.json> [id-префикс или список через запятую] [--extra <файл проверки>…]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mut_r3 as RM
from mutants_r3b import M
RM.M = M
if __name__ == "__main__":
    RM.main()
