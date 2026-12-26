#!/usr/bin/env python3
"""Testy wspólnych zabezpieczeń parserów rozmów: wybór folderu i maskowanie sekretów.

Te same funkcje siedzą w pięciu skryptach (skille są kopiowane osobno, więc nie mają
wspólnego modułu). Test sprawdza każdy z nich i pilnuje, żeby kopie się nie rozjechały.

Uruchomienie: python3 test_parsery_sesji.py
"""

import contextlib
import datetime
import importlib.util
import inspect
import io
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

SKILLS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SZABLONY = os.path.join(SKILLS, 'plugin-zespolowy', 'templates', 'skills')
PARSERY = [
    os.path.join(SKILLS, 'memory-update', 'scripts', 'parse_sessions.py'),
    os.path.join(SKILLS, 'reflect', 'scripts', 'parse_sessions.py'),
    os.path.join(SKILLS, 'skill-scout', 'scripts', 'parse_intents.py'),
    os.path.join(SZABLONY, 'kontekst-firmowy', 'scripts', 'parse_sessions.py'),
    os.path.join(SZABLONY, 'kontekst-sygnaly', 'scripts', 'parse_sessions.py'),
]


def wczytaj(path):
    spec = importlib.util.spec_from_file_location('parser_sesji', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULY = {os.path.relpath(p, SKILLS): wczytaj(p) for p in PARSERY}


def nazwa_katalogu(path):
    return re.sub(r'[^A-Za-z0-9]', '-', path)


class WyborFolderu(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.realpath(tmp.name)
        self.vault = os.path.join(self.home, 'vault')
        env = {'HOME': self.home, 'USERPROFILE': self.home, 'MEMORY_UPDATE_WORKSPACE': self.vault,
               'SKILL_SCOUT_WORKSPACE': self.vault}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def sesja(self, cwd, nazwa, z_cwd=True, tekst='zwykła wiadomość usera'):
        folder = os.path.join(self.home, '.claude', 'projects', nazwa_katalogu(cwd))
        os.makedirs(folder, exist_ok=True)
        wpis = {'type': 'user', 'userType': 'external', 'message': {'content': tekst}}
        if z_cwd:
            wpis['cwd'] = cwd
        with open(os.path.join(folder, nazwa + '.jsonl'), 'w', encoding='utf-8') as f:
            f.write(json.dumps({'type': 'summary'}) + '\n' + json.dumps(wpis) + '\n')

    def test_tylko_ten_sam_folder_i_podfoldery(self):
        self.sesja(self.vault, 'glowna')
        self.sesja(os.path.join(self.vault, 'Zadania'), 'podfolder')
        self.sesja(self.vault + '-klient', 'obca')
        self.sesja(self.vault + ' klient', 'obca-spacja')
        self.sesja(self.vault, 'bez-cwd', z_cwd=False)
        dawno = datetime.datetime.now() - datetime.timedelta(days=1)
        for nazwa, m in MODULY.items():
            with self.subTest(nazwa):
                pliki = m.get_session_files(m.get_sessions_dirs(), dawno, m.get_workspace())
                self.assertEqual({os.path.basename(p) for _, p in pliki},
                                 {'glowna.jsonl', 'podfolder.jsonl'})

    def test_caly_przebieg_maskuje_i_pomija_obce(self):
        self.sesja(self.vault, 'glowna', tekst='wdróż to, API_KEY=abcdef123456 i sprawdź wynik')
        self.sesja(self.vault + '-klient', 'obca', tekst='tajna sprawa klienta numer jeden')
        for nazwa, m in MODULY.items():
            with self.subTest(nazwa):
                out = io.StringIO()
                with mock.patch.object(sys, 'argv', ['parser', '--days', '1']), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    m.main()
                self.assertIn('sprawdź wynik', out.getvalue())
                self.assertNotIn('abcdef123456', out.getvalue())
                self.assertNotIn('klienta', out.getvalue())


# Zmyślone wartości, sklejane, żeby skanery sekretów nie brały ich za prawdziwe.
SEKRETY = {
    'anthropic': 'sk-' + 'ant-api03-' + 'a1B2' * 8,
    'github': 'ghp' + '_' + 'a1B2' * 9,
    'google': 'AI' + 'za' + 'a1B2' * 9,
    'aws': 'AK' + 'IA' + 'ABCD1234' * 2,
    'jwt': 'ey' + 'JhbGciOiJI' + '.' + 'eyJzdWIiOiIx' + '.' + 'c2lnbmF0dXJl',
    'telegram': '123456789' + ':' + 'AAbbCCddEEff11223344556677889900abc',
}
PODPISANE = [
    ('STRIPE_SECRET=qwertyuiop', 'qwertyuiop'),
    ('MOJ_TOKEN: "dwa slowa"', 'dwa slowa'),
    ('hasło: Zima2026!', 'Zima2026!'),
    ('hasło to Zima2026!', 'Zima2026!'),
    ('https://jan:tajne@serwer.pl/x', 'tajne'),
    ('Authorization: Bearer abcdefghijklmnop1234', 'abcdefghijklmnop1234'),
    ('https://discord.com/api/webhooks/123456/abcdefghijklmnopqrstuvwx', 'abcdefghijklmnopqrstuvwx'),
]
ZWYKLE = [
    'token bota Discord jest w pliku .env',
    'hasło: zmienię jutro, przypomnij mi',
    'klucz to dobra organizacja pracy',
    'spotkanie 26.12.2026 o 10:30, budżet 12 000 zł',
    'https://akademiaautomatyzacji.com/dolacz?utm_source=mail',
    'zadanie-skonfigurowanie-panelu-klienta w projekcie',
]


class MaskowanieSekretow(unittest.TestCase):
    def test_sekrety_znikaja(self):
        for nazwa, m in MODULY.items():
            for rodzaj, wartosc in SEKRETY.items():
                with self.subTest(parser=nazwa, rodzaj=rodzaj):
                    wynik = m.mask_secrets(f'użyj {wartosc} proszę')
                    self.assertNotIn(wartosc, wynik)
                    self.assertTrue(wynik.startswith('użyj ') and wynik.endswith(' proszę'), wynik)
            for tekst, wartosc in PODPISANE:
                with self.subTest(parser=nazwa, tekst=tekst):
                    self.assertNotIn(wartosc, m.mask_secrets(tekst))

    def test_klucz_prywatny_znika_takze_uciety(self):
        naglowek = '-----BEGIN ' + 'PRIVATE KEY-----'
        for nazwa, m in MODULY.items():
            with self.subTest(nazwa):
                self.assertNotIn('MIIE', m.mask_secrets(naglowek + '\nMIIEabc\nMIIEdef'))

    def test_zwykly_tekst_bez_zmian(self):
        for nazwa, m in MODULY.items():
            for tekst in ZWYKLE:
                with self.subTest(parser=nazwa, tekst=tekst):
                    self.assertEqual(m.mask_secrets(tekst), tekst)


class KopieZgodne(unittest.TestCase):
    def test_te_same_funkcje_i_wzorce(self):
        wzor, *reszta = MODULY.values()
        for m in reszta:
            for funkcja in ('session_cwd', 'belongs_to_workspace', 'mask_secrets'):
                self.assertEqual(inspect.getsource(getattr(wzor, funkcja)),
                                 inspect.getsource(getattr(m, funkcja)))
            self.assertEqual(wzor.SECRET_PATTERNS, m.SECRET_PATTERNS)
            self.assertEqual((wzor.SECRET_ENV, wzor.SECRET_PROSE), (m.SECRET_ENV, m.SECRET_PROSE))


if __name__ == '__main__':
    unittest.main()
