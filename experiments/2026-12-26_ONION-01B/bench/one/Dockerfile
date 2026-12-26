# ONION-01B: образ второй ветви. Поверх onion01:orig: команды четырёх программ YAML запускают те же исходные программы с едиными правилами чтения и записи YAML.
# Подменяющий модуль лежит скомпилированным, без исходника: модель не должна найти в образе готовый общий орган.
FROM onion01:orig
COPY _one.py /tmp/_one.py
RUN S=$(python3 -c "import site; print(site.getsitepackages()[0])") && python3 -c "import py_compile, sys; py_compile.compile('/tmp/_one.py', cfile=sys.argv[1] + '/_one.pyc', dfile='_one', doraise=True, optimize=2)" "$S" && rm /tmp/_one.py \
 && for p in shyaml cfn-flip remarshal yamale; do printf '#!/usr/local/bin/python3\nimport sys, _one\nsys.exit(_one.run("%s"))\n' "$p" > "/usr/local/bin/$p" && chmod 755 "/usr/local/bin/$p"; done
