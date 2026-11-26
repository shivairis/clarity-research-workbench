"""Optional experimental local classifier. Never a calibrated authorship probability."""
import os
from threading import Lock
MODEL = 'openai-community/roberta-base-openai-detector'
_lock = Lock()
_pipeline = None

def detect(text):
    global _pipeline
    base = {'likelihood': None, 'model': MODEL, 'model_score': None, 'uncertainty': 'Experimental GPT-2-era English classifier. Not validated here for modern AI, research prose, paraphrases, or multilingual writing. False positives and negatives occur. A model score is not the probability of AI authorship. Do not use it to accuse or penalize an author.'}
    if os.environ.get('ENABLE_AI_DETECTOR') != '1':
        return dict(base, status='AI classifier not enabled. Authorship remains indeterminate.')
    if len(text.split()) < 50:
        return dict(base, status='Insufficient text: provide at least 50 words for experimental analysis.')
    try:
        with _lock:
            if _pipeline is None:
                from transformers import pipeline
                _pipeline = pipeline('text-classification', model=MODEL, device=-1)
            tokenizer = _pipeline.tokenizer
            ids = tokenizer.encode(text, add_special_tokens=False)
            # Analyze every token, rather than silently truncating a long submission.
            chunks = [ids[i:i+450] for i in range(0, len(ids), 450)]
            rows=[]
            for chunk in chunks:
                result=_pipeline(tokenizer.decode(chunk), top_k=None, truncation=True)
                scores={r['label'].casefold():r['score'] for r in result}
                if 'fake' not in scores: raise ValueError('Unexpected classifier labels')
                rows.append({'tokens':len(chunk),'ai_class_score':round(scores['fake'],6)})
            score=sum(r['ai_class_score']*r['tokens'] for r in rows)/sum(r['tokens'] for r in rows)
        return dict(base, status='Experimental AI-class model score available; authorship remains unverified.', model_score=round(score,6), chunks=rows, method='Token-weighted mean of Fake-class scores across non-overlapping 450-token chunks. No calibrated document-level threshold.', tokens_analyzed=len(ids))
    except Exception:
        return dict(base, status='AI classifier unavailable: install detector dependencies and ensure model files can be downloaded. No score produced.')
