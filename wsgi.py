"""Production HTTP adapter for Render."""
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException
from app import ROOT, analyze, rewrite
from detector import detect
from hosted import capabilities, hosted_rewrite
from papers import extract, create_job, get_job, action_job
app=Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH']=6*1024*1024
@app.after_request
def headers(response):
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    return response
@app.get('/api/capabilities')
def model_status(): return jsonify(capabilities())
@app.post('/api/papers/extract')
def paper_extract():
    file=request.files.get('file')
    if not file: return {'error':'Select a file.'},400
    return jsonify(extract(file.filename,file.read(5*1024*1024+1)))
@app.post('/api/papers')
def paper_start():
    body=request.get_json()
    if not isinstance(body,dict): return {'error':'Expected a JSON object.'},400
    token=create_job(body.get('text'),body.get('style','academic'),body.get('consent'),body.get('preview_confirmed'))
    return {'id':token},202
@app.get('/api/papers/<token>')
def paper_get(token):
    job=get_job(token)
    return (jsonify(job),200) if job else ({'error':'Paper job expired, was deleted, or was lost during a server restart.'},404)
@app.post('/api/papers/<token>/<action>')
def paper_action(token,action):
    return ({'ok':True},200) if action_job(token,action) else ({'error':'Paper job not found.'},404)
@app.get('/health')
def health(): return {'status':'ok'}
@app.get('/')
def index(): return send_from_directory(ROOT/'static','index.html')
@app.get('/<name>')
def assets(name):
    if name not in ('app.js','papers.js','style.css'): return {'error':'Not found'},404
    return send_from_directory(ROOT/'static',name)
@app.post('/api/<action>')
def api(action):
    body=request.get_json()
    if not isinstance(body,dict): return {'error':'Expected a JSON object.'},400
    if action=='rewrite' and body.get('mode')=='hosted':
        return jsonify(hosted_rewrite(body.get('text'),body.get('scope','paragraph'),body.get('style','academic'),body.get('consent',False)))
    if action=='rewrite': return jsonify(rewrite(body.get('text'),body.get('mode','local'),body.get('scope','paragraph')))
    if action=='analyze':
        result=analyze(body.get('text'),body.get('sources',[]))
        result['ai_analysis'].update(detect(body['text']))
        return jsonify(result)
    return {'error':'Not found'},404
@app.errorhandler(Exception)
def error(exc):
    if isinstance(exc,HTTPException): return {'error':exc.description},exc.code
    if isinstance(exc,(ValueError,TypeError,KeyError)): return {'error':str(exc)},400
    return {'error':'Unable to process this request.'},500
