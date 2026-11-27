"""Whole-paper processing with bounded in-memory, resumable jobs."""
import copy, io, re, secrets, time, zipfile
from threading import Lock, Thread
from app import words, analyze
from hosted import hosted_rewrite, capabilities, STYLES
from detector import detect

MAX_WORDS=40000
MAX_BYTES=5*1024*1024
_jobs={}
_lock=Lock()

def validate_paper(text):
    if not isinstance(text,str) or not text.strip(): raise ValueError('Upload or paste a paper first.')
    if len(text)>1000000 or len(words(text))>MAX_WORDS: raise ValueError('Whole-paper maximum is 40,000 words and 1 million characters.')
    return text

def extract(filename, data):
    if len(data)>MAX_BYTES: raise ValueError('File exceeds 5 MB.')
    ext=filename.rsplit('.',1)[-1].lower()
    warnings=[]
    try:
        if ext=='txt': text=data.decode('utf-8-sig')
        elif ext=='docx':
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(i.file_size for i in archive.infolist())>25*1024*1024: raise ValueError('Expanded document exceeds 25 MB.')
            from docx import Document
            from docx.text.paragraph import Paragraph
            from docx.table import Table
            document=Document(io.BytesIO(data)); parts=[]
            for block in document.iter_inner_content():
                if isinstance(block,Paragraph): parts.append(block.text)
                elif isinstance(block,Table):
                    raise ValueError('This DOCX contains tables. Import a prose-only copy; automatic table rewriting is not supported.')
            text='\n\n'.join(parts)
            warnings.append('Extracted body prose only. Headers, footnotes, text boxes, formulas, figures, comments, and layout may be omitted. Compare the preview to your original before rewriting.')
        elif ext=='pdf':
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(data))
            if reader.is_encrypted: raise ValueError('Encrypted PDFs are not supported. Upload an unlocked prose copy.')
            if len(reader.pages)>100: raise ValueError('PDF maximum is 100 pages.')
            parts=[]
            for page in reader.pages:
                stream=page.get_contents()
                if stream and len(stream.get_data())>10*1024*1024: raise ValueError('PDF page content is too large.')
                page_text=page.extract_text() or ''
                if not page_text.strip(): raise ValueError('A PDF page has no extractable text. Use OCR separately or upload a text/DOCX copy.')
                parts.append(page_text)
            text='\n\n'.join(parts)
            warnings.append('PDF text extraction can reorder columns and lose equations, tables, citations, and paragraph boundaries. Check the entire extracted preview. No OCR or layout preservation is provided.')
        else: raise ValueError('Supported formats: UTF-8 TXT, DOCX body prose, and text-based PDF.')
    except ValueError: raise
    except Exception: raise ValueError('Unable to read this file. Use a valid TXT, DOCX or text-based PDF.') from None
    validate_paper(text)
    return {'text':text,'word_count':len(words(text)),'warnings':warnings}

def split_paper(text):
    validate_paper(text)
    # Leave the complete reference list byte-for-byte unchanged.
    ref=re.search(r'(?im)^[ \t]*(?:references|bibliography|works cited)[ \t]*\r?$',text)
    end=ref.start() if ref else len(text)
    body=text[:end]; suffix=text[end:]
    spans=[]; start=0; count=0
    for match in re.finditer(r'\S[\s\S]*?(?=\n[ \t]*\n|\Z)',body):
        n=len(words(match[0]))
        if n>3000: raise ValueError('A paragraph exceeds 3,000 words. Divide it into smaller paragraphs before processing.')
        if count and count+n>1800:
            spans.append({'start':start,'end':match.start(),'original':body[start:match.start()]}); start=match.start();count=0
        count+=n
    if body[start:].strip(): spans.append({'start':start,'end':end,'original':body[start:end]})
    if not spans: raise ValueError('No body text found before the References heading.')
    for i,s in enumerate(spans): s.update(index=i+1,status='pending',words=len(words(s['original'])),result=None,error=None)
    return spans,suffix

