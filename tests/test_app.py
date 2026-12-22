import json
import os
import tempfile
import unittest
from unittest.mock import patch, Mock

tmp = tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/test.sqlite', GEMINI_API_KEY='', TAVILY_API_KEY='', LIVE_ACCESS_CODE='', EMBED_MODEL='')
from fastapi.testclient import TestClient
import main
import research as r

client = TestClient(main.app,headers={'x-session':'a'*36})
q = dict(topic=r.SAMPLE,mode='Demo',depth='Standard')


def run(**options):
    payload = dict(q,team=json.dumps(r.plan(q['topic'],'Standard',False)))
    payload.update(options)
    resp = client.post('/research',data=payload)
    assert resp.status_code==200,resp.text
    return json.loads(resp.text.split('event: done\ndata: ')[-1])


class Tests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(client.get('/').status_code,200)
        self.assertEqual(len(client.post('/plan',json=q).json()),3)
        d = run()
        self.assertTrue(d['docs'])
        self.assertIn('## Sources',d['report'])
        self.assertEqual(d['stats']['Search calls'],0)
        self.assertTrue(all(x['status']=='extract' for x in d['findings']))
        path = '/reports/'+d['id']
        self.assertIn(d['id'],client.get('/history').text)
        self.assertEqual(client.get(path,headers={'x-session':'b'*36}).status_code,404)
        self.assertIn('[',client.post(path+'/ask',json={'topic':'fraud'}).json()['answer'])
        client.delete(path)
        self.assertEqual(client.get(path).status_code,404)

    def test_no_live(self):
        self.assertEqual(client.post('/plan',json=dict(q,mode='Web')).status_code,403)
        self.assertEqual(client.post('/research',data=dict(q,team='[]')).status_code,422)

    def test_bad_pdf(self):
        p = dict(q,mode='PDF',team=json.dumps(r.plan('test','Quick',False)))
        self.assertEqual(client.post('/research',data=p,files={'files':('bad.pdf',b'bad')}).status_code,422)

    def test_verifier(self):
        with patch.object(r,'gemini',return_value={'checks':[{'index':i,'quote':'made up passage','status':'supported'} for i in (0,1)]}):
            results = r.verify([{'text':'test','source':i} for i in (1,22)],[{'text':'other'}],[])
            self.assertTrue(all(x['status']=='insufficient' for x in results))

    def test_web_retry(self):
        text = 'Fraud detection models need precision and recall.'
        def api(task,payload,usage):
            if task.startswith('Answer'):
                return {'note':'Evidence reviewed.'}
            usage.append(20)
            if task.startswith('Write'):
                return {'claims':[{'text':text,'source':1}]}
            return {'checks':[dict(index=0,status='supported',quote=text if len(usage)>2 else 'absent')]}
        with patch.object(r,'GEM','mock'),patch.object(r,'TAV','mock'),patch.object(main,'CODE','test'),patch.dict(os.environ,LIVE_ACCESS_CODE='test'),patch.object(r,'gemini',side_effect=api),patch.object(r,'web',return_value=[dict(title='test',url='https://example.org',text=text)]):
            client.headers['x-code']='test'
            d = run(mode='Web')
            self.assertEqual(d['stats']['Rounds'],2)
            self.assertEqual(d['stats']['Search calls'],6)
            self.assertEqual(d['findings'][0]['status'],'supported')

    def test_api_parsing(self):
        resp=Mock(status_code=200)
        resp.json.return_value={'candidates':[{'content':{'parts':[{'text':'{"answer":"yes"}'}]}}]}
        with patch.object(r.httpx,'post',return_value=resp):
            self.assertEqual(r.gemini('test',{},[])['answer'],'yes')
            resp.json.return_value={'results':[{'url':'https://example.org','content':'example'}]}
            self.assertEqual(r.web('test')[0]['text'],'example')

    def test_pdf(self):
        p = dict(q,mode='PDF',team=json.dumps(r.plan('fraud','Quick',False)))
        with open('tests/sample.pdf','rb') as f:
            reply=client.post('/research',data=p,files={'files':('sample.pdf',f)})
        self.assertIn('sample.pdf',reply.text)
        self.assertIn('event: done',reply.text)
        self.assertIn('p. 2',reply.text)

    def test_pdf_overview(self):
        p = dict(q,mode='PDF',topic='whats this pdf about')
        p['team'] = json.dumps(client.post('/plan',json=p).json())
        with open('tests/sample.pdf','rb') as f, patch.object(r,'rank',side_effect=AssertionError):
            reply=client.post('/research',data=p,files={'files':('sample.pdf',f)})
        report=json.loads(reply.text.split('event: done\ndata: ')[-1])
        self.assertIn('p. 1',report['report'])
        self.assertIn('p. 2',report['report'])
        self.assertIn('[1]',client.post('/reports/'+report['id']+'/ask',json={'topic':'Summarize this PDF'}).json()['answer'])
        self.assertFalse(r.overview('What is the precision of this model?'))

    def test_temporary_503(self):
        bad=Mock(status_code=503)
        ok=Mock(status_code=200)
        with patch.object(r.httpx,'post',side_effect=[bad,bad,ok]),patch.object(r.time,'sleep') as sleep:
            self.assertIs(r.request_model('fake'),ok)
            self.assertEqual(sleep.call_count,2)

    def test_unavailable_shows_sources(self):
        with patch.object(r,'GEM','test'),patch.object(r,'TAV','test'),patch.object(main,'CODE','test'),patch.dict(os.environ,LIVE_ACCESS_CODE='test'),patch.object(r.httpx,'post',return_value=Mock(status_code=503)) as send,patch.object(r.time,'sleep'),patch.object(r,'web',return_value=[dict(title='source',url='https://example.org',text='Fraud detection needs evaluation.')]):
            client.headers['x-code']='test'
            d=run(mode='Web')
            self.assertEqual(send.call_count,4)
            self.assertFalse(d['generated'])
            self.assertIn('503',d['warnings'][0])
            self.assertEqual(d['findings'][0]['status'],'extract')
            self.assertIn('query',d['docs'][0])

    def test_no_overlap(self):
        docs=[{'text':'Dogs and cats'}]
        self.assertIn('context only',r.rank('Physics',docs,1)[0]['why'])

    def test_hybrid(self):
        with patch.object(r,'web',return_value=[dict(title='Online',url='https://example.org',text='Fraud report')]):
            a=r.Analyst(name='A',role='Review',affiliation='Team',description='fraud')
            d=r.run('fraud','Hybrid','Quick',[a],[dict(title='Example p. 1',url='',text='Document example')],lambda *args:None)
            self.assertEqual(len(d['docs']),2)
            self.assertEqual(len(d['queries']),1)
