import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import puls_awarie as pa  # noqa: E402

JOBY = [
    {"id": 5, "name": "Dzienny", "enabled": 1, "skill_name": "memory-update", "arguments": "",
     "cron_expr": "0 10 * * *", "timeout_ms": 1800000, "max_retries": 1},
    {"id": 11, "name": "Tygodniowy", "enabled": 1, "skill_name": "memory-update", "arguments": "weekly",
     "cron_expr": "0 8 * * 1", "timeout_ms": 600000, "max_retries": 1},
    {"id": 18, "name": "Skrzynka", "enabled": 0, "skill_name": "", "timeout_ms": 600000},
    {"id": 20, "name": "Przegląd", "enabled": 1, "skill_name": "reflect", "timeout_ms": 1200000},
]
LIMIT = json.dumps({"type": "result", "is_error": True, "result": "You've hit your 5-hour limit · resets 10:30am"})


def run(i, job, status, start, **kw):
    return {"id": i, "job_id": job, "status": status, "started_at": start, **kw}


class T(unittest.TestCase):
    def test_przyczyna_z_wyniku_sesji(self):
        r = {"stdout": '{"type":"system"}\n' + LIMIT, "stderr": "[+9.2s] CLOSE: code=1"}
        self.assertIn("5-hour limit", pa.przyczyna(r))
        self.assertEqual(pa.klasyfikuj("failed", pa.przyczyna(r)), "limit_uzycia")

    def test_przyczyna_z_wlasnego_bledu_skryptu(self):
        r = {"stdout": "", "stderr": '[sync] FATAL: Hub nie odpowiada (błąd sieci: fetch failed).\n[+1.0s] CLOSE: code=1'}
        self.assertTrue(pa.przyczyna(r).startswith("[sync] FATAL"))
        self.assertEqual(pa.klasyfikuj("failed", pa.przyczyna(r)), "siec")

    def test_limit_czasu_w_trakcie_pracy(self):
        r = {"stdout": "", "error_msg": "Timeout exceeded",
             "stderr": "[+600.7s] TIMEOUT: killed after 600000ms (chunks: 894, last chunk: 0.5s ago)\n[+601.3s] CLOSE: code=143"}
        self.assertIn("killed after 600000ms", pa.przyczyna(r))
        self.assertEqual(pa.klasyfikuj("timeout", pa.przyczyna(r)), "limit_czasu")
        self.assertTrue(pa.pracowal_do_konca(r))

    def test_ponowienie_to_ten_sam_incydent(self):
        runy = [run(1, 5, "failed", "2026-12-02T09:00:00.005Z"), run(2, 5, "failed", "2026-12-02T09:00:09.258Z"),
                run(3, 5, "failed", "2026-12-03T09:00:00.000Z")]
        self.assertEqual(pa.incydenty(runy), 2)

    def test_grupowanie_i_wylaczone(self):
        zle = [run(1, 5, "failed", "2026-12-02T09:00:00Z"), run(2, 5, "failed", "2026-12-02T09:00:09Z"),
               run(3, 11, "timeout", "2026-11-30T07:00:00Z"), run(4, 18, "failed", "2026-11-27T10:25:00Z"),
               run(5, 18, "failed", "2026-11-27T10:26:00Z"), run(6, 99, "failed", "2026-11-27T10:26:00Z")]
        szczegoly = {2: {"stdout": LIMIT, "stderr": ""},
                     3: {"stdout": "", "stderr": "[+600.7s] TIMEOUT: killed after 600000ms (chunks: 9, last chunk: 0.5s ago)"}}
        grupy, wylaczone = pa.grupuj(JOBY, zle, szczegoly)
        self.assertEqual(wylaczone, {"Skrzynka": 2})
        po = {g["job_id"]: g for g in grupy}
        self.assertEqual(set(po), {5, 11})                      # job 99 nie istnieje, 18 wyłączony
        self.assertEqual((po[5]["rodzaj"], po[5]["uruchomien"], po[5]["incydentow"]), ("limit_uzycia", 2, 1))
        self.assertEqual((po[11]["rodzaj"], po[11]["limit_min"], po[11]["pracowal_do_konca"]), ("limit_czasu", 10.0, True))

    def test_blisko_limitu(self):
        ostatnie = [run(1, 20, "success", "2026-11-30T07:00:00Z", finished_at="2026-11-30T07:18:03Z"),
                    run(2, 20, "success", "2026-11-23T07:00:00Z", finished_at="2026-11-23T07:11:56Z"),
                    run(3, 5, "success", "2026-12-01T09:00:00Z", finished_at="2026-12-01T09:05:00Z")]
        b = pa.blisko_limitu(JOBY, ostatnie)
        self.assertEqual([x["job_id"] for x in b], [20])
        self.assertEqual(b[0]["ostatnie_przebiegi_min"][0], 18.1)

    def test_brak_pulsa_nie_jest_bledem(self):
        r = subprocess.run([sys.executable, str(HERE / "puls_awarie.py"), "--base", "http://127.0.0.1:9"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Puls nie odpowiada", r.stdout)


if __name__ == "__main__":
    unittest.main()
