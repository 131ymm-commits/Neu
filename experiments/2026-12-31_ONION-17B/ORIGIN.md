# Чужое в этой папке и в `gha_out/onion17b_*`

Программы, которые пишут модели, могут содержать части исходников uutils: в ветви с пакетами они лежат рядом, и брать из них разрешено. Переваренные куски сделаны из них же. Лицензия uutils требует хранить этот текст рядом:

```
Copyright (c) uutils developers

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

Таблицы случаев взяты из проверок GNU coreutils 9.7 (GPL 3 и новее). В репозитории их нет: стенд собирает их сам из исходников GNU ([`judge/tables.sh`](judge/tables.sh)). В записях разговоров встречаются выдержки — примеры, показанные модели, и куски руководства GNU.
