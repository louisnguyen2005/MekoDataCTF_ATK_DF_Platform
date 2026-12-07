"""Three independent RSA recipients reuse e=3 for the same unpadded message.

The player receives only public moduli and ciphertexts. ForcAD stores the
per-tick flag separately; the public bundle is computed from that current flag.
"""
import json
from math import gcd

try:
    from Crypto.Util.number import getPrime
except ModuleNotFoundError:
    from Cryptodome.Util.number import getPrime

OPERATIONS = ['targets', 'sample', 'bundle']
SAMPLE = b'Meko RSA sample'


def _moduli(service):
    saved = service.keys.get('rsa_moduli')
    if saved:
        return [int(value, 16) for value in json.loads(saved)]
    values = []
    while len(values) < 3:
        p, q = getPrime(256), getPrime(256)
        if (p - 1) % 3 == 0 or (q - 1) % 3 == 0:
            continue
        n = p * q
        if all(gcd(n, previous) == 1 for previous in values):
            values.append(n)
    encoded = json.dumps([format(n, 'x') for n in values])
    with service.connect() as db:
        db.execute('INSERT OR IGNORE INTO secrets VALUES (?,?)', ('rsa_moduli', encoded))
        saved = db.execute('SELECT value FROM secrets WHERE key=?', ('rsa_moduli',)).fetchone()[0]
    service.keys['rsa_moduli'] = saved
    return [int(value, 16) for value in json.loads(saved)]


def _encrypt(service, message):
    value = int.from_bytes(message, 'big')
    moduli = _moduli(service)
    if value >= min(moduli):
        raise ValueError('message too large')
    return {'ok': True, 'e': 3, 'moduli': [format(n, 'x') for n in moduli],
            'ciphertexts': [format(pow(value, 3, n), 'x') for n in moduli]}


def dispatch(service, op, req):
    if op == 'sample':
        return _encrypt(service, SAMPLE)
    if op == 'bundle':
        return _encrypt(service, service.flag(req['record']).encode('ascii'))
    return None
