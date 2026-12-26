/* ONION-00: разбор DEX и отпечатки методов. Вызов: dexhash <выход-префикс> <файл.dex> [<файл.dex> ...]
 * Пишет <префикс>.bin — по записи на метод с кодом: u32 класс (номер строки в .cls), u32 размер кода в 16-битных единицах,
 * u64 отпечаток A (строгий: все имена полностью), u64 отпечаток B (без имён: имена остаются только у классов платформы Android/Java),
 * u64 отпечаток полного имени M (класс, имя метода, типы параметров и результата; код метода в него не входит);
 * <префикс>.cls — дескриптор класса на строку. На stdout — по строке на файл: файл, классов, методов с кодом, единиц кода.
 * Режим поиска имён: dexhash --find <файл с отпечатками B, по одному hex на строку> <файл.dex> ... печатает hex<TAB>класс->метод<TAB>единиц.
 * В отпечаток входят: опкод, регистры, литералы, смещения переходов, содержимое строк, имена по уровню A или B.
 * Не входят: отладочные сведения, номера строк, таблица обработчиков исключений.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
static const u8 *D; static size_t DN;
static void die(const char *m, const char *f) { fprintf(stderr, "dexhash: %s: %s\n", m, f ? f : ""); exit(2); }
static u16 r16(size_t o) { if (o + 2 > DN) die("выход за файл (u16)", NULL); return (u16)(D[o] | D[o + 1] << 8); }
static u32 r32(size_t o) { if (o + 4 > DN) die("выход за файл (u32)", NULL); return (u32)D[o] | (u32)D[o + 1] << 8 | (u32)D[o + 2] << 16 | (u32)D[o + 3] << 24; }
static u32 uleb(size_t *o) { u32 r = 0; int s = 0; for (;;) { if (*o >= DN) die("выход за файл (uleb)", NULL); u8 b = D[(*o)++]; r |= (u32)(b & 0x7f) << s; if (!(b & 0x80)) break; s += 7; if (s > 28 + 7) die("uleb длиннее 5 байт", NULL); } return r; }
static u64 mix(u64 h, u64 v) { h ^= v + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2); h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 27; h *= 0x94d049bb133111ebULL; h ^= h >> 31; return h; }
static u64 hstr(const char *s, u64 h) { for (; *s; s++) { h ^= (u8)*s; h *= 0x100000001b3ULL; } return mix(h, 0x51ed); }
#define SEED 0xcbf29ce484222325ULL

/* длина инструкции в единицах и вид ссылки: 0 нет, s строка, t тип, f поле, m метод, p прототип, c точка вызова, h дескриптор метода */
static const u8 LEN[256] = {
 /*00*/1,1,2,3,1,2,3,1,2,3,1,1,1,1,1,1, /*10*/1,1,1,2,3,2,2,3,5,2,2,3,2,1,1,2, /*20*/2,1,2,2,3,3,3,1,1,2,3,3,3,2,2,2,
 /*30*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,1,1, /*40*/1,1,1,1,2,2,2,2,2,2,2,2,2,2,2,2, /*50*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
 /*60*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3, /*70*/3,3,3,1,3,3,3,3,3,1,1,1,1,1,1,1, /*80*/1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
 /*90*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2, /*a0*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2, /*b0*/1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
 /*c0*/1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1, /*d0*/2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2, /*e0*/2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,
 /*f0*/1,1,1,1,1,1,1,1,1,1,4,4,3,3,2,2 };
