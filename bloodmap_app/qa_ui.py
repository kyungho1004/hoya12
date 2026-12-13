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
        expected = '활력징후·증상 단독 평가 · ' + {0:'5등급',1:'4등급',2:'2등급',3:'1등급'}[level]
        matches = [x for x in labels if x.startswith('활력징후·증상 단독 평가 · ')]
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0].startswith(expected), matches)

    def report(self):
        reports = [str(e.value) for e in self.at.get('code')
                   if '병원 전달용 텍스트' in str(e.value)]
        self.assertEqual(len(reports), 1, 'Report missing or duplicated')
        return reports[0]

    def assert_limited_report(self):
        report = self.report()
        self.assertRegex(report, r'(?m)^- 판정: [^\n]*5등급 — 평가 제한 / 안전 보장 아님$')
        for reason in ('eGFR 산출 보류', 'AKI 미평가/평가 제한',
                       'ISTH DIC 점수 미평가/평가 제한'):
            self.assertIn(reason, report)
        self.assertNotRegex(report, r'(?m)^- 판정: [^\n]*[1234]등급')

    def test_all_drugs_and_diagnosis_change(self):
        self.select('onco_group_manual_v1', '혈액암')
        self.run_app()
        self.select('onco_disease_manual_v1', 'AML')
        self.run_app()
        from drug_db import ensure_onco_drug_db, display_label
        db = {}; ensure_onco_drug_db(db)
        atra = display_label('ATRA', db)
        ato = display_label('Arsenic Trioxide', db)
        picker = self.widget('multiselect', 'drug_pick_manual_v1')
        self.assertIn(atra, picker.options)
        self.assertIn(ato, picker.options)
        picker.set_value([atra, ato]); self.run_app()
        self.select('onco_disease_manual_v1', 'APL'); self.run_app()
        self.assertEqual(self.widget('multiselect', 'drug_pick_manual_v1').value, [atra, ato])
        self.assertIn('ATRA', self.report())
        self.assertIn('Arsenic Trioxide', self.report())

    def test_rc5_report_layout(self):
        self.adult(spo2=85)
        report = self.report()
        body, qr = report.split('병원 전달용 텍스트', 1)
        self.assertIn('1등급', body)
        self.assertIn('119', body)
        self.assertIn('### 평가 제한 사항', body)
        self.assertEqual(body.count('현재 독립 평가:'), 1)
        self.assertTrue(qr.split('\n', 1)[1].startswith('응급도:'))
        self.assertTrue(any('전체 보고서 / 의료진용 상세 평가' == e.label for e in self.at.expander))

    def test_normal_adult(self):
        self.adult()
        self.independent_level(0)
        self.assert_limited_report()

    def test_bp_screen_boundary(self):
        for sbp, dbp in ((120,70), (120,80), (139,89)):
            self.adult(sbp=sbp, dbp=dbp)
            self.independent_level(0)
            self.assert_limited_report()
        self.adult(sbp=140, dbp=89)
        self.independent_level(1)
        self.assertRegex(self.report(), r'(?m)^- 판정: 4등급 — 주의 및 재평가$')

    def test_hypoxemia_and_recovery(self):
        self.adult(spo2=85)
        self.independent_level(3)
        report = self.report()
        self.assertRegex(report, r'(?m)^- 판정: 1등급 — 즉각 응급 평가$')
        self.assertIn('119', report)
        self.text('vital_spo2', 98)
        self.run_app()
        self.assertRegex(self.report(), r'(?m)^- 판정: [^\n]*1등급')
        self.select('sym_pain_score', 0)
        self.run_app()
        self.assertRegex(self.report(), r'(?m)^- 판정: [^\n]*1등급')
        self.assertTrue(any('Safety Lock' in str(e.value) for e in self.at.error))

    def test_mild_back_review(self):
        self.select('sym_pain_score', 3)
        for key,value in dict(location='등·허리', start='서서히', worse='호흡·기침', onset='2~7일 전',
                              duration='계속 지속', pattern='계속 아픔', trend='악화', radiation='예 — 등').items():
            self.select('pain_history_'+key, value)
        for key in 'trauma surgery syncope sweat breath bleed neuro bladder'.split():
            self.select('hx_'+key,'없음')
        self.run_app()
        report = self.report()
        for label in ('판정: ', '현재 독립 평가: ', '응급도:'):
            self.assertIn(label+'4등급',report)
        self.assertNotIn('필요시 응급실', report)
        for section in report.split('병원 전달용 텍스트', 1):
            for phrase in ('오늘 중 가까운 병·의원', '기침할 때 피', '소변·대변 조절', '즉시 119', '식은땀'):
                self.assertIn(phrase, section)
        self.assertIn('미평가', report)
        self.assertIn('호흡·기침 연관 통증', report)
        self.select('hx_breath', '있음')
        self.run_app()
        self.assertIn('판정: 1등급',self.report())

    def test_t3_immune_routes(self):
        from clinical_integration import IMMUNE_CONTEXT, IMMUNE_CONFLICT, immune_history
        for route in ('hx_immune','p_triage_oncology','public_risk_context','hx_immune_vitals_mirror'):
            with self.subTest(route=route):
                self.switch_profile('T3_'+route+'#7321')
                self.adult()
                self.text('cur_temp',37.9)
                self.text('ANC',510)
                self.text('PLT',85)
                self.select('plt_input_unit_v1','×10³/µL')
                self.select('sym_pain_score',3)
                self.select('pain_history_location','등·허리')
                self.select('pain_history_duration','계속 지속')
                self.select('pain_history_trend','악화')
                if route == 'public_risk_context':
                    self.widget('multiselect',route).set_value([IMMUNE_CONTEXT])
                else:
                    self.select(route,'예' if route=='p_triage_oncology' else '있음')
                self.run_app()
                report = self.report()
                self.assertIn('판정: 2등급',report)
                self.assertIn('현재 독립 평가: 2등급',report)
                self.assertIn('면역저하·항암치료: 있음',report)
                self.assertIn('면역저하·항암치료: 있음',report.split('병원 전달용 텍스트',1)[1])
                self.assertNotIn(IMMUNE_CONFLICT,report)
        self.select('p_triage_oncology','아니오')
        self.run_app()
        self.assertIn(IMMUNE_CONFLICT,self.report())
        self.assertIn('현재 독립 평가: 2등급',self.report())
        self.switch_profile('T3_clean#7321')
        self.assertNotIn(IMMUNE_CONFLICT,self.report())
        self.assertNotIn('면역저하·항암치료: 있음',self.report())

    def t4_back(self):
        self.adult()
        self.text('vital_rr',23)
        self.text('cur_temp',37.8)
        self.select('patient_location_v1','자택·병원 외부')
        self.select('sym_pain_score',4)
        for key,value in dict(location='등·허리',duration='계속 지속',pattern='계속 아픔',trend='비슷함',
                              start='서서히',onset='2~7일 전',worse='호흡·기침',radiation='예 — 등',relief='진통제').items():
            self.select('pain_history_'+key,value)

    def test_t4_adult(self):
        self.t4_back()
        self.run_app()
        self.assertIn('판정: 4등급',self.report())
        self.assertIn('오늘 중 가까운',self.report())
        self.assertIn('문진 재확인',self.report())
        self.text('cur_hr',101)
        self.run_app()
        self.assertIn('판정: 3등급',self.report())
        self.select('hx_breath','있음')
        self.run_app()
        self.assertIn('판정: 1등급',self.report())

    def test_t4_teen(self):
        self.t4_back()
        self.text('age_entry_v2_세',15)
        self.select('hx_immune','있음')
        self.select('ua_ref_sex_v1','남성')
        for name,value in dict(K='1..2',Hb=11,ANC=1800,P=6.7,Cr=.12,Alb=5.6,Ca=8.7).items():
            self.text(name,value)
        self.run_app()
        report=self.report()
        for label in ['판정: ', '현재 독립 평가: ', '응급도:']:
            self.assertIn(label+'3등급 — 지금 응급실 평가',report)
        for msg in ('지금 바로 응급실','Safety Lock: 3등급','13.3 ~ 16.9','칼륨 미확인'):
            self.assertIn(msg,report)
        self.text('K',6.1)
        self.run_app()
        self.assertIn('판정: 2등급',self.report())
        self.text('K',4.1)
        self.run_app()
        self.assertIn('판정: 2등급',self.report())
        self.assertIn('현재 독립 평가: 3등급',self.report())
        self.text('K',6.5)
        self.run_app()
        self.assertIn('판정: 1등급',self.report())

    def test_rc16_level3_history_review(self):
        self.adult()
        self.select('sym_pain_score', 4)
        self.select('pain_history_location', '등·허리')
        self.select('pain_history_worse', '호흡·기침')
        self.run_app()
        report = self.report()
        self.assertRegex(report, r'(?m)^- 판정: 3등급 — 신속 평가$')
        self.assertIn('병력·증상 통합:', report)
        self.assertIn('응급도:3등급 — 신속 평가', report.split('병원 전달용 텍스트', 1)[1])

    def test_recent_fever_fn(self):
        self.adult()
        self.text('ANC', 120)
        self.widget('checkbox','vital_fever_history').set_value(True)
        self.run_app()
        report = self.report()
        self.assertRegex(report, r'(?m)^- 판정: 2등급 — 응급 평가$')
        self.assertIn('발열성 호중구감소증', report)
        self.assertIn('최근 24시간', report)


    def switch_profile(self, profile):
        matches = [w for w in self.at.text_input if w.key == 'user_key_raw']
        self.assertEqual(len(matches), 1)
        matches[0].set_value(profile)
        self.run_app()
        self.assertEqual(self.at.session_state['key'], profile)

    def inflammation_control(self):
        # Resolve the actual rendered control, not a guessed patient-key format.
        matches = []
        for kind in ('toggle', 'checkbox', 'multiselect'):
            for w in getattr(self.at, kind):
                label = str(w.label).lower()
                key = str(w.key).lower()
                if kind == 'multiselect':
                    opts = [o for o in w.options if any(t in str(o).lower() for t in ('inflammation', '염증'))]
                    if len(opts) == 1 and ('stx' in key or '특수' in label):
                        matches.append((w, opts[0]))
                elif ('stx' in key or 'tog_' in key) and any(t in label + ' ' + key for t in ('inflammation', '염증')):
                    matches.append((w, True))
        inventory = [(k, str(w.key), str(w.label)) for k in ('toggle', 'checkbox', 'multiselect', 'text_input') for w in getattr(self.at, k)]
        self.assertEqual(len(matches), 1, f'Inflammation control: {len(matches)} matches; widgets={inventory}; warnings={[str(e.value) for e in self.at.warning]}; errors={[str(e.value) for e in self.at.error]}')
        return matches[0]

    def pct_widget(self):
        matches = [w for w in self.at.text_input if 'pct' in str(w.key).lower() or 'procalcitonin' in str(w.label).lower() or '프로칼시토닌' in str(w.label)]
        self.assertEqual(len(matches), 1, f'PCT input: {len(matches)} matches; inputs={[(str(w.key), str(w.label)) for w in self.at.text_input]}')
        return matches[0]

    def enable_inflammation(self, check_clean=False):
        w, option = self.inflammation_control()
        if check_clean:
            self.assertFalse(w.value if option is True else option in w.value)
        w.set_value(True if option is True else list(dict.fromkeys([*w.value, option])))
        self.run_app()

    def test_patient_isolation(self):
        # Synthetic identities only; exercise actual sidebar switching in one session.
        self.switch_profile('QA_ISO_A#7311')
        self.adult(spo2=85, avpu='V')
        self.text('ANC', 50)
        self.text('cur_temp', 39.5)
        self.text('p1_weight', 25)
        self.widget('checkbox', 'vital_fever_history').set_value(True)
        self.enable_inflammation()
        self.pct_widget().set_value('12.5')
        self.run_app()
        a = self.report()
        self.assertRegex(a, r'(?m)^- 판정: [^\n]*1등급')
        self.assertRegex(a, r'(?m)^- ANC \(절대호중구\): 50(?:\.0)? ')
        self.assertRegex(a, r'(?im)(?:Procalcitonin|PCT|프로칼시토닌)[^\n]*12\.5')
        self.switch_profile('QA_ISO_B#7312')
        for suffix in ('ANC', 'cur_temp', 'vital_spo2', 'p1_weight'):
            self.assertIn(self.widget('text_input', suffix).value, ('', None), suffix)
        self.assertFalse(self.widget('checkbox', 'vital_fever_history').value)
        self.enable_inflammation(check_clean=True)
        self.assertIn(self.pct_widget().value, ('', None))
        self.adult()
        self.text('ANC', 3500)
        self.run_app()
        self.independent_level(0)
        self.assert_limited_report()
        b = self.report()
        self.assertRegex(b, r'(?m)^- ANC \(절대호중구\): 3500(?:\.0)? ')
        for stale in ('SpO₂(%): 85', 'AVPU: V', 'Procalcitonin (ng/mL): 12.5', '발열성 호중구감소증', '최근 24시간 38℃ 이상 발열: 있음'):
            self.assertNotIn(stale, b)
        self.assertNotRegex(b, r'(?im)(?:Procalcitonin|PCT|프로칼시토닌)[^\n]*12\.5')
        for profile in ('QA_ISO_A#7311', 'QA_ISO_B#7312'):
            self.assertNotIn(profile, b)

    def test_pain_score_and_hard_stop(self):
        self.adult()
        self.assertIsNone(self.widget('selectbox', 'sym_pain_score').value)
        self.assertNotIn('통증 정도: 미입력', self.report())
        self.assertNotRegex(self.report(), r'통증 정도: \d+/10점')
        self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report())
        self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report().split('병원 전달용 텍스트', 1)[1])
        for score, level in ((0, 1), (1, 1), (6, 2), (7, 4), (10, 4), (0, 4)):
            self.select('sym_pain_score', score)
            self.run_app()
            report = self.report()
            self.assertRegex(report, rf'(?m)^- 판정: [^\n]*{6-level}등급 —')
            self.assertIn(f'- 통증 정도: {score}/10점', report)
            self.assertIn(f'통증 정도: {score}/10점', report.split('병원 전달용 텍스트', 1)[1])
        self.text('vital_spo2', 85)
        self.run_app()
        self.assertRegex(self.report(), r'(?m)^- 판정: [^\n]*1등급 —')

    def test_pain_profile_isolation(self):
        self.switch_profile('QA_PAIN_A#7321')
        self.adult()
        self.select('sym_pain_score', 8)
        self.run_app()
        self.assertIn('- 통증 정도: 8/10점', self.report())
        self.switch_profile('QA_PAIN_B#7322')
        self.assertIsNone(self.widget('selectbox', 'sym_pain_score').value)
        self.assertFalse(any(str(w.key).endswith(':sym_pain_score_vitals') for w in self.at.selectbox))
        self.adult()
        self.assert_limited_report()
        self.assertNotIn('통증 정도: 미입력', self.report())
        self.assertNotRegex(self.report(), r'통증 정도: \d+/10점')
        self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report())
        self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report().split('병원 전달용 텍스트', 1)[1])

    def test_input_reference_summary(self):
        self.adult()
        self.text('UA',7)
        self.text('LDH',223)
        self.text('Na',134)
        self.text('K',4)
        self.run_app()
        def overview():
            return ' '.join(str(x.value) for x in self.at.tabs[6].markdown)
        self.assertIn('비교 보류 1개**　UA',overview())
        self.select('ua_ref_sex_v1','여성')
        self.run_app()
        self.assertIn('높음 2개**　UA · LDH',overview())
        self.assertIn('낮음 1개**　Na',overview())
        self.assertIn('범위 내 1개**　K',overview())
        self.assertIn('2.7 ~ 6.1 mg/dL',self.report())
        self.select('ua_ref_sex_v1','남성')
        self.run_app()
        self.assertIn('범위 내 2개**　K · UA',overview())

    def test_separate_input_tabs(self):
        home, vital, pain, child = self.at.tabs[:4]
        self.assertEqual([t.label for t in (home,vital,pain,child)], ['🏠 홈','🩺 활력징후','📋 통증 및 증상','👶 소아 증상'])
        def keys(t):
            return {str(w.key).split(':')[-1] for k in ('text_input','selectbox','checkbox') for w in getattr(t,k)}
        for tab, required in [(vital, {'cur_temp','cur_hr','vital_sbp','vital_spo2'}),
                              (pain, {'sym_pain_score','pain_history_location'}),
                              (child, {'p_nasal','p_cough'})]:
            self.assertTrue(required <= keys(tab))
            for other in (home,vital,pain,child):
                if other is not tab:
                    self.assertFalse(required & keys(other))
        self.assertFalse(any(k.startswith(('sym_', 'hx_', 'pain_history_', 'vital_')) for k in keys(home)))
        self.assertTrue(str(vital.text_input[0].key).endswith(':cur_temp'))
        self.assertTrue(str(vital.text_input[1].key).endswith(':cur_hr'))

    def test_pain_shared_state_and_lock(self):
        self.adult()
        self.assertFalse(any(str(w.key).endswith(':sym_pain_score_vitals') for w in self.at.selectbox))
        self.select('sym_pain_score', 7)
        self.run_app()
        self.assertEqual(self.widget('selectbox', 'sym_pain_score').value, 7)
        self.select('sym_pain_score', 3)
        self.run_app()
        self.assertEqual(self.widget('selectbox', 'sym_pain_score').value, 3)
        self.assertIn('- 통증 정도: 3/10점', self.report())
        self.select('sym_pain_score', None)
        self.run_app()
        self.assertIsNone(self.widget('selectbox', 'sym_pain_score').value)
        self.assertRegex(self.report(), r'(?m)^- 판정: [^\n]*2등급')

    def test_pain_history_report_and_isolation(self):
        self.switch_profile('QA_HISTORY_A#7331')
        self.adult()
        self.select('pain_history_onset', '오늘')
        self.select('pain_history_duration', '수분')
        self.select('pain_history_location', '복부')
        self.run_app()
        report = self.report()
        for value in ('언제부터 아팠나요?: 오늘', '한 번 아플 때 얼마나 지속되나요?: 수분', '가장 아픈 위치: 복부'):
            self.assertIn(value, report)
            self.assertIn(value, report.split('병원 전달용 텍스트', 1)[1])
        self.text('vital_spo2', 85)
        self.run_app()
        self.assertRegex(self.report(), r'(?m)^- 판정: [^\n]*1등급 —')
        self.switch_profile('QA_HISTORY_B#7332')
        self.assertIsNone(self.widget('selectbox', 'pain_history_onset').value)
        self.assertNotIn('통증 상세:', self.report())
        self.assertNotIn('언제부터 아팠나요?: 오늘', self.report())
        self.assertNotIn('한 번 아플 때 얼마나 지속되나요?: 수분', self.report())
        self.assertNotIn('가장 아픈 위치: 복부', self.report())

if __name__ == '__main__':
    ast.parse((ROOT / 'app.py').read_text(encoding='utf-8-sig'))
    unittest.main(verbosity=2)
