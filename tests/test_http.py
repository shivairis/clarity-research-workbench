import unittest
from unittest.mock import patch
from wsgi import app
from detector import detect
class HTTPTests(unittest.TestCase):
    def setUp(self): self.client=app.test_client()
    def test_health_and_page(self):
        self.assertEqual(self.client.get('/health').status_code,200)
        self.assertIn(b'3,000',self.client.get('/').data)
    def test_rewrite(self):
        r=self.client.post('/api/rewrite',json={'text':'In order to test (Smith, 2024), we use 42 samples.'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json['text'],'To test (Smith, 2024), we use 42 samples.')
    def test_server_limit(self):
        for action in ('rewrite','analyze'):
            self.assertEqual(self.client.post('/api/'+action,json={'text':'word '*3001}).status_code,400)
    def test_invalid(self):
        self.assertEqual(self.client.post('/api/analyze',json=[]).status_code,400)
    def test_no_invented_detector(self):
        with patch.dict('os.environ',{'ENABLE_AI_DETECTOR':'0'}):
            r=self.client.post('/api/analyze',json={'text':'One two three four five six','sources':[{'title':'Source','text':'one two three four five six'}]})
        self.assertEqual(r.json['similarity']['coverage_percent'],100)
        self.assertIsNone(r.json['ai_analysis']['model_score'])
    def test_short_detector(self):
        with patch.dict('os.environ',{'ENABLE_AI_DETECTOR':'1'}):
            self.assertIn('Insufficient',detect('short draft')['status'])
