import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).parent


def run(data):
    d = Path(tempfile.mkdtemp())
    (d / "p.json").write_text(json.dumps(data), encoding="utf-8")
    r = subprocess.run([sys.executable, str(HERE / "render_report.py"), "--in", str(d / "p.json"),
                        "--out", str(d / "r.html")], capture_output=True, text=True)
    return r, (d / "r.html")


BASE = {"wygenerowane": "2026-11-02", "zakres": "x", "sesje": 1, "pokrycie": "1 z 1", "propozycje": [
    {"id": 1, "plik": "persona.md", "tytul": "Tytuł <b>", "co_sie_zmieni": "Zmiana", "rodzaj": "zmiana",
     "stare": "stary", "nowe": "nowy", "cytaty": ["1.11: „cytat”"]},
    {"id": 2, "plik": "CLAUDE.md", "tytul": "Drugi", "co_sie_zmieni": "Coś", "rodzaj": "nowa", "nowe": "n"}]}


class T(unittest.TestCase):
    def test_render(self):
        r, out = run(BASE)
        self.assertEqual(r.returncode, 0, r.stderr)
        h = out.read_text(encoding="utf-8")
        self.assertIn("Tytuł &lt;b&gt;", h)          # escape
        self.assertIn('data-id="2"', h)
        self.assertIn("IDS=[1, 2]", h)
        self.assertIn("soul.md · 0", h)              # pusta zakładka też jest
        self.assertIn("Było", h)
        self.assertIn("obsidian://claude-launcher", h)

    def test_missing_field(self):
        bad = json.loads(json.dumps(BASE)); del bad["propozycje"][0]["co_sie_zmieni"]
        r, _ = run(bad)
        self.assertNotEqual(r.returncode, 0)

    def test_unknown_file(self):
        bad = json.loads(json.dumps(BASE)); bad["propozycje"][0]["plik"] = "NOW.md"
        r, _ = run(bad)
        self.assertNotEqual(r.returncode, 0)

    def test_skill_i_puls(self):
        d = json.loads(json.dumps(BASE))
        d["propozycje"] += [
            {"id": 3, "plik": "skill:grafiki", "sciezka": ".claude/skills/grafiki/SKILL.md", "tytul": "Format",
             "co_sie_zmieni": "Generuję 3:4", "rodzaj": "nowa", "nowe": "4:5 odrzucane → 3:4", "sekcja": "Krok 2"},
            {"id": 4, "plik": "puls:11", "tytul": "Dłuższy limit", "co_sie_zmieni": "Job nie pada",
             "rodzaj": "zmiana", "stare": "limit czasu 10 min", "nowe": "limit czasu 30 min", "sekcja": "Tygodniowy",
             "puls": {"instancja": "lokalnie", "job_id": 11, "pola": {"timeout_ms": 1800000}}}]
        r, out = run(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        h = out.read_text(encoding="utf-8")
        self.assertIn("instrukcje narzędzi · 1", h)
        self.assertIn("zadania automatyczne · 1", h)
        self.assertIn("skill: grafiki", h)
        self.assertIn("job: Tygodniowy", h)
        self.assertIn("Dokładna zmiana ustawienia", h)
        self.assertIn("Zmiana ustawienia joba", h)
        self.assertIn("IDS=[1, 2, 3, 4]", h)

    def test_puste_zakladki_zbiorcze(self):
        r, out = run(BASE)
        h = out.read_text(encoding="utf-8")
        self.assertIn("instrukcje narzędzi · 0", h)
        self.assertIn("zadania automatyczne · 0", h)

    def test_skill_bez_sciezki_i_puls_bez_pol(self):
        for zly in ({"plik": "skill:grafiki"}, {"plik": "puls:11"}, {"plik": "puls:11", "puls": {"job_id": 11}},
                    {"plik": "skill:"}):
            bad = json.loads(json.dumps(BASE)); bad["propozycje"][0].update(zly)
            r, _ = run(bad)
            self.assertNotEqual(r.returncode, 0, zly)


if __name__ == "__main__":
    unittest.main()
