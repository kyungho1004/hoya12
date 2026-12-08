import unittest
from clinical_integration import home_symptom_screen

class HomeSymptoms(unittest.TestCase):
    def test_cases(self):
        cases = [({}, {}, None, None, 0), ({}, {'abdominal_pain':True}, None, None, 1), ({'ANC':410}, {'abdominal_pain':True}, 37.4, None, 2), ({}, {'abdominal_pain':True}, None, True, 2), ({}, {'right_lower_abdominal_pain':True}, None, None, 2), ({}, {'severe_abdominal_pain':True}, None, None, 2), ({}, {'bilious_vomit':True}, None, None, 2), ({}, {'no_stool_gas':True,'abdominal_distension':True}, None, None, 2), ({}, {'new_seizure':True}, None, None, 3), ({}, {'focal_weakness':True}, None, None, 3), ({}, {'diarrhea':True}, None, None, 1)]
        for labs, symptoms, temp, oncology, expected in cases:
            with self.subTest(symptoms=symptoms, labs=labs):
                self.assertEqual(home_symptom_screen(labs,symptoms,temp,oncology)[0],expected)

    def test_pain_score(self):
        for score, expected in [(None,0),(0,0),(1,1),(3,1),(4,1),(6,1),(7,2),(10,2),(-1,1),(11,1),(2.5,1),(True,1)]:
            with self.subTest(score=score):
                self.assertEqual(home_symptom_screen({}, {'pain_score':score})[0], expected)
        self.assertEqual(home_symptom_screen({'ANC':410}, {'pain_score':0,'abdominal_pain':True})[0],2)
        self.assertEqual(home_symptom_screen({}, {'pain_score':0,'new_seizure':True})[0],3)

if __name__ == '__main__': unittest.main()
