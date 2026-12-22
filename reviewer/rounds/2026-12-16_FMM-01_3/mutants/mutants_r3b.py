"""FMM-01, р3 проверяющего, ворота 5, второй заход: мутанты pilot.py (f5a74aa8) там, куда первый заход (mutants_r3.py) не бил:
команды П4, обвязка KM (файлы, трасса, старт), check_out при нулевом времени. Каждый — одна механическая правка; (ID, было, стало, строка, что)."""
M2 = [
    ("H01", 'for fmt in ("333", "444", "455", "555", "666"):', 'for fmt in ("333", "444", "455", "555"):', 208, "П4 без 6×6×6"),
    ("H02", '94001 if DRY else 4001, 10**15', '94001 if DRY else 1001, 10**15', 212, "П4: сид пилота П1"),
    ("H03", '        for kind in (0, 1):\n            k = f"f{fmt}_w{kind}"', '        for kind in (0, 0):\n            k = f"f{fmt}_w{kind}"', 210, "П4: только walk 0"),
    ("H04", 'if prev not in (best_file, cur) and', 'if prev != cur and', 164, "KM: удаляется и файл лучшей схемы"),
    ("H05", 'if rank < best: best, best_file = rank, cur; traj.append(', 'if rank < best: best, best_file = rank, cur\n        traj.append(', 163, "KM: трасса — каждый вызов, а не улучшения"),
    ("H06", '"best": len(terms) if ok else best,', '"best": best,', 172, "KM: ранг с нулевыми строками"),
    ("H07", 'if S_["sec"] > 0 else None', 'if S_["sec"] >= 0 else None', 58, "check_out: деление на нулевое время"),
    ("H08", 'f.write(f"(a{i+1}{j+1})*(b{j+1}{k+1})*(c{k+1}{i+1})\\n")', 'f.write(f"(a{i+1}{j+1})*(b{j+1}{k+1})*(c{i+1}{k+1})\\n")', 152, "KM: старт — c не транспонирована"),
    ("H09", 'best = n * m * p; best_file = cur', 'best = n * m * p - 1; best_file = cur', 153, "KM: начальный лучший ранг на 1 меньше школьного"),
    ("H10", '"best_irreducible": rep["best"]["irreducible"]', '"best_irreducible": rep["current"]["irreducible"]', 56, "check_out: несводимость текущей, а не лучшей"),
]
