"""REG32-01 р4, проверяющий: та же разностная проверка (equiv_probe_r4.py), но для второго захода (mutants_r4b.py: V10, V13, V15 и др.).
python3 equiv_probe_r4b.py <id,id,…> → equiv_probe_r4b.json"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import equiv_probe_r4 as P
from mutants_r4b import M
P.MD = {x["id"]: x for x in M}; P.OUTJ = os.path.join(HERE, "equiv_probe_r4b.json")
if __name__ == "__main__":
    P.main()
