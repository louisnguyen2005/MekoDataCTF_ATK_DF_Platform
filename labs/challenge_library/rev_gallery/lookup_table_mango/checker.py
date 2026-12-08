#!/usr/bin/env python3
"""ForcAD checker for one isolated TCP challenge and its flagd sidecar."""
import json, os, socket, sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
UP,CORRUPT,MUMBLE,DOWN,CHECK_FAILED=101,102,103,104,110

def api(ip, path, key, body=None):
    data=json.dumps(body).encode() if body is not None else None
    req=Request(f"http://{ip}:{int(os.environ.get('FLAGD_PORT','31338'))}{path}",data=data,
                method='POST' if data else 'GET',headers={'Content-Type':'application/json','X-Checker-Key':key})
    with urlopen(req,timeout=5) as r: return json.loads(r.read(4096))

def main():
    try:
        action,ip=sys.argv[1:3]; key=os.environ['CHECKER_KEY']
        if len(key)<24: raise ValueError('weak checker key')
        if action=='check' and len(sys.argv)==3:
            with socket.create_connection((ip,int(os.environ.get('CHALLENGE_PORT',31339))),timeout=4) as s:
                s.settimeout(2); s.recv(1024)
        elif action=='put' and len(sys.argv)==6:
            result=api(ip,'/checker/flags',key,{'flag':sys.argv[4]})
            print(json.dumps({'id':result['id']}),file=sys.stderr)
        elif action=='get' and len(sys.argv)==6:
            locator=json.loads(sys.argv[3]); result=api(ip,'/checker/flags/'+locator['id'],key)
            if result.get('flag')!=sys.argv[4]: return CORRUPT
        else: raise ValueError('bad arguments')
        print('OK'); return UP
    except HTTPError as e: return CORRUPT if len(sys.argv)>1 and sys.argv[1]=='get' and e.code==404 else MUMBLE
    except (URLError,TimeoutError,ConnectionError,OSError): return DOWN
    except (KeyError,ValueError,TypeError,IndexError,json.JSONDecodeError): return CHECK_FAILED
if __name__=='__main__': sys.exit(main())
