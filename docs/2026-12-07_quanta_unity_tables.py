#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""КВ-6: таблицы заметки docs/2026-12-07_quanta_unity.md из json расчёта.

Запуск: python3 docs/2026-12-07_quanta_unity_tables.py gha_out/quant_unity/unity_checks.json
Печатает markdown. Каждое число заметки с пометкой [расч-У] — отсюда; ничего не считает заново, кроме
наименьшего, наибольшего и медианы по сетям и пересчёта «сколько заданий нужно» (помечен в выводе как пересчёт).
"""
import json
import math
import sys


def f(x, d=3):
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "да" if x else "нет"
    if isinstance(x, int):
        return str(x)
    if x != x:
        return "нечисло"
    if math.isinf(x):
        return "∞"
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e5 or a < 1e-3:
        m, e = ("%.*e" % (d - 1, x)).split("e")
        return ("%s·10^%d" % (m.replace(".", ","), int(e)))
    if a >= 10 ** d:  # целая часть длиннее числа значащих цифр: округляю до них и печатаю без показателя
        k = int(math.floor(math.log10(a))) - (d - 1)
        return str(int(round(x / 10 ** k) * 10 ** k))
    return ("%.*g" % (d, x)).replace(".", ",")


def rng_(vals, d=3):
    vals = [v for v in vals if v is not None]
    if not vals:
        return "—"
    lo, hi = min(vals), max(vals)
    return f(lo, d) if lo == hi else "%s … %s" % (f(lo, d), f(hi, d))


def main():
    r = json.load(open(sys.argv[1], encoding="utf-8"))
    nets = r["nets"]
    K = len(nets)
    print("Файл: %s; сетей %d; заглушка: %s; размеры %s; параметров %d; numpy %s, python %s; %.1f с"
          % (sys.argv[1], K, f(r["stub"]), json.dumps(r["sizes"], ensure_ascii=False), nets[0]["params"], r["numpy"], r["python"], r["seconds"]))
    print("Потери обучения (первый шаг → последний): " + "; ".join("%s → %s" % (f(n["train_loss_first_last"][0]), f(n["train_loss_first_last"][1])) for n in nets))
    print()
    print("## Счёт проверок")
    print("| вид | всего | прошло на всех сетях |")
    print("|---|---|---|")
    for k, v in r["counts"].items():
        print("| %s | %d | %d |" % (k, v["all"], v["passed_on_every_net"]))
    print()
    print("Не прошли обязательные: %s" % (r["failed_binding"] or "нет"))
    print("Не сбылись ожидания: %s" % (r["expectations_not_met"] or "нет"))
    print()
    print("| проверка | вид | по сетям |")
    print("|---|---|---|")
    for s in r["summary"]:
        print("| %s | %s | %s |" % (s["name"], s["kind"], " ".join("да" if o else "нет" for o in s["ok_by_net"])))

    def col(path):
        out = []
        for n in nets:
            x = n
            for p in path:
                x = x[p]
            out.append(x)
        return out

    print()
    print("## П1. Вес и направление")
    P1 = [n["P1"] for n in nets]
    print("- вращений на сеть: %s; функция при вращении, наибольшее расхождение логитов: %s" % (rng_(col(["P1", "rotations"])), rng_(col(["P1", "same_function_max_abs_logit_diff"]))))
    print("- подложенный вес: %s; эффект его обнуления, нат: %s; он самый сильный в своём базисе: %s"
          % (rng_(col(["P1", "planted_weight"])), rng_(col(["P1", "planted_zero_effect_nats"])), " ".join(f(x["planted_is_top_in_own_basis"]) for x in P1)))
    print("- обнуление = правка ранга один в повёрнутом базисе, расхождение: %s; ранг %s, ненулевых элементов %s"
          % (rng_(col(["P1", "rank_one_edit_reproduces_zeroing_max_abs_logit_diff"])), rng_(col(["P1", "rank_of_edit"])), rng_(col(["P1", "nonzeros_of_edit"]))))
    print("- обратное тождество (вес повёрнутой записи = правка ранга один исходной), расхождение: %s; ранг %s, ненулевых %s"
          % (rng_(col(["P1", "zeroing_rotated_weight_equals_rank_one_edit_in_own_basis_max_abs_logit_diff"])), rng_(col(["P1", "rank_of_that_edit"])), rng_(col(["P1", "nonzeros_of_that_edit"]))))
    print("| сеть | отношение «эффект супер-веса / наибольший эффект одиночного веса после вращения»: мин | медиана | макс | наивный прогноз (медиана) | длина удаляемой правки у самого сильного веса повёрнутой записи, доля длины супер-веса: мин | медиана | макс | он в столбце супер-веса, доля вращений | весов с эффектом не меньше супер-веса: мин | медиана | макс |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n in nets:
        x = n["P1"]
        a, b, c = x["ratio_own_max_to_rotated_max"], x["rotated_top_weight"]["edit_length_over_planted"], x["rotated_top_weight"]["weights_with_effect_not_below_planted"]
        print("| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (n["net"], f(a["min"]), f(a["median"]), f(a["max"]),
              f(x["naive_prediction_of_ratio_median_one_over_max_share_squared"]), f(b["min"]), f(b["median"]), f(b["max"]),
              f(x["rotated_top_weight"]["in_planted_column_share"]), f(c["min"]), f(c["median"]), f(c["max"])))
    print("- удаление нейрона: эффект, нат: %s; наибольшее относительное расхождение по вращениям: %s"
          % (rng_(col(["P1", "neuron_ablation_effect_nats"])), rng_(col(["P1", "neuron_ablation_effect_max_rel_diff_over_rotations"]))))
    print("- знаковая перестановка: отношение наибольшего эффекта к исходному − 1: %s; самый сильный вес — образ супер-веса: %s"
          % (rng_([x["signed_permutation"]["max_effect_ratio_to_own"] - 1 for x in P1]), " ".join(f(x["signed_permutation"]["top_weight_is_image_of_planted"]) for x in P1)))
    if "image_weight_effect_ratio_to_planted" in P1[0]["signed_permutation"]:
        print("- знаковая перестановка: эффект образа супер-веса к эффекту супер-веса − 1: %s; набор эффектов всех весов, наибольшее относительное расхождение: %s"
              % (rng_([x["signed_permutation"]["image_weight_effect_ratio_to_planted"] - 1 for x in P1]), rng_([x["signed_permutation"]["sorted_effects_max_rel_diff"] for x in P1])))
    print("- мутант (поворот одной пишущей матрицы), расхождение логитов: %s" % rng_(col(["P1", "mutant_rotate_only_writer_max_abs_logit_diff"])))
    print("- обученная сеть без подложенного веса, наибольший эффект обнуления к медианному: свой базис %s; после вращений медиана %s (мин %s, макс %s)"
          % (rng_([x["trained_no_plant_max_over_median"]["own_basis"] for x in P1]), rng_([x["trained_no_plant_max_over_median"]["rotated_median"] for x in P1]),
             rng_([x["trained_no_plant_max_over_median"]["rotated_min"] for x in P1]), rng_([x["trained_no_plant_max_over_median"]["rotated_max"] for x in P1])))

    print()
    print("## П2, П3. Токен, вход слоя, добавка, препромпт")
    for key, name in (("token_vs_rank_one_max_abs_logit_diff", "замена токена = правка строки вложений"),
                      ("double_occurrence_edit_vs_double_substitution", "токен дважды: правка = замена обоих вхождений"),
                      ("double_occurrence_edit_vs_single_substitution", "токен дважды: правка против замены одного вхождения (мутант)"),
                      ("edit_invisible_on_inputs_without_token_max_diff", "входы без токена"),
                      ("same_rows_computed_in_smaller_batch_max_diff", "те же входы, посчитанные в меньшем пакете (описательно: округление ядра умножения матриц)"),
                      ("layer_identity_same_input_max_diff", "вход слоя = правка весов, тот же вход"),
                      ("layer_identity_other_input_max_diff", "то же, другой вход (доля перекрытия)"),
                      ("overlap_other_input", "перекрытие (h·h′)/|h|² в этой проверке")):
        if key not in nets[0]["P2"]:
            continue
        print("- %s: %s" % (name, rng_(col(["P2", key]))))
    print("- входов проверено: %s; входов без токена: %s" % (rng_(col(["P2", "inputs_checked"])), rng_(col(["P2", "inputs_without_token"]))))
    for key, name in (("steer_at_neuron_input_vs_bias_max_abs_logit_diff", "добавка к входу нейронов = сдвиг порога"),
                      ("steer_in_residual_vs_bias_shift_max_abs_logit_diff", "добавка к потоку = сдвиг порогов читателей"),
                      ("preprompt_token_vs_bias_shift_max_abs_logit_diff", "токен препромпта = сдвиг порогов"),
                      ("with_normalization_formula_max_abs_logit_diff", "с нормировкой потока: расхождение формулы (мутант)"),
                      ("with_normalization_spread_over_inputs_of_neuron_input_shift", "с нормировкой: разброс сдвига входа нейронов по входам")):
        print("- %s: %s" % (name, rng_(col(["P3", key]))))

    print()
    print("## П4. Биты на орбите масштаба")
    ms = nets[0]["P4"]["orbit_points_m"]
    print("| m (масштаб 2^m) | функция бит в бит | громких переворотов (сети) | на вес: входящие | на вес: исходящие | доля входящих весов с модулем ≥ 2 | громких: знак | порядок | мантисса | тихих (меньше 1e-6 ната), доля |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for m in ms:
        g = lambda key: [n["P4"]["by_point"][str(m)][key] for n in nets]
        print("| %d | %s | %s из %s | %s | %s | %s | %s | %s | %s | %s |" % (m, " ".join(f(x) for x in g("function_bitwise_same_as_m0")),
              " / ".join(str(x) for x in g("loud_flips")), rng_(g("flips")), rng_(g("loud_per_weight_incoming_mean")), rng_(g("loud_per_weight_outgoing_mean")),
              rng_(g("share_abs_weight_ge_2_incoming")), " / ".join(str(x) for x in g("loud_sign_bit")), " / ".join(str(x) for x in g("loud_exponent_bits")),
              " / ".join(str(x) for x in g("loud_mantissa_bits")), rng_(g("quiet_share_below_1e-6"))))
    print()
    print("Громкие перевороты по битам, сеть 0 (бит 31 — знак, 30…23 — порядок, 22…0 — мантисса; показаны биты 31…20):")
    for m in ms:
        print("- m = %d: %s" % (m, nets[0]["P4"]["by_point"][str(m)]["loud_by_bit_31_to_0"][:12]))
    print()
    print("| m | знак и мантисса: совпало бит в бит из | порядок: совпало из |")
    print("|---|---|---|")
    for m in ms[1:]:
        g = lambda key: [n["P4"]["covariance_vs_m0"][str(m)][key] for n in nets]
        print("| %d | %s из %s | %s из %s |" % (m, " / ".join(str(x) for x in g("sign_and_mantissa_equal_bitwise")), rng_(g("sign_and_mantissa_flips")),
                                             " / ".join(str(x) for x in g("exponent_equal_bitwise")), rng_(g("exponent_flips"))))
    print("- мутант λ = 3: функция бит в бит та же: %s; расхождение логитов: %s; эффект одного переворота тот же бит в бит: %s"
          % (" ".join(f(x) for x in col(["P4", "mutant_lambda3_function_bitwise_same"])), rng_(col(["P4", "mutant_lambda3_function_max_abs_logit_diff"])),
             " ".join(f(x) for x in col(["P4", "mutant_lambda3_one_flip_effect_equal_bitwise"]))))

    print()
    print("## П5. Матрица Фишера и симметрии")
    for key, name in (("second_order_ratio_min_max", "KL / второй порядок, 20 направлений (мин, макс)"),
                      ("fisher_trace", "след F"), ("fisher_top_eigenvalue", "наибольшее собственное значение"),
                      ("fisher_nullity_1e-10", "нулевых направлений F (порог 1e-10 от наибольшего)"),
                      ("symmetry_generators_rank", "независимых направлений симметрии"),
                      ("expected_symmetry_dim_D2_plus_H_plus_1_plus_D", "ожидаемое число D² + H + 1 + D"),
                      ("null_directions_beyond_listed_symmetries", "нулевых направлений сверх перечисленных симметрий"),
                      ("eval_inputs_times_free_outputs", "входов × свободных выходов (предел ранга F)"),
                      ("max_relative_quadratic_form_on_generators", "форма F на направлениях симметрии (относительная, наибольшая)"),
                      ("mutant_wrong_sign_scale_relative_quadratic_form", "мутант: «масштаб» с неверным знаком"),
                      ("neurons_dead_on_batch", "нейронов, молчащих на всех входах"), ("neurons_always_active_on_batch", "нейронов, активных на всех входах"),
                      ("eigenvalue_log10_span_nonzero", "размах ненулевых собственных значений, порядков"),
                      ("diag_log10_p99_over_p01", "размах диагонали F (99-й к 1-му процентилю), порядков")):
        vals = col(["P5", key])
        if isinstance(vals[0], list):
            print("- %s: %s" % (name, "; ".join("%s и %s" % (f(v[0], 4), f(v[1], 4)) for v in vals)))
        else:
            print("- %s: %s" % (name, rng_(vals) if not isinstance(vals[0], int) else " / ".join(str(v) for v in vals)))
    thr = list(nets[0]["P5"].get("eigenvalues_below_relative_threshold", {}).keys())
    if thr:
        print("| порог (доля наибольшего собственного значения) | " + " | ".join(thr) + " |")
        print("|---|" + "---|" * len(thr))
        print("| собственных значений F ниже порога (сети) | " + " | ".join(" / ".join(str(n["P5"]["eigenvalues_below_relative_threshold"][t_]) for n in nets) for t_ in thr) + " |")
        # добавлено после независимой проверки (07.12.2026): число собственных значений между соседними порогами
        gaps = [[n["P5"]["eigenvalues_below_relative_threshold"][a] - n["P5"]["eigenvalues_below_relative_threshold"][b] for n in nets] for a, b in zip(thr[:-1], thr[1:])]
        print("- собственных значений между соседними порогами (пересчёт: разность соседних клеток; сети): "
              + "; ".join("%s…%s: %s" % (a, b, " / ".join(str(v) for v in gp)) for (a, b), gp in zip(zip(thr[:-1], thr[1:]), gaps))
              + "; наименьшее %d, наибольшее %d" % (min(min(gp) for gp in gaps), max(max(gp) for gp in gaps)))
        print("- число участия (tr F)²/tr F²: %s; доля следа в 10 старших направлениях: %s; в 50 старших: %s"
              % (rng_(col(["P5", "participation_ratio_trace2_over_trace_of_square"])), rng_(col(["P5", "trace_share_top_10"])), rng_(col(["P5", "trace_share_top_50"]))))
    td = [n["P5"]["token_direction"] for n in nets]
    print("- направление «замена токена»: входов %s; форма через веса против формы через поток, относительное расхождение: %s"
          % (rng_([t["inputs"] for t in td]), rng_([t.get("weight_vs_input_logit_shift_max_rel_diff", t.get("weight_vs_input_quadratic_form_max_rel_diff")) for t in td])))
    print("- малый шаг: KL / второй порядок, мин и макс: %s; входов сравнено: %s; пропущено (выход насыщен): %s"
          % ("; ".join(("%s и %s" % (f(t["kl_over_second_order_small_step_min_max"][0], 4), f(t["kl_over_second_order_small_step_min_max"][1], 4))) if t["kl_over_second_order_small_step_min_max"] else "—" for t in td),
             " / ".join(str(t.get("small_step_inputs_compared", "—")) for t in td), " / ".join(str(t.get("small_step_inputs_skipped_saturated", "—")) for t in td)))
    print("- полная замена токена: KL / второй порядок: медиана %s; 1-й процентиль %s; 99-й %s"
          % (rng_([t["kl_over_second_order_full_token_swap"]["median"] for t in td]), rng_([t["kl_over_second_order_full_token_swap"]["p01"] for t in td]),
             rng_([t["kl_over_second_order_full_token_swap"]["p99"] for t in td])))

    print()
    print("## П6. Уровень × преобразование калибровки (наибольшее по сетям, если не сказано иное)")
    print("| величина | перестановка нейронов | вращение потока | масштаб нейронов |")
    print("|---|---|---|---|")
    for key, name in (("function_max_abs_logit_diff", "функция: расхождение логитов"),
                      ("token_effects_max_rel_diff", "эффект замены токена: относительное расхождение"),
                      ("token_effects_max_diff_over_tolerance", "то же: расхождение в долях допуска (1e-7 от эффекта + 1e-12 ната)"),
                      ("document_effects_max_rel_diff", "эффект шага градиента по документу: относительное расхождение (эффект больше 1e-9 ната)"),
                      ("document_effects_max_diff_over_tolerance", "то же: расхождение в долях допуска (1e-7 от эффекта + 1e-12 ната), все документы"),
                      ("document_effects_share_changed_by_1e-3", "то же: доля документов, у которых эффект изменился больше чем на 1e-3"),
                      ("document_effects_median_ratio", "то же: медиана отношения эффектов (диапазон по сетям)"),
                      ("fisher_spectrum_max_rel_diff_top50", "спектр F (50 старших): относительное расхождение"),
                      ("fisher_trace_ratio", "след F: отношение (диапазон по сетям)"),
                      ("abs_step_sorted_diag_max_rel_diff", "набор эффектов абсолютного шага веса (диагональ F)"),
                      ("rel_step_sorted_w2F_max_rel_diff", "набор эффектов относительного шага веса (w²F)")):
        cells = []
        for gname in ("perm", "rot", "scale"):
            vals = [n["P6"]["gauges"][gname].get(key) for n in nets]
            if any(v is None for v in vals):
                cells.append("—")
                continue
            cells.append(rng_(vals) if ("ratio" in key) else rng_([min(vals), max(vals)]))
        print("| %s | %s | %s | %s |" % (name, cells[0], cells[1], cells[2]))
    print("- шаг по документу η = %s; замен токена %s; документов %s; из них сравнивалось (эффект больше 1e-9 ната): %s"
          % (f(nets[0]["P6"]["document_step_eta"]), rng_(col(["P6", "token_substitutions"])), rng_(col(["P6", "documents"])),
             " / ".join(str(n["P6"]["gauges"]["perm"].get("documents_compared", "—")) for n in nets)))

    print()
    print("## П7. Все уровни на одной оси, наты (медиана по сети; диапазон по сетям)")
    names = list(nets[0]["P7"]["levels_nats"].keys())
    print("| уровень | число изменений | 1-й процентиль | медиана | 99-й процентиль | размах 99-й/1-й, порядков | доля меньше 10⁻²  | меньше 10⁻⁴ | меньше 10⁻⁶ | доля больше 1 ната |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for nm in names:
        g = lambda key: [n["P7"]["levels_nats"][nm].get(key) for n in nets]
        print("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (nm, rng_(g("n")), rng_(g("p01")), rng_(g("median")), rng_(g("p99")), rng_(g("log10_p99_over_p01")),
              rng_(g("share_below_1e-2")), rng_(g("share_below_1e-4")), rng_(g("share_below_1e-6")), rng_(g("share_above_1"))))
    print()
    # Добавлено после независимой проверки (07.12.2026): нижний процентиль части уровней лежит ниже порога округления
    # счёта KL, поэтому размах 99-й/1-й у них — граница счёта; рядом — межквартильный размах и число нечисловых выходов.
    FLOOR = 1e-13
    print("Порог округления счёта KL — порядка 1e-15 ната (так записано в скрипте расчёта). Ниже — те же уровни: "
          "число нечисловых выходов (Inf или NaN; в квантили не входят, в долю «больше 1 ната» входят), квартили и "
          "межквартильный размах (пересчёт: log₁₀ отношения 75-го процентиля к 25-му, не ключ json). "
          "Пометка «шум» — 1-й процентиль хотя бы у одной сети ниже %s ната: размах 99-й/1-й у такого уровня упирается в порог счёта." % f(FLOOR))
    print("| уровень | нечисловых выходов (сети) | 25-й процентиль | 75-й процентиль | размах 75-й/25-й, порядков (пересчёт) | 1-й процентиль ниже порога счёта |")
    print("|---|---|---|---|---|---|")
    for nm in names:
        rows = [n["P7"]["levels_nats"][nm] for n in nets]
        iqr = [(math.log10(x["p75"] / x["p25"]) if (x.get("p25") and x.get("p75") and x["p25"] > 0) else None) for x in rows]
        noisy = any((x.get("p01") is None or x["p01"] < FLOOR) for x in rows)
        print("| %s | %s | %s | %s | %s | %s |" % (nm, " / ".join(str(x["n"] - x["finite"]) for x in rows), rng_([x.get("p25") for x in rows]),
                                                 rng_([x.get("p75") for x in rows]), rng_(iqr), "шум" if noisy else "нет"))
    print()
    for key, name in (("natural_step_weights_kept", "весов в строке «шаг в единицах 1/√F»"), ("natural_step_weights_dropped", "весов отброшено (F_kk ≤ 1e-8 медианы)"),
                      ("seed_mean_over_prediction", "сид: среднее / формула s²·tr F/(2P)"), ("seed_mean_z", "сид: расхождение с формулой, стандартных ошибок"),
                      ("seed_mean_over_weight_abs_mean", "сид: среднее / средний эффект абсолютного шага веса"),
                      ("mutant_block_noise_mean_over_prediction", "мутант (шум в блоке U): среднее / формула"), ("mutant_block_noise_z", "мутант: стандартных ошибок"),
                      ("small_noise_mean_over_prediction", "шум длины 1e-4: среднее / формула"), ("small_noise_z", "шум длины 1e-4: стандартных ошибок"),
                      ("small_noise_relative_sd", "шум длины 1e-4: стандартное отклонение эффекта к среднему"),
                      ("mutant_small_block_noise_mean_over_prediction", "мутант (шум длины 1e-4 в блоке U): среднее / формула"),
                      ("mutant_small_block_noise_z", "мутант: стандартных ошибок")):
        if key not in nets[0]["P7"]:
            continue
        vals = col(["P7", key])
        print("- %s: %s" % (name, " / ".join(str(v) for v in vals) if isinstance(vals[0], int) else rng_(vals)))
    if "document_direction_median_over_seed_median" in nets[0]["P7"]:
        print("- шаг длины 0,01 вдоль градиента документа, медиана эффекта к медиане сида той же длины: выученный документ %s; документ с новой меткой %s; пропущено с нулевым градиентом: %s и %s"
              % (rng_([n["P7"]["document_direction_median_over_seed_median"]["trained"] for n in nets]), rng_([n["P7"]["document_direction_median_over_seed_median"]["new_label"] for n in nets]),
                 " / ".join(str(n["P7"]["document_direction_skipped_zero_gradient"]["trained"]) for n in nets), " / ".join(str(n["P7"]["document_direction_skipped_zero_gradient"]["new_label"]) for n in nets)))
    print("- размах 99-й/1-й, порядков: абсолютный шаг %s; относительный %s; в единицах 1/√F %s; сид %s" % tuple(
        rng_([n["P7"]["spread_log10_p99_over_p01"][k] for n in nets]) for k in ("abs", "relative", "natural", "seed")))
    print()
    print("Пересчёт по строкам таблицы (не ключ json): сколько заданий n нужно оценщику, чтобы медианное изменение уровня дало 1 нат свидетельства, n = 1/медиана:")
    for nm in names:
        med = [n["P7"]["levels_nats"][nm].get("median") for n in nets]
        print("- %s: %s" % (nm, rng_([(1.0 / m if (m is not None and m > 0) else None) for m in med])))

    # адрес изменения в битах — из размеров игрушки; «окупается» = наты свидетельства не меньше натов адреса
    S = r["sizes"]
    Pn = nets[0]["params"]
    addr = (("бит (все 32 бита всех весов)", "номер веса и номер бита: log₂(P·32)", math.log2(Pn * 32)),
            ("вес: абсолютный шаг 0,01", "номер веса: log₂ P (амплитуда не кодируется)", math.log2(Pn)),
            ("вес: обнуление", "номер веса: log₂ P", math.log2(Pn)),
            ("токен: замена в одной позиции (эффект на этом входе)", "позиция и новый токен: log₂(T·(V−1))", math.log2(S["T"] * (S["V"] - 1))),
            ("токен препромпта: общая первая позиция (средний эффект по входам)", "новый токен: log₂(V−1)", math.log2(S["V"] - 1)),
            ("документ с новой меткой: один шаг градиента, η = 0,05", "номер документа в корпусе: log₂ n_train", math.log2(S["n_train"])),
            ("сид: плотный шум длины 0,01", "номер сида: 32 бита (условно)", 32.0))
    print()
    print("Пересчёт по строкам таблицы и размерам игрушки (не ключ json): адрес изменения в битах и число заданий n, при котором "
          "наты свидетельства медианного изменения сравниваются с натами адреса, n = адрес·ln 2 / медиана:")
    print("| уровень | адрес | бит | нат | n |")
    print("|---|---|---|---|---|")
    for nm, what, bits in addr:
        if nm not in nets[0]["P7"]["levels_nats"]:
            continue
        med = [n["P7"]["levels_nats"][nm].get("median") for n in nets]
        print("| %s | %s | %s | %s | %s |" % (nm, what, f(bits), f(bits * math.log(2)),
                                           rng_([(bits * math.log(2) / m if (m is not None and m > 0) else None) for m in med])))

    print()
    print("## П8. Естественный шаг и оценщик")
    print("| c | медиана отношения z/(c/2) | доля весов в ±5 % | мин | макс |")
    print("|---|---|---|---|---|")
    for c in nets[0]["P8"]["by_c"].keys():
        g = [n["P8"]["by_c"][c] for n in nets]
        print("| %s | %s | %s | %s | %s |" % (c.replace(".", ","), rng_([x["ratio_z_over_half_c"]["median"] for x in g], 4), rng_([x["share_within_5pct"] for x in g]),
                                        rng_([x["min"] for x in g]), rng_([x["max"] for x in g])))
    print("- весов: %s; мутант (чужая F_kk): доля в ±5 %%: %s" % (rng_(col(["P8", "weights"])), rng_(col(["P8", "mutant_shuffled_F_share_within_5pct"]))))
    if "local_step" in nets[0]["P8"]:
        ls = [n["P8"]["local_step"] for n in nets]
        print("- локальный шаг (логиты меняются не больше чем на 1e-3): весов сравнено %s, пропущено (ниже округления) %s; отношение z/(½·δ·√F): мин %s, медиана %s, макс %s; доля в ±2 %%: %s; мутант (чужая F_kk), доля в ±2 %%: %s"
              % (" / ".join(str(x["weights_compared"]) for x in ls), " / ".join(str(x["weights_skipped_below_rounding"]) for x in ls), rng_([x["min"] for x in ls], 4),
                 rng_([x["ratio_z_over_half_delta_sqrtF"]["median"] for x in ls], 4), rng_([x["max"] for x in ls], 4), rng_([x["share_within_2pct"] for x in ls]),
                 rng_([x["mutant_shuffled_F_share_within_2pct"] for x in ls])))
    mc = [n["P8"]["monte_carlo"] for n in nets]
    print("- моделирование оценщика (n = %s, повторов %s, c = %s): z точный %s; z моделирования %s; формула (c/2)·√n = %s"
          % (rng_([x["n_tasks"] for x in mc]), rng_([x["mc"] for x in mc]), rng_([x["c"] for x in mc]), "; ".join(f(x["z_exact_sqrt_n_times_z1"]) for x in mc),
             "; ".join(f(x["z_monte_carlo"]) for x in mc), rng_([x["z_formula_half_c_sqrt_n"] for x in mc])))
    print("| заданий у оценщика | медиана числа различимых ступеней веса | то же в битах (log₂) | доля весов меньше одной ступени |")
    print("|---|---|---|---|")
    for n_ in nets[0]["P8"]["resolved_levels_by_n_tasks"].keys():
        g = [n["P8"]["resolved_levels_by_n_tasks"][n_] for n in nets]
        print("| %s | %s | %s | %s |" % (n_, rng_([x["levels_per_weight"]["median"] for x in g]), rng_([x["log2_levels_median_bits"] for x in g]),
                                    rng_([x["share_of_weights_below_one_level"] for x in g])))

    print()
    print("## П9, П10. Ранг шага и доля вдоль симметрий")
    for key, name in (("rank_one_document", "ранг градиента одного документа"), ("rank_batch_of_3", "ранг градиента трёх документов"),
                      ("rank_seed", "ранг плотного шума"), ("min_dims", "наименьшая сторона матрицы")):
        print("- %s: %s" % (name, "; ".join(json.dumps(n["P9"][key], ensure_ascii=False) for n in nets[:1]) + ("" if all(n["P9"][key] == nets[0]["P9"][key] for n in nets) else " (сети различаются)")))
    for key, name in (("one_document_gradient_rows_of_absent_tokens_max_abs", "градиент документа по строкам отсутствующих токенов"),
                      ("documents_without_token_0", "документов без токена 0"),
                      ("gradient_of_those_documents_on_row_of_token_0_max_abs", "их градиент по строке токена 0"),
                      ("gradient_of_those_documents_on_other_rows_max_abs", "их градиент по остальным строкам (наибольший модуль)")):
        vals = col(["P9", key])
        print("- %s: %s" % (name, " / ".join(str(v) for v in vals) if isinstance(vals[0], int) else rng_(vals)))
    for key, name in (("gradient_share_along_symmetries_max", "градиент документа: доля квадрата длины вдоль симметрий, наибольшая (первый счёт)"),
                      ("new_label_gradient_share_along_symmetries_max", "градиент документа с новой меткой: доля квадрата длины вдоль симметрий, наибольшая"),
                      ("trained_gradient_share_along_symmetries_max", "градиент выученного документа: та же доля, наибольшая"),
                      ("trained_sqrt_share_max", "выученные документы: корень из доли, наибольший"),
                      ("trained_normalization_residual_max", "выученные документы: остаток нормировки softmax, наибольший"),
                      ("trained_sqrt_share_over_bound_max", "выученные документы: корень из доли / (10 остатков + 1e-9), наибольшее"),
                      ("seed_share_along_symmetries_mean", "сид: средняя доля вдоль симметрий"), ("symmetry_rank_over_params", "число направлений симметрии / P"),
                      ("single_weight_share_mean", "одиночный вес: средняя доля")):
        if key in nets[0]["P10"]:
            print("- %s: %s" % (name, rng_(col(["P10", key]))))
    print("| блок весов | одиночный вес, доля шага вдоль симметрий: медиана | 1-й процентиль | 99-й процентиль |")
    print("|---|---|---|---|")
    for k in nets[0]["P10"]["single_weight_share_along_symmetries"].keys():
        g = [n["P10"]["single_weight_share_along_symmetries"][k] for n in nets]
        print("| %s | %s | %s | %s |" % (k, rng_([x["median"] for x in g]), rng_([x["p01"] for x in g]), rng_([x["p99"] for x in g])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
