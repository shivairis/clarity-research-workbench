import unittest
from app import validate, rewrite, analyze, words
class WorkbenchTests(unittest.TestCase):
    def test_limit(self):
        validate('word '*3000)
        with self.assertRaises(ValueError): validate('word '*3001)
        with self.assertRaises(ValueError): rewrite('word '*3001)
        with self.assertRaises(ValueError): analyze('word '*3001,[])
    def test_preservation(self):
        text='In order to assess outcomes (Smith, 2024), we enrolled 42 participants [1].\n\n"in order to" is quoted.'
        result=rewrite(text)['text']
        self.assertEqual(result,'To assess outcomes (Smith, 2024), we enrolled 42 participants [1].\n\n"in order to" is quoted.')
    def test_real_overlap(self):
        text='These six words form a matching passage today.'
        result=analyze(text,[{'title':'Actual source','text':text}])
        self.assertEqual(result['similarity']['coverage_percent'],100)
        self.assertEqual(result['similarity']['matches'][0]['source'],'Actual source')
        self.assertIsNone(result['ai_analysis']['likelihood'])
    def test_no_sources(self):
        self.assertIsNone(analyze('A short research draft.',[])['similarity']['coverage_percent'])
    def test_no_match_and_dedup(self):
        text='one two three four five six seven'
        self.assertEqual(analyze(text,[{'text':'unrelated source words here','title':'x'}])['similarity']['coverage_percent'],0)
        r=analyze(text,[{'text':text,'title':'a'},{'text':text,'title':'b'}])
        self.assertEqual(r['similarity']['matched_words'],7)
    def test_offsets(self):
        text='Introduction. One, two three four five six!'
        m=analyze(text,[{'text':'one two three four five six','title':'x'}])['similarity']['matches'][0]
        self.assertEqual(text[m['start']:m['end']],'One, two three four five six')
if __name__=='__main__': unittest.main()

class HumanizeTests(unittest.TestCase):
    def test_qualifiers_and_references(self):
        original='Prior to analysis, it is necessary to consider uncertainty (Prior to, 2024). "prior to" remains quoted.'
        result=rewrite(original)
        self.assertEqual(result['text'],'Before analysis, it is necessary to consider uncertainty (Prior to, 2024). "prior to" remains quoted.')
        self.assertTrue(result['changed'])
        self.assertTrue(result['edits'])
        self.assertIn('Not checked',result['detection_status'])
    def test_unchanged_is_disclosed(self):
        self.assertFalse(rewrite('Results may differ across populations.')['changed'])
