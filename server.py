"""Dependency-free HTTP service. Optional live Flagsmith reads via SDK REST API."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import os, json, sys, base64, hmac
from agent import investigate_incident, create_plan, approve_plan, apply_plan, model_assisted_explanation
from proof import proof_report
from flagsmith_capture import capture_flags
from history import save as save_capture, list_history, get_capture
from adapter import analyze_scenario
import scenarios
from adapter import AdapterError
from engine import DEFAULT_FLAGS, record, complete_investigation, validate_flags, checkout, BASELINE, create_regression_test

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
CURRENT={"snapshot":record(DEFAULT_FLAGS)}
BIND={'host':'127.0.0.1'}

def flagsmith_status():
    base=os.getenv('FLAGSMITH_API_BASE','http://localhost:8000/api/v1').rstrip('/')
    root=base.split('/api/')[0]
    configured=bool(os.getenv('FLAGSMITH_ENVIRONMENT_KEY'))
    reachable=False
    try:
        import urllib.request
        urllib.request.urlopen(root+'/health',timeout=1.2).read(1);reachable=True
    except Exception:pass
    return {'configured':configured,'reachable':reachable,'base':base}

def custom_allowed():
    return os.getenv('ROOTNOTE_ALLOW_CUSTOM')=='1' or BIND['host'] in ('127.0.0.1','localhost','::1')


def read_flagsmith():
    identity=os.getenv('FLAGSMITH_IDENTITY','demo-customer-17')
    flags=capture_flags(identity,DEFAULT_FLAGS)
    return record(validate_flags(flags),source='flagsmith-selfhosted',identity=identity)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(WEB),**kwargs)
    def auth_ok(self):
        password=os.getenv('ROOTNOTE_ACCESS_PASSWORD','')
        if not password:return True
        auth=self.headers.get('Authorization','')
        try:
            scheme,encoded=auth.split(' ',1)
            raw=base64.b64decode(encoded,validate=True).decode('utf-8')
            _,given=raw.split(':',1)
            return scheme.lower()=='basic' and hmac.compare_digest(given,password)
        except (ValueError,UnicodeDecodeError):return False

    def guard(self,method):
        if not self.auth_ok():
            self.send_response(401)
            self.send_header('WWW-Authenticate','Basic realm="Rootnote private workspace"')
            self.send_header('Content-Length','0')
            self.end_headers()
            return False
        if method=='POST':
            origin=self.headers.get('Origin')
            if origin:
                from urllib.parse import urlsplit
                try:
                    target=urlsplit(origin)
                    host=self.headers.get('Host','')
                    if target.netloc!=host or target.scheme not in ('http','https'):
                        self.sendjson({'error':'Cross-origin mutation rejected'},403);return False
                except ValueError:
                    self.sendjson({'error':'Invalid origin'},403);return False
        return True

    def sendjson(self,data,code=200):
        body=json.dumps(data,indent=2).encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if not self.guard("GET"):return
        path=urlparse(self.path).path
        if path in ('/app','/app/'):
            self.path='/app.html'
            return super().do_GET()
        if path=='/api/scenarios':return self.sendjson({'scenarios':scenarios.list_all()})
        if path.startswith('/api/scenarios/'):
            parts=path.split('/')[3:]
            try:
                sid=parts[0]
                if len(parts)==1:return self.sendjson(scenarios.get(sid))
                if parts[1]=='analyze':return self.sendjson(scenarios.analyze(sid))
                if parts[1]=='regression-test':
                    raw=scenarios.regression(sid).encode('utf-8')
                    self.send_response(200)
                    self.send_header('Content-Type','text/x-python; charset=utf-8')
                    self.send_header('Content-Disposition',f'attachment; filename=regression_{sid.replace("-","_")}.py')
                    self.send_header('Content-Length',str(len(raw)))
                    self.end_headers()
                    return self.wfile.write(raw)
            except KeyError:return self.sendjson({'error':'Unknown scenario'},404)
            except (AdapterError,ValueError) as e:return self.sendjson({'error':str(e)},400)
            except Exception as e:return self.sendjson({'error':str(e)},500)
            return self.sendjson({'error':'Unknown endpoint'},404)
        if path=='/api/health':return self.sendjson({'ok':True,'live_configured':bool(os.getenv('FLAGSMITH_ENVIRONMENT_KEY')),'version':'0.6.0','live_writes_enabled':os.getenv('ROOTNOTE_ALLOW_LIVE_WRITES')=='1','custom_commands':custom_allowed(),'flagsmith':flagsmith_status()})
        if path=='/api/snapshot':return self.sendjson(CURRENT['snapshot'])
        if path=='/api/history':return self.sendjson({'captures':list_history()})
        if path.startswith('/api/history/'):
            try: item=get_capture(int(path.rsplit('/',1)[1]))
            except ValueError:return self.sendjson({'error':'Invalid capture id'},400)
            return self.sendjson(item,200) if item else self.sendjson({'error':'Not found'},404)
        if path=='/api/investigate':return self.sendjson(complete_investigation(CURRENT['snapshot']))
        if path=='/api/regression-test':
            content=create_regression_test(CURRENT['snapshot'])
            raw=content.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type','text/x-python; charset=utf-8')
            self.send_header('Content-Disposition','attachment; filename=incident_regression.py')
            self.send_header('Content-Length',str(len(raw)))
            self.end_headers()
            return self.wfile.write(raw)
        if path=='/api/proof':return self.sendjson(proof_report(CURRENT['snapshot']))
        if path=='/api/external-proof':
            try:return self.sendjson(analyze_scenario(ROOT/'adapters'/'checkout.json'))
            except Exception as e:return self.sendjson({'error':str(e)},500)
        if path=='/api/agent-investigate':return self.sendjson(investigate_incident(CURRENT['snapshot']))
        if path=='/api/agent-model':
            try:return self.sendjson(model_assisted_explanation(CURRENT['snapshot']))
            except Exception as e:return self.sendjson({'error':'Local Ollama unavailable or returned invalid verified choice: '+str(e)},503)
        if path=='/api/baseline':return self.sendjson({'flags':BASELINE,'result':checkout(BASELINE)})
        return super().do_GET()
    def do_POST(self):
        if not self.guard("POST"):return
        path=urlparse(self.path).path
        try:
            if path in ('/api/detect/flagsmith','/api/detect/code'):
                length=int(self.headers.get('Content-Length','0'))
                if length>5000 or length<2:raise ValueError('Invalid payload')
                data=json.loads(self.rfile.read(length))
                if path.endswith('/flagsmith'):
                    h,f=data.get('healthy_identity'),data.get('failing_identity')
                    if not (isinstance(h,str) and isinstance(f,str) and h.strip() and f.strip() and len(h)<200 and len(f)<200):raise ValueError('Give both a healthy and a failing identity')
                    return self.sendjson(scenarios.detect_flagsmith(h.strip(),f.strip()))
                return self.sendjson(scenarios.detect_code(data.get('path',''),allow=custom_allowed()))
            if path=='/api/scenarios' or path.startswith('/api/scenarios/'):
                length=int(self.headers.get('Content-Length','0'))
                if length>20000 or length<0:raise ValueError('Invalid payload length')
                data=json.loads(self.rfile.read(length) or b'{}')
                parts=path.split('/')[3:]
                if not parts:return self.sendjson(scenarios.save(data,allow_commands=custom_allowed()),201)
                sid,action=parts[0],(parts[1] if len(parts)>1 else '')
                if action=='run':return self.sendjson(scenarios.run_once(sid,data.get('flags')))
                if action=='analyze':
                    h,f=data.get('healthy_identity'),data.get('failing_identity')
                    if h or f:
                        if not (isinstance(h,str) and isinstance(f,str) and h.strip() and f.strip() and len(h)<200 and len(f)<200):raise ValueError('Give both a healthy and a failing identity')
                        return self.sendjson(scenarios.analyze(sid,(h.strip(),f.strip())))
                    return self.sendjson(scenarios.analyze(sid))
                if action=='delete':
                    scenarios.delete(sid);return self.sendjson({'deleted':sid})
                return self.sendjson({'error':'Unknown endpoint'},404)
            if path in ('/api/agent-plan','/api/agent-approve','/api/agent-apply'):
                length=int(self.headers.get('Content-Length','0'))
                if length>3000 or length<2: raise ValueError('Invalid payload')
                data=json.loads(self.rfile.read(length))
                if path=='/api/agent-plan':
                    live=bool(data.get('live',False))
                    if live and CURRENT['snapshot']['source']!='flagsmith-selfhosted':
                        raise ValueError('Capture live Flagsmith before requesting a live write')
                    return self.sendjson(create_plan(CURRENT['snapshot'],live=live))
                if path=='/api/agent-approve':return self.sendjson(approve_plan(data['plan_id'], CURRENT['snapshot']))
                answer=apply_plan(data['plan_id'],CURRENT['snapshot'])
                CURRENT['snapshot']=answer['snapshot']
                save_capture(CURRENT['snapshot'])
                return self.sendjson(answer)
            if path=='/api/capture-live':
                snapshot=read_flagsmith()
            elif path=='/api/capture-demo':
                snapshot=record(DEFAULT_FLAGS)
            elif path=='/api/capture-custom':
                length=int(self.headers.get('Content-Length','0'))
                if length>10000 or length<1:raise ValueError('Invalid payload length')
                req=json.loads(self.rfile.read(length))
                snapshot=record(validate_flags(req['flags']),source='manual-test')
            else:return self.sendjson({'error':'Unknown endpoint'},404)
            CURRENT['snapshot']=snapshot
            save_capture(snapshot)
            return self.sendjson({'snapshot':snapshot,'analysis':complete_investigation(snapshot)})
        except KeyError:return self.sendjson({'error':'Unknown scenario'},404)
        except Exception as e:return self.sendjson({'error':str(e)},400)

if __name__=='__main__':
    port=int(os.getenv('PORT',8765))
    host=os.getenv('ROOTNOTE_HOST','127.0.0.1')
    BIND['host']=host
    if host not in ('127.0.0.1','localhost','::1') and not os.getenv('ROOTNOTE_ACCESS_PASSWORD'):
        raise SystemExit('Refusing public network binding without ROOTNOTE_ACCESS_PASSWORD')
    print(f'Rootnote listening on {host}:{port} (demo mode is explicit; HTTPS reverse proxy required for remote access)')
    ThreadingHTTPServer((host,port),Handler).serve_forever()
