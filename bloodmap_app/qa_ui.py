"""Synthetic UI regression via Streamlit AppTest; run in disposable CI checkout.
No production connection, patient records, or clinical source modifications.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent


class UIRegression(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=90)
        self.run_app()

    def run_app(self):
        self.at.run()
        self.assertFalse(list(self.at.exception), str(list(self.at.exception)))

    def widget(self, kind, suffix):
        matches = [w for w in getattr(self.at, kind)
                   if str(w.key).endswith(':' + suffix)]
        self.assertEqual(len(matches), 1, f'{kind}: {suffix}: {len(matches)} matches')
        return matches[0]

    def text(self, suffix, value):
        self.widget('text_input', suffix).set_value(str(value))

    def select(self, suffix, value):
        self.widget('selectbox', suffix).set_value(value)

    def adult(self, spo2=98, avpu='A', sbp=115, dbp=75):
        self.widget('radio', 'age_unit_v2').set_value('세')
        self.run_app()
        self.text('age_entry_v2_세', 45)
        for key, value in {'cur_temp':36.8,'cur_hr':80,'vital_sbp':sbp,
                           'vital_dbp':dbp,'vital_rr':18,'vital_crt':2,
                           'vital_spo2':spo2}.items():
            self.text(key, value)
        self.select('vital_oxygen', '실내공기')
        self.select('vital_avpu', avpu)
        self.run_app()

    def independent_level(self, level):
        # Independent vital assessment emits this exact label family.
        labels = [str(e.value) for kind in ('info','warning','error')
                  for e in getattr(self.at, kind)]
        expected = {0:'LEVEL 0 — 특이 경보 없음/평가 제한',
                    1:'LEVEL 1 — 주의 및 재평가',
                    2:'LEVEL 2 — 응급',3:'LEVEL 3 — 중환자 고위험'}[level]
        self.assertTrue(any(expected in x for x in labels), str(labels))
        if level == 0:
            self.assertFalse(any('LEVEL 3' in x or 'LEVEL 2' in x for x in labels), str(labels))

    def report(self):
        reports = [str(e.value) for e in self.at.get('code')
                   if '병원 전달용 텍스트' in str(e.value)]
        self.assertEqual(len(reports), 1, 'Report missing or duplicated')
        return reports[0]

    def assert_limited_report(self):
        report = self.report()
        self.assertRegex(report, r'(?m)^- 판정: [^\n]*LEVEL 1 — 주의 및 재평가$')
        for reason in ('eGFR 산출 보류', 'AKI 미평가/평가 제한',
                       'ISTH DIC 점수 미평가/평가 제한'):
            self.assertIn(reason, report)
        self.assertNotRegex(report, r'(?m)^- 판정: [^\n]*LEVEL [23]')

    def test_normal_adult(self):
        self.adult()
        self.independent_level(0)
        self.assert_limited_report()

    def test_bp_screen_boundary(self):
        self.adult(sbp=120, dbp=80)
        self.independent_level(1)
        self.assertIn('LEVEL 1', self.report())

    def test_hypoxemia_and_recovery(self):
        self.adult(spo2=85)
        self.independent_level(3)
        report = self.report()
        self.assertIn('LEVEL 3', report)
        self.assertIn('119', report)
        self.text('vital_spo2', 98)
        self.run_app()
        self.independent_level(0)
        self.assert_limited_report()

    def test_recent_fever_fn(self):
        self.adult()
        self.text('ANC', 120)
        self.widget('checkbox','vital_fever_history').set_value(True)
        self.run_app()
        report = self.report()
        self.assertIn('LEVEL 2', report)
        self.assertIn('발열성 호중구감소증', report)
        self.assertIn('최근 24시간', report)


if __name__ == '__main__':
      def test_intentional_failure(self):
        self.fail("QA-LOCK-01: intentional failure")


if __name__ == '__main__':
    ast.parse((ROOT / 'app.py').read_text(encoding='utf-8-sig'))
    unittest.main(verbosity=2)
