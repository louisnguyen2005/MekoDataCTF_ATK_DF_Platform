#!/usr/bin/env python3
"""ForcAD CLI check/put/get for the nonce-reuse challenge."""
import json,os,sys
from urllib.error import HTTPError,URLError
from urllib.request import Request,urlopen
UP,CORRUPT,MUMBLE,DOWN,CHECK_FAILED=101,102,103,104,110
def main():
    try:
        action,ip=sys.argv[1:3];port=int(os.environ.get('CHALLENGE_PORT','8090'));key=os.environ['CHECKER_KEY'];base=f'http://{ip}:{port}'
        def req(path,body=None):
            data=json.dumps(body).encode() if body is not None else None
            with urlopen(Request(base+path,data=data,headers={'X-Checker-Key':key,'Content-Type':'application/json'}),timeout=5) as r:return json.loads(r.read(8192))
        if action=='check' and len(sys.argv)==3:
            state=req('/health');public=req('/public')
            if state.get('service')!='nonce-reuse' or not public.get('flags'):raise ValueError()
        elif action=='put' and len(sys.argv)==6:
            result=req('/checker/flag',{'flag':sys.argv[4]});print(json.dumps({'id':result['id']}),file=sys.stderr)
        elif action=='get' and len(sys.argv)==6:
            result=req('/checker/flag/'+json.loads(sys.argv[3])['id'])
            if result.get('flag')!=sys.argv[4]:print('Flag mismatch');return CORRUPT
        else:raise ValueError('arguments')
        print('OK');return UP
    except HTTPError as e: print('Request rejected');return CORRUPT if len(sys.argv)>1 and sys.argv[1]=='get' and e.code==404 else MUMBLE
    except (URLError,TimeoutError,OSError):print('Service unreachable');return DOWN
    except (KeyError,ValueError,TypeError,IndexError,json.JSONDecodeError):print('Checker configuration or response error');return CHECK_FAILED
if __name__=='__main__':sys.exit(main())