def _prune():
    for key in list(_jobs):
        if time.time()-_jobs[key]['updated_at']>3600 and _jobs[key]['status'] not in ('running','queued'):
            del _jobs[key]

def create_job(text, style, consent, preview_confirmed):
    if consent is not True or preview_confirmed is not True: raise ValueError('Confirm both the extracted preview and sending body text to Groq.')
    if style not in STYLES: raise ValueError('Choose a valid writing style.')
    if not capabilities()['hosted_rewriting']: raise ValueError('Hosted rewriting is not connected.')
    chunks,suffix=split_paper(text)
    with _lock:
        _prune()
        if sum(j['status'] in ('running','queued') for j in _jobs.values())>=2 or len(_jobs)>=8:
            raise ValueError('Paper processing capacity is full. Try later or delete a completed job.')
        token=secrets.token_urlsafe(32)
        _jobs[token]={'id':token,'status':'queued','created_at':time.time(),'updated_at':time.time(),'style':style,'word_count':len(words(text)), 'chunks':chunks,'references':suffix,'cancel_requested':False,'text':None,
                      'limitations':'Text-only editing; original document layout, formulas and images are not recreated. Meaning must be reviewed. AI scores do not prove authorship; no detector bypass is guaranteed. References are unchanged when a standalone References/Bibliography/Works cited heading is recognized.'}
    Thread(target=run_job,args=(token,),daemon=True).start()
    return token

def run_job(token):
    with _lock: _jobs[token]['status']='running'
    for i in range(len(_jobs[token]['chunks'])):
        with _lock:
            job=_jobs[token]
            if job['cancel_requested']: job['status']='cancelled';job['updated_at']=time.time();return
            chunk=job['chunks'][i]
            if chunk['status']=='complete': continue
            chunk['status']='running';chunk['error']=None;style=job['style'];original=chunk['original']
        try:
            source=original.strip()
            result=hosted_rewrite(source,style=style,consent=True)
            # Keep exact whitespace at chunk boundaries when reassembling.
            leading=original[:len(original)-len(original.lstrip())]
            trailing=original[len(original.rstrip()):]
            result['text']=leading+result['text']+trailing
            result['before_ai']=detect(source)
            result['after_ai']=detect(result['text'])
            result['editing_signals']=analyze(result['text'],[])['ai_analysis']['signals']
            with _lock: chunk.update(status='complete',result=result)
        except Exception as exc:
            message=str(exc) if isinstance(exc,ValueError) else 'This section could not be processed. Retry it later.'
            with _lock: chunk.update(status='failed',error=message)
        with _lock: _jobs[token]['updated_at']=time.time()
    with _lock:
        job=_jobs[token]
        if job['cancel_requested']: job['status']='cancelled'
        elif all(c['status']=='complete' for c in job['chunks']):
            job['status']='complete';job['text']=''.join(c['result']['text'] for c in job['chunks'])+job['references']
        else: job['status']='needs_attention'
        job['updated_at']=time.time()

def get_job(token):
    with _lock:
        _prune()
        if token not in _jobs: return None
        return copy.deepcopy(_jobs[token])

def action_job(token, action):
    with _lock:
        if token not in _jobs: return False
        job=_jobs[token]
        if action=='cancel': job['cancel_requested']=True
        elif action=='retry':
            if job['status'] not in ('needs_attention','cancelled'): raise ValueError('Wait for processing to finish before retrying.')
            job['cancel_requested']=False;job['status']='queued';job['updated_at']=time.time()
        elif action=='delete':
            if job['status'] in ('running','queued'): raise ValueError('Cancel and wait before deleting a running job.')
            del _jobs[token]
        else: raise ValueError('Unknown paper action.')
    if action=='retry': Thread(target=run_job,args=(token,),daemon=True).start()
    return True
