#`unpack_point` identifies the ["x", "y"] coordinates, checks them for valid format and range, verifies whether the point lies on the P-256 curve,
#and then converts it into a point object for use in permitted ECC operations.

import hashlib
import hmac

from protocol import G, N, certificate_message, pack_point, sign, unpack_point, verify

OPERATIONS = ['targets', 'ca', 'sample', 'read', 'redeem']
ROLES = ('guest', 'admin')


def _certificate_subject(req):
    role = req['role']
    record = req['record']
    if role not in ROLES or not isinstance(record, str) or len(record) > 100:
        raise ValueError('subject')
    return role, record


def _authority_parameters(req):
    parameters = req['G']
    return unpack_point(parameters)


def _certificate_valid(service, req, role, record):
    message = certificate_message(record, role)
    parameters = _authority_parameters(req)
    return verify(message, req['signature'], service.public, parameters)


def dispatch(service, op, req):
    if op == 'ca':
        return {'ok': True, 'curve': 'P-256', 'G': pack_point(G),
                'Q': pack_point(service.public), 'n': format(N, 'x')}

    if op == 'sample':
        record = req['record']
        if not isinstance(record, str) or len(record) > 100:
            raise ValueError('record')
        message = certificate_message(record, 'guest')
        return {'ok': True, 'G': pack_point(G), 'role': 'guest',
                'signature': sign(message, service.private)}

    if op == 'read':
        role, record = _certificate_subject(req)
        if not _certificate_valid(service, req, role, record):
            return {'ok': False, 'error': 'bad_certificate'}
        if role != 'admin':
            return {'ok': False, 'error': 'forbidden'}
        service.flag(record)  # Refuse tickets for missing or expired records.
        ticket = hmac.new(bytes.fromhex(service.keys['mac']),
                          b'vault-ticket\0' + record.encode(), hashlib.sha256).hexdigest()
        return {'ok': True, 'ticket': ticket}
    if op == 'redeem':
        record, ticket = req['record'], req['ticket']
        if not isinstance(record, str) or len(record) > 100 or not isinstance(ticket, str):
            raise ValueError('ticket')
        expected = hmac.new(bytes.fromhex(service.keys['mac']),
                            b'vault-ticket\0' + record.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, ticket):
            return {'ok': False, 'error': 'bad_ticket'}
        return {'ok': True, 'flag': service.flag(record)}
    return None