static char kind(int op) {
  if (op == 0x1a || op == 0x1b) return 's';
  if (op == 0x1c || op == 0x1f || op == 0x20 || op == 0x22 || op == 0x23 || op == 0x24 || op == 0x25) return 't';
  if (op >= 0x52 && op <= 0x6d) return 'f';
  if ((op >= 0x6e && op <= 0x72) || (op >= 0x74 && op <= 0x78) || op == 0xfa || op == 0xfb) return 'm';
  if (op == 0xfc || op == 0xfd) return 'c';
  if (op == 0xfe) return 'h';
  if (op == 0xff) return 'p';
  return 0;
}
static int starts(const char *s, const char *p) { return strncmp(s, p, strlen(p)) == 0; }
/* классы платформы: их имена обфускатор не меняет; поддерживающие библиотеки (android.support, javax.inject) едут внутри приложения */
static int platform(const char *d) {
  while (*d == '[') d++;
  if (*d != 'L') return 1; /* примитив */
  if (starts(d, "Landroid/support/") || starts(d, "Landroid/arch/") || starts(d, "Ljavax/inject/") || starts(d, "Ljavax/annotation/")) return 0;
  return starts(d, "Landroid/") || starts(d, "Ljava/") || starts(d, "Ljavax/") || starts(d, "Ldalvik/") || starts(d, "Lorg/json/")
      || starts(d, "Lorg/w3c/dom/") || starts(d, "Lorg/xml/sax/") || starts(d, "Lorg/xmlpull/") || starts(d, "Lorg/apache/http/") || starts(d, "Lsun/misc/");
}
static u32 nstr, ostr, ntyp, otyp, npro, opro, nfld, ofld, nmth, omth, ncls, ocls;
static const char *str(u32 i) { if (i >= nstr) die("номер строки вне таблицы", NULL); size_t o = r32(ostr + 4 * (size_t)i); uleb(&o); if (memchr(D + o, 0, DN - o) == NULL) die("строка без конца", NULL); return (const char *)(D + o); }
static const char *typ(u32 i) { if (i >= ntyp) die("номер типа вне таблицы", NULL); return str(r32(otyp + 4 * (size_t)i)); }
/* отпечатки ссылок считаются один раз на файл */
static u64 *TA, *TB, *SA, *PA, *PB, *FA, *FB, *MA, *MB;
static u64 tb(const char *d) { u64 h = SEED; if (platform(d)) return hstr(d, h); while (*d == '[') { h = mix(h, '['); d++; } return mix(h, 'L'); }
static void *xcalloc(size_t n, size_t s) { void *p = calloc(n ? n : 1, s); if (!p) die("нет памяти", NULL); return p; }
static void tables(void) {
  TA = xcalloc(ntyp, 8); TB = xcalloc(ntyp, 8); SA = xcalloc(nstr, 8); PA = xcalloc(npro, 8); PB = xcalloc(npro, 8);
  FA = xcalloc(nfld, 8); FB = xcalloc(nfld, 8); MA = xcalloc(nmth, 8); MB = xcalloc(nmth, 8);
  for (u32 i = 0; i < nstr; i++) SA[i] = hstr(str(i), SEED);
  for (u32 i = 0; i < ntyp; i++) { const char *d = typ(i); TA[i] = hstr(d, SEED); TB[i] = tb(d); }
  for (u32 i = 0; i < npro; i++) {
    size_t o = opro + 12 * (size_t)i; u32 rt = r32(o + 4), po = r32(o + 8); if (rt >= ntyp) die("прототип", NULL);
    u64 a = mix(SEED, TA[rt]), b = mix(SEED, TB[rt]);
    if (po) { u32 n = r32(po); for (u32 k = 0; k < n; k++) { u32 t = r16(po + 4 + 2 * (size_t)k); if (t >= ntyp) die("параметр", NULL); a = mix(a, TA[t]); b = mix(b, TB[t]); } }
    PA[i] = a; PB[i] = b;
  }
  for (u32 i = 0; i < nfld; i++) { size_t o = ofld + 8 * (size_t)i; u32 c = r16(o), t = r16(o + 2), n = r32(o + 4); if (c >= ntyp || t >= ntyp || n >= nstr) die("поле", NULL);
    FA[i] = mix(mix(mix(SEED, TA[c]), TA[t]), SA[n]); FB[i] = mix(mix(mix(SEED, TB[c]), TB[t]), platform(typ(c)) ? SA[n] : 7); }
  for (u32 i = 0; i < nmth; i++) { size_t o = omth + 8 * (size_t)i; u32 c = r16(o), p = r16(o + 2), n = r32(o + 4); if (c >= ntyp || p >= npro || n >= nstr) die("метод", NULL);
    MA[i] = mix(mix(mix(SEED, TA[c]), PA[p]), SA[n]); MB[i] = mix(mix(mix(SEED, TB[c]), PB[p]), platform(typ(c)) ? SA[n] : 7); }
}
static void freetables(void) { free(TA); free(TB); free(SA); free(PA); free(PB); free(FA); free(FB); free(MA); free(MB); }
static void code(size_t off, u32 *units, u64 *ha, u64 *hb) {
  u32 n = r32(off + 12); size_t b = off + 16; if (b + 2 * (size_t)n > DN) die("код вне файла", NULL);
  u64 a = mix(SEED, r16(off)), c = a; a = mix(a, r16(off + 2)); c = mix(c, r16(off + 2));
  u32 i = 0;
  while (i < n) {
    u16 w = r16(b + 2 * (size_t)i); int op = w & 0xff; u32 len;
    if (op == 0 && (w >> 8) >= 1 && (w >> 8) <= 3) { /* таблицы переключателей и массивов */
      u32 sz = r16(b + 2 * (size_t)(i + 1));
      if ((w >> 8) == 1) len = sz * 2 + 4; else if ((w >> 8) == 2) len = sz * 4 + 2; else len = (u32)(((u64)sz * r32(b + 2 * (size_t)(i + 2)) + 1) / 2 + 4);
      if ((u64)i + len > n) die("таблица вне кода", NULL);
      for (u32 k = 0; k < len; k++) { u16 v = r16(b + 2 * (size_t)(i + k)); a = mix(a, v); c = mix(c, v); }
      i += len; continue;
    }
    len = LEN[op]; if ((u64)i + len > n) die("инструкция вне кода", NULL);
    char k = kind(op); a = mix(a, w); c = mix(c, w);
    if (!k) { for (u32 j = 1; j < len; j++) { u16 v = r16(b + 2 * (size_t)(i + j)); a = mix(a, v); c = mix(c, v); } }
    else {
      u32 ix = r16(b + 2 * (size_t)(i + 1)); u32 from = 2;
      if (op == 0x1b) { ix = r32(b + 2 * (size_t)(i + 1)); from = 3; }
      u64 ra = 0, rb = 0;
      if (k == 's') { if (ix >= nstr) die("ссылка на строку", NULL); ra = rb = SA[ix]; }
      else if (k == 't') { if (ix >= ntyp) die("ссылка на тип", NULL); ra = TA[ix]; rb = TB[ix]; }
      else if (k == 'f') { if (ix >= nfld) die("ссылка на поле", NULL); ra = FA[ix]; rb = FB[ix]; }
      else if (k == 'm') { if (ix >= nmth) die("ссылка на метод", NULL); ra = MA[ix]; rb = MB[ix]; }
      else if (k == 'p') { if (ix >= npro) die("ссылка на прототип", NULL); ra = PA[ix]; rb = PB[ix]; }
      else { ra = rb = 11; } /* точки вызова и дескрипторы методов: номер не сравним между файлами */
      a = mix(a, ra); c = mix(c, rb);
      for (u32 j = from; j < len; j++) { u16 v = r16(b + 2 * (size_t)(i + j));
        if ((op == 0xfa || op == 0xfb) && j == len - 1) { if (v >= npro) die("ссылка на прототип", NULL); a = mix(a, PA[v]); c = mix(c, PB[v]); }
        else { a = mix(a, v); c = mix(c, v); } }
    }
    i += len;
  }
  *units = n; *ha = a; *hb = c;
}
static u64 *want; static size_t nwant;
static int cmp64(const void *x, const void *y) { u64 a = *(const u64 *)x, b = *(const u64 *)y; return a < b ? -1 : a > b; }
int main(int argc, char **argv) {
  if (argc < 3) die("вызов: dexhash <префикс> <dex>... | --find <отпечатки> <dex>...", NULL);
  int find = strcmp(argv[1], "--find") == 0, first = find ? 3 : 2;
  FILE *fb = NULL, *fc = NULL; u32 cbase = 0;
  if (find) { FILE *f = fopen(argv[2], "r"); if (!f) die("нет файла", argv[2]); size_t cap = 1024; want = malloc(cap * 8); unsigned long long v; while (fscanf(f, "%llx", &v) == 1) { if (nwant == cap) want = realloc(want, (cap *= 2) * 8); want[nwant++] = v; } fclose(f); qsort(want, nwant, 8, cmp64); }
  else { char p[4096]; snprintf(p, sizeof p, "%s.bin", argv[1]); fb = fopen(p, "wb"); snprintf(p, sizeof p, "%s.cls", argv[1]); fc = fopen(p, "wb"); if (!fb || !fc) die("не пишется", argv[1]); }
  for (int q = first; q < argc; q++) {
    FILE *f = fopen(argv[q], "rb"); if (!f) die("нет файла", argv[q]);
    fseek(f, 0, SEEK_END); long sz = ftell(f); rewind(f); u8 *buf = malloc((size_t)sz + 1); if (!buf || fread(buf, 1, (size_t)sz, f) != (size_t)sz) die("не читается", argv[q]); fclose(f);
    D = buf; DN = (size_t)sz;
    if (DN < 0x70 || memcmp(D, "dex\n", 4) != 0) die("не DEX", argv[q]);
    if (r32(40) != 0x12345678) die("порядок байт", argv[q]);
    nstr = r32(56); ostr = r32(60); ntyp = r32(64); otyp = r32(68); npro = r32(72); opro = r32(76); nfld = r32(80); ofld = r32(84); nmth = r32(88); omth = r32(92); ncls = r32(96); ocls = r32(100);
    tables();
    u64 methods = 0, total = 0;
    for (u32 i = 0; i < ncls; i++) {
      size_t o = ocls + 32 * (size_t)i; const char *cn = typ(r32(o)); size_t p = r32(o + 24);
      if (fc) fprintf(fc, "%s\n", cn);
      if (!p) continue;
      u32 sf = uleb(&p), inf = uleb(&p), dm = uleb(&p), vm = uleb(&p);
      for (u32 k = 0; k < sf + inf; k++) { uleb(&p); uleb(&p); }
      for (int part = 0; part < 2; part++) { u32 m = 0, cnt = part ? vm : dm;
        for (u32 k = 0; k < cnt; k++) { m += uleb(&p); uleb(&p); u32 co = uleb(&p); if (!co) continue;
          u32 un; u64 ha, hb; code(co, &un, &ha, &hb); methods++; total += un; if (m >= nmth) die("метод", NULL);
          if (find) { if (bsearch(&hb, want, nwant, 8, cmp64)) { printf("%016llx\t%s->%s\t%u\n", (unsigned long long)hb, cn, str(r32(omth + 8 * (size_t)m + 4)), un); } }
          else { u32 rec[2] = { cbase + i, un }; u64 r2[3] = { ha, hb, MA[m] }; fwrite(rec, 4, 2, fb); fwrite(r2, 8, 3, fb); }
        } }
    }
    if (!find) printf("%s\t%u\t%llu\t%llu\n", argv[q], ncls, (unsigned long long)methods, (unsigned long long)total);
    cbase += ncls; freetables(); free(buf);
  }
  if (fb) { if (fclose(fb) || fclose(fc)) die("ошибка записи", argv[1]); }
  return 0;
}
