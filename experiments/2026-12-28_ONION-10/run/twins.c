// twins.c: режет участок файла на куски по содержимому и печатает «начало длина хеш хеш». Граница там, где катящийся хеш последних 64 байт попал в нули, поэтому одинаковые данные режутся одинаково, где бы ни лежали.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
int main(int n, char **v) {
    FILE *f = fopen(v[1], "rb"); uint64_t from = strtoull(v[2], 0, 10), size = strtoull(v[3], 0, 10), gear[256], x = 1;
    unsigned char *d = malloc(size); if (n != 4 || !f || !d || fseek(f, from, SEEK_SET) || fread(d, 1, size, f) != size) return 1;
    for (int i = 0; i < 256; i++) { uint64_t z = (x += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; gear[i] = z ^ (z >> 31); }
    for (uint64_t a = 0, i = 0, h = 0, p = 14695981039346656037ULL, q = 1469598103934665603ULL; i < size; i++) {
        h = (h << 1) + gear[d[i]]; p = (p ^ d[i]) * 1099511628211ULL; q = (q + d[i] + 1) * 6364136223846793005ULL; uint64_t len = i + 1 - a;
        if ((len >= 256 && !(h >> 55)) || len == 16384 || i + 1 == size) { printf("%llu %llu %llx %llx\n", (unsigned long long)a, (unsigned long long)len, (unsigned long long)p, (unsigned long long)q); a = i + 1; p = 14695981039346656037ULL; q = 1469598103934665603ULL; }
    }
    return 0;
}
