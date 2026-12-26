"""Счётчик трат. Перед вызовом резервирует худшую цену этого вызова; если она не влезает в предел - вызова не будет (урок LINUX-02: предел 10, потрачено 10,90).
Обрыв связи после отправки: был ли счёт выставлен, неизвестно, поэтому записывается худшая цена."""
import json, os, threading, time

# Доллары за миллион токенов; https://platform.claude.com/docs/en/about-claude/pricing, сверено 25.12.2026.
PRICE = {
    'claude-haiku-5-5': {'вход': 0.10, 'запись': 0.125, 'чтение': 0.01, 'выход': 0.50, 'порог': 100_000, 'сверх': 5.0},   # запрос длиннее 100 тыс. токенов - впятеро дороже
    'claude-sonnet-5-6': {'вход': 2.00, 'запись': 2.50, 'чтение': 0.10, 'выход': 10.0, 'порог': None, 'сверх': 1.0},
}
FIELDS = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')


def cost(model, u):
    p = PRICE[model]; i, w, r, o = (int(u.get(k) or 0) for k in FIELDS)
    k = p['сверх'] if p['порог'] and i + w + r > p['порог'] else 1.0
    return k * (i * p['вход'] + w * p['запись'] + r * p['чтение'] + o * p['выход']) / 1e6


def worst(model, tokens_in, max_tokens):
    """Верхняя граница цены вызова: весь вход - запись в кеш, весь выход - до предела."""
    return cost(model, {'cache_creation_input_tokens': tokens_in, 'output_tokens': max_tokens})


class Broke(Exception): pass


class Purse:
    def __init__(self, limit, path=None):
        self.limit, self.path, self.spent, self.held, self.rows, self.lock, self.quiet = float(limit), path, 0.0, 0.0, [], threading.Lock(), 0.0

    def trouble(self, seconds):
        """Обрыв с неизвестной платой: ждёт весь стенд, иначе каждый поток заплатит за тот же перебой."""
        with self.lock: self.quiet = max(self.quiet, time.monotonic() + seconds)

    def calm(self, sleep):
        wait = self.quiet - time.monotonic()
        if wait > 0: sleep(wait)

    def hold(self, amount, who=''):
        with self.lock:
            if self.spent + self.held + amount > self.limit:
                raise Broke(f'предел {self.limit:.2f}: потрачено {self.spent:.4f}, в полёте {self.held:.4f}, следующий вызов до {amount:.4f} ({who})')
            self.held += amount

    def settle(self, amount, actual, who, kind, usage=None):
        with self.lock:
            self.held -= amount; self.spent += actual
            self.rows.append({'t': round(time.time(), 1), 'кто': who, 'вид': kind, 'цена': round(actual, 10), 'резерв': round(amount, 10), 'usage': usage})
            if self.path:
                tmp = self.path + '.tmp'
                with open(tmp, 'w') as f: json.dump({'предел': self.limit, 'потрачено': round(self.spent, 6), 'вызовов': len(self.rows), 'строки': self.rows}, f, ensure_ascii=False)
                os.replace(tmp, self.path)
