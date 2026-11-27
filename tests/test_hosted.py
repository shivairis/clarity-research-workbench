import io,json,unittest,os
from unittest.mock import patch
from hosted import hosted_rewrite,capabilities,_requests
class HostedTests(unittest.TestCase):
    def setUp(self): _requests.clear()
    def response(self,text,reason='stop'):
        return io.BytesIO(json.dumps({'choices':[{'finish_reason':reason,'message':{'content':text}}]}).encode())
    def call(self,text,result,**kwargs):
        with patch.dict(os.environ,{'GROQ_API_KEY':'test-secret'}),patch('hosted.urllib.request.urlopen',return_value=self.response(result,kwargs.get('reason','stop'))) as request:
            data=hosted_rewrite(text,consent=True)
            self.assertNotIn('test-secret',json.dumps(data))
            return data,request
    def test_full_rewrite(self):
        data,request=self.call('In order to assess results (Lee, 2024), we tested 42 samples.','To assess results (Lee, 2024), we tested 42 samples.')
        self.assertTrue(data['changed']);self.assertTrue(data['edits'])
        sent=json.loads(request.call_args.args[0].data)
        self.assertEqual(sent['messages'][1]['content'],'In order to assess results (Lee, 2024), we tested 42 samples.')
    def test_no_key(self):
        with patch.dict(os.environ,{'GROQ_API_KEY':''}):
            with self.assertRaisesRegex(ValueError,'not connected'):hosted_rewrite('Draft',consent=True)
    def test_consent(self):
        with self.assertRaisesRegex(ValueError,'Confirm'):hosted_rewrite('Draft')
    def test_reject_changed_citation(self):
        with self.assertRaisesRegex(ValueError,'citation'):self.call('Results (Lee, 2024).','Results (Lee, 2023).')
    def test_reject_quotation(self):
        with self.assertRaisesRegex(ValueError,'quotation'):self.call('We call this "limited evidence".','We call this "strong evidence".')
    def test_reject_structure(self):
        with self.assertRaisesRegex(ValueError,'paragraph'):self.call('First paragraph.\n\nSecond paragraph.','First paragraph. Second paragraph.')
    def test_truncated(self):
        with self.assertRaisesRegex(ValueError,'did not finish'):self.call('Original.','Partial.',reason='length')
    def test_limit_before_network(self):
        with patch.dict(os.environ,{'GROQ_API_KEY':'x','REWRITE_REQUESTS_PER_HOUR':'0'}):
            with self.assertRaisesRegex(ValueError,'hourly'):hosted_rewrite('Draft',consent=True)
    def test_word_limit(self):
        with self.assertRaisesRegex(ValueError,'3,000'):hosted_rewrite('word '*3001,consent=True)
    def test_capabilities_no_secrets(self):
        with patch.dict(os.environ,{'GROQ_API_KEY':'secret'}):
            data=capabilities();self.assertTrue(data['hosted_rewriting']);self.assertNotIn('secret',json.dumps(data))
