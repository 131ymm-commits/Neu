# ONION-01: три образа. libs - Python и библиотеки (в нём живёт общее тело и судят его); orig - то же плюс восемь исходных программ; cover - то же плюс счёт покрытия.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS libs
COPY requirements.txt /requirements.txt
RUN pip install -q --no-cache-dir --root-user-action=ignore -r /requirements.txt
COPY inside /opt/bench

FROM libs AS orig
COPY src /src
# Файлы VERSION (без расширения) и MANIFEST.in шаг скачивания не сохранил: без первых не работает setup.py, без вторых VERSION не попадает в пакет.
# Номер версии нигде не проверяется, поэтому ставится 0, и до установки, и после неё.
RUN for f in yamale/yamale/VERSION rst-lint/restructuredtext_lint/VERSION; do test -f "/src/$f" || printf '0\n' > "/src/$f"; done
RUN pip install -q --no-cache-dir --no-deps --root-user-action=ignore /src/cfn-flip /src/remarshal /src/yamale /src/jtbl /src/ydiff /src/rst-lint \
 && S=$(python3 -c "import site; print(site.getsitepackages()[0])") \
 && for f in yamale restructuredtext_lint; do test -f "$S/$f/VERSION" || printf '0\n' > "$S/$f/VERSION"; done \
 && cp /src/shyaml/shyaml.py "$S/shyaml.py" && cp -r /src/csvtomd/csvtomd "$S/csvtomd" \
 && test "$(grep -c "open(filename, 'rU')" "$S/csvtomd/csvtomd.py")" = 1 && sed -i "s/open(filename, 'rU')/open(filename, 'r')/" "$S/csvtomd/csvtomd.py" \
 && printf '#!/usr/local/bin/python3\nimport sys\nfrom shyaml import entrypoint\nsys.argv[0] = "shyaml"\nentrypoint()\n' > /usr/local/bin/shyaml \
 && printf '#!/usr/local/bin/python3\nimport sys\nfrom csvtomd.csvtomd import main\nsys.argv[0] = "csvtomd"\nmain()\n' > /usr/local/bin/csvtomd \
 && chmod 755 /usr/local/bin/shyaml /usr/local/bin/csvtomd && rm -rf /src

FROM orig AS cover
RUN pip install -q --no-cache-dir --root-user-action=ignore coverage==7.18.0
