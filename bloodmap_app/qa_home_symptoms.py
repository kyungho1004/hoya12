import unittest
from clinical_integration import home_symptom_screen

class HomeSymptoms(unittest.TestCase):
    def test_cases(self):
        cases = [({}, {}, None, None, 0), ({}, {'abdominal_pain':True}, None, None, 1), ({'ANC':410}, {'abdominal_pain':True}, 37.4, None, 2), ({}, {'abdominal_pain':True}, None, True, 2), ({}, {'right_lower_abdominal_pain':True}, None, None, 2), ({}, {'severe_abdominal_pain':True}, None, None, 2), ({}, {'bilious_vomit':True}, None, None, 2), ({}, {'no_stool_gas':True,'abdominal_distension':True}, None, None, 2), ({}, {'new_seizure':True}, None, None, 3), ({}, {'focal_weakness':True}, None, None, 3), ({}, {'diarrhea':True}, None, None, 1)]
        for labs, symptoms, temp, oncology, expected in cases:
            with self.subTest(symptoms=symptoms, labs=labs):
                self.assertEqual(home_symptom_screen(labs,symptoms,temp,oncology)[0],expected)

if __name__ == '__main__': unittest.main()
