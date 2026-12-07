"""Fixed facts of the two supported Full Rounds labs.

To add a lab, add an entry here; timing fields are explained in round_schedule.py.
"""
from .round_schedule import apply_timing

DEFAULT = 'full_rounds'
DEFAULT_SLOTS = {'1': 'full_rounds', '2': 'full_rounds_crypto'}
SLOT_TICKS = 10
POOL_MAX_TEAMS = 10
POOL_MIN_TEAMS = 2
POOL_DEFAULT_ACTIVE = 4
POOL_TEAMS = {f'10.90.0.{10 + index}': f'team{index}'
              for index in range(1, POOL_MAX_TEAMS + 1)}
POOL_DEFAULT_ACTIVE_NAMES = tuple(f'team{index}' for index in range(1, POOL_DEFAULT_ACTIVE + 1))
# Tạm rút ngắn để BTC cấu hình thử; khi sẵn sàng thi đổi lại thành 600.
PREVIEW_SECONDS = 60
PROFILES = {}


PROFILES['full_rounds'] = {
    'title': 'Full Rounds Web, Pwn & Rev',
    'prefix': '/checkers/full_rounds/',
    'tasks': ('csrf', 'path_traversal', 'jwt', 'backup',
              'veighty_machinery', 'treasury', 'string_cheese'),
    'teams': POOL_TEAMS,
    'hosts': list(POOL_TEAMS.values()),
    'default_active_teams': POOL_DEFAULT_ACTIVE_NAMES,
    'create_teams': True,
    'flag_template': 'MekoDataCTF{{{body}}}',
    'round_time': 300,
    'ticks_per_round': 10,
    'check_seconds': 30,
    'drain_ticks': 0,
    'probe_seconds': 30,
    'preview_seconds': PREVIEW_SECONDS,
    'next_lab': 'full_rounds_crypto',
}

PROFILES['full_rounds_crypto'] = {
    **PROFILES['full_rounds'],
    'title': 'Full Rounds Crypto',
    'prefix': '/checkers/full_rounds_crypto/',
    'tasks': ('curveball', 'padding_oracle', 'rsa_broadcast'),
    'flag_template': 'MekoDataCTF{{{hexbody}}}',
    'preview_seconds': PREVIEW_SECONDS,
    # Cùng Web: CHECK chức năng mỗi ~30s; mỗi lần lỗi trừ 0.01 trên tối đa 0.10 SLA của tick.
    'probe_seconds': 30,
    # Checker dùng tick và epoch để nhận diện cờ của phiên thi hiện tại.
    'seed_with_tick': True,
    'uses_competition_epoch': True,
    'round': 2,
    'tick_offset': PROFILES['full_rounds']['ticks_per_round'],
    'first_lab': 'full_rounds',
}
PROFILES['full_rounds_crypto'].pop('next_lab')


def transition_delay(lab, state, now):
    """Seconds left before the next lab may use the shared sandbox."""
    if state.get('lab') != lab['previous_lab'] or state.get('finished_at') is None:
        raise ValueError(get(lab['previous_lab'])['title'] + ' phải kết thúc trước khi chuyển sang ' + lab['title'] + '.')
    return max(0, state['finished_at'] + lab['intermission_seconds'] - now)


def get(name):
    if not isinstance(name, str) or name not in PROFILES:
        raise ValueError('Lab không được hỗ trợ: ' + str(name))
    return PROFILES[name]


def for_slot(name, slot, timing=None):
    settings = apply_timing({**get(name), 'round': slot,
            'ticks_per_round': SLOT_TICKS, 'round_time': 300, 'preview_seconds': PREVIEW_SECONDS,
            'check_seconds': 30, 'drain_ticks': 0}, timing)
    return {**settings, 'tick_offset': (slot - 1) * settings['ticks_per_round']}
