import io, unittest
from unittest.mock import patch
from papers import split_paper,extract,create_job,get_job,run_job,action_job,_jobs,_lock
from docx import Document
from wsgi import app
class PaperTests(unittest.TestCase):
    def tearDown(self):
        with _lock:_jobs.clear()
    def test_split_and_references_roundtrip(self):
        text=('word '*1000+'\n\n')*4+'References\nLee (2024). A study.'
        chunks,refs=split_paper(text)
        self.assertEqual(''.join(c['original'] for c in chunks)+refs,text)
        self.assertTrue(all(c['words']<=3000 for c in chunks))
        self.assertTrue(refs.startswith('References'))
    def test_huge_paragraph(self):
        with self.assertRaisesRegex(ValueError,'paragraph'):split_paper('word '*3001)
    def test_paper_limit(self):
        with self.assertRaisesRegex(ValueError,'40,000'):split_paper('word '*40001)
    def test_txt(self):
        self.assertEqual(extract('paper.txt',b'Example research.')['text'],'Example research.')
    def test_docx(self):
        doc=Document();doc.add_paragraph('A study (Lee, 2024).');b=io.BytesIO();doc.save(b)
        self.assertIn('(Lee, 2024)',extract('paper.docx',b.getvalue())['text'])
    def test_docx_tables_fail_explicitly(self):
        doc=Document();doc.add_table(rows=1,cols=1);b=io.BytesIO();doc.save(b)
        with self.assertRaisesRegex(ValueError,'tables'):extract('paper.docx',b.getvalue())
    def test_unsupported(self):
        with self.assertRaises(ValueError):extract('paper.exe',b'not a paper')
    def job(self,text):
        with patch('papers.capabilities',return_value={'hosted_rewriting':True}),patch('papers.Thread'):
            return create_job(text,'academic',True,True)
    def test_missing_consent(self):
        with self.assertRaisesRegex(ValueError,'Confirm'):create_job('A paper.','academic',False,True)
    def test_job_success_and_reference_preservation(self):
        token=self.job('An original study (Lee, 2024).\n\nReferences\nLee (2024). Study.')
        with patch('papers.hosted_rewrite',return_value={'text':'A revised study (Lee, 2024).','edits':[]}),patch('papers.detect',return_value={'model_score':None,'status':'Unavailable'}):run_job(token)
        job=get_job(token);self.assertEqual(job['status'],'complete');self.assertTrue(job['text'].endswith('References\nLee (2024). Study.'))
        self.assertIsNone(job['chunks'][0]['result']['after_ai']['model_score'])
    def test_failed_job_has_no_complete_download_and_retries(self):
        token=self.job('An original study.')
        with patch('papers.hosted_rewrite',side_effect=ValueError('Citation changed')):run_job(token)
        job=get_job(token);self.assertEqual(job['status'],'needs_attention');self.assertIsNone(job['text'])
        with patch('papers.Thread'):self.assertTrue(action_job(token,'retry'))
        with patch('papers.hosted_rewrite',return_value={'text':'A revised study.','edits':[]}),patch('papers.detect',return_value={'model_score':None}):run_job(token)
        self.assertEqual(get_job(token)['status'],'complete')
    def test_cancel_and_delete(self):
        token=self.job('Original.')
        action_job(token,'cancel');run_job(token);self.assertEqual(get_job(token)['status'],'cancelled')
        action_job(token,'delete');self.assertIsNone(get_job(token))
    def test_upload_http(self):
        r=app.test_client().post('/api/papers/extract',data={'file':(io.BytesIO(b'A research paper.'),'paper.txt')})
        self.assertEqual(r.status_code,200);self.assertEqual(r.json['word_count'],3)
    def test_job_not_found(self):
        self.assertEqual(app.test_client().get('/api/papers/not-found').status_code,404)
