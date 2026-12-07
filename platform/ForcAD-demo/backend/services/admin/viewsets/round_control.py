from flask import jsonify, request

from lib.storage import round_control
from .authentication import check_session
from .utils import abort_with_error


def round_control_status():
    check_session()
    round_control.ensure_table()
    from lib.storage import competition
    state = competition.state()
    profile = competition.profile(state)
    running = round_control.get_enabled()
    slots = {slot: {'lab': row['lab'], 'phase': row['phase']}
             for slot, row in competition.slot_states(state).items()}
    return jsonify({'running': running, 'round1': state, 'slots': slots,
                    'can_configure_slots': not running and competition.slot_can_configure(state),
                    'can_start_slot': bool(slots) and not running and competition.slot_can_start(state),
                    'default_slots': competition.lab_profile.DEFAULT_SLOTS,
                    'labs': {lab: settings['title'] for lab, settings in competition.lab_profile.PROFILES.items()},
                    # Bài chuẩn bị trực tiếp được (không phải bài nối sau first_lab/previous_lab) — nút "Chuẩn bị" tự sinh từ đây.
                    'prepare_labs': {lab: {'title': settings['title'], 'tasks': list(settings['tasks'])}
                                     for lab, settings in competition.lab_profile.PROFILES.items()
                                     if 'first_lab' not in settings and 'previous_lab' not in settings},
                    'next_lab_title': (competition.lab_profile.PROFILES[profile['next_lab']]['title']
                                       if not slots and profile.get('next_lab') in competition.lab_profile.PROFILES else None),
                    'timing': competition.timing_settings(state),
                    'timing_defaults': competition.round_schedule.DEFAULT_TIMING,
                    'can_configure_timing': not running and competition.can_configure_timing(state),
                    'ticks_per_round': profile['ticks_per_round'],
                    'display_tick': state['tick'] - profile.get('tick_offset', 0),
                    'preview_seconds': profile.get('preview_seconds', 0),
                    'next_lab': None if slots else profile.get('next_lab')})


def pool_roster():
    check_session()
    round_control.ensure_table()
    from lib import storage
    from lib.storage import competition, lab_profile
    lifecycle = competition.state()
    running = round_control.get_enabled()
    teams = storage.teams.get_all_teams()
    by_ip = {}
    for team in teams:
        by_ip.setdefault(team.ip, []).append(team)
    pool = []
    for ip, name in lab_profile.POOL_TEAMS.items():
        matches = by_ip.get(ip, [])
        team = matches[0] if len(matches) == 1 else None
        pool.append({'name': name, 'ip': ip, 'id': team.id if team else None,
                     'active': bool(team and team.active), 'registered': team is not None,
                     'duplicate': len(matches) > 1})
    active_count = sum(1 for row in pool if row['active'])
    reason = _pool_change_reason(lifecycle, running)
    if any(team.active and team.ip not in lab_profile.POOL_TEAMS for team in teams):
        reason = 'Có đội ngoài pool đang hoạt động. Hãy chuẩn bị lại cấu hình pool trước.'
    return jsonify({'teams': pool, 'active_count': active_count,
                    'min_teams': lab_profile.POOL_MIN_TEAMS, 'max_teams': lab_profile.POOL_MAX_TEAMS,
                    'default_teams': lab_profile.POOL_DEFAULT_ACTIVE,
                    'can_change': not reason, 'reason': reason,
                    'phase': lifecycle['phase'], 'running': running})


def _pool_change_reason(lifecycle, running):
    from lib.storage import lab_profile, utils
    if running:
        return 'Dừng cuộc thi trước khi thay đổi đội trong pool.'
    if lifecycle['phase'] not in ('ready', 'archived'):
        return 'Chỉ thay đổi đội khi round ở trạng thái sẵn sàng hoặc đã lưu hồ sơ.'
    if lifecycle['phase'] == 'ready':
        if lifecycle['tick'] != 0 or lifecycle.get('deadline') is not None:
            return 'Hãy lưu hồ sơ cuộc thi trước khi thay đổi đội.'
        with utils.db_cursor() as (_, c):
            c.execute('SELECT EXISTS(SELECT 1 FROM Flags)')
            if c.fetchone()[0]:
                return 'Hãy lưu hồ sơ cuộc thi trước khi thay đổi đội.'
    if len(lab_profile.POOL_TEAMS) != lab_profile.POOL_MAX_TEAMS:
        return 'Cấu hình pool không khớp giới hạn đội.'
    return ''


def pool_roster_update():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if (not isinstance(data, dict) or set(data) != {'name', 'active'}
            or not isinstance(data.get('name'), str) or type(data.get('active')) is not bool):
        abort_with_error('Expected a team name and boolean active', 400)
    from lib import storage
    from lib.helpers import events
    from lib.storage import competition, lab_profile
    name = data['name']
    if name not in lab_profile.POOL_TEAMS.values():
        abort_with_error('Team is outside the configured pool', 400)
    changed = False
    try:
        round_control.ensure_table()
        with competition.lifecycle_lock():
            with storage.utils.db_cursor(dict_cursor=True) as (conn, c):
                try:
                    c.execute('SELECT enabled,resetting FROM MekodataRoundControl WHERE id=1 FOR UPDATE')
                    gate = c.fetchone()
                    c.execute('SELECT * FROM MekodataRound1 WHERE id=1 FOR UPDATE')
                    lifecycle = dict(c.fetchone())
                    running = bool(gate['enabled'] or gate['resetting'])
                    reason = _pool_change_reason(lifecycle, running)
                    if reason:
                        raise ValueError(reason)
                    all_teams = storage.teams.get_all_teams()
                    if any(row.active and row.ip not in lab_profile.POOL_TEAMS for row in all_teams):
                        raise ValueError('Có đội ngoài pool đang hoạt động. Hãy chuẩn bị lại cấu hình pool trước.')
                    ip = next(ip for ip, slot_name in lab_profile.POOL_TEAMS.items() if slot_name == name)
                    matches = [team for team in all_teams if team.ip == ip]
                    if len(matches) != 1:
                        raise ValueError(f'{name} chưa được đăng ký trong ForcAD. Hãy chuẩn bị pool trước.')
                    team = matches[0]
                    if team.active != data['active']:
                        registered = [row for row in all_teams
                                      if row.ip in lab_profile.POOL_TEAMS and row.active]
                        next_count = len(registered) + (1 if data['active'] else -1)
                        if next_count < lab_profile.POOL_MIN_TEAMS:
                            raise ValueError(f'Pool cần giữ ít nhất {lab_profile.POOL_MIN_TEAMS} đội hoạt động.')
                        if next_count > lab_profile.POOL_MAX_TEAMS:
                            raise ValueError(f'Pool chỉ hỗ trợ tối đa {lab_profile.POOL_MAX_TEAMS} đội.')
                        team.active = data['active']
                        storage.teams.update_team(team)
                        changed = True
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    if changed:
        events.init_scoreboard()
    return pool_roster()


def round_timing_update():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if (not isinstance(data, dict) or not {'timing', 'expected'} <= set(data)
            or set(data) - {'timing', 'expected', 'archive_id'}
            or (data.get('archive_id') is not None and not isinstance(data['archive_id'], str))):
        abort_with_error('Expected timing and expected', 400)
    from lib.storage import competition
    round_control.ensure_table()
    try:
        competition.round_schedule.validate_timing(data['timing'])
    except ValueError as exc:
        abort_with_error(str(exc), 400)
    try:
        timing = competition.configure_timing(data['timing'], data['expected'], data.get('archive_id'))
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'timing': timing, 'previous_archive_id': data.get('archive_id')})


def round_slots_update():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) not in ({'labs'}, {'slot'}):
        abort_with_error('Expected labs or slot', 400)
    from lib.storage import competition
    round_control.ensure_table()
    try:
        if 'labs' in data:
            competition.configure_slots(data['labs'])
        else:
            competition.start_slot(data['slot'])
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'running': round_control.get_enabled()})


def round1_prepare():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True) or {}
    if data.get('confirm') != 'PREPARE ROUND1':
        abort_with_error('Preparation confirmation required', 400)
    from lib.storage import competition
    try:
        with competition.lifecycle_lock():
            competition.prepare(data.get('lab', 'round1'))
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'status': 'prepared', 'running': False})


def round1_archive():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    if (request.get_json(silent=True) or {}).get('confirm') != 'ARCHIVE ROUND1':
        abort_with_error('Archive confirmation required', 400)
    from lib.storage import competition
    try:
        with competition.lifecycle_lock():
            archive_id = competition.archive_competition()
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'status': 'archived', 'archive_id': archive_id})


def round1_restart():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    confirmation = (request.get_json(silent=True) or {}).get('confirm')
    if confirmation not in ('RESTART ROUND1', 'END COMPETITION'):
        abort_with_error('Restart confirmation required', 400)
    from lib.storage import competition
    try:
        with competition.lifecycle_lock():
            archive_id = competition.restart_competition(cleanup_web=confirmation == 'END COMPETITION')
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'status': 'ready', 'archive_id': archive_id, 'round': 0, 'running': False})


def round1_archive_download(archive_id):
    check_session()
    from flask import make_response
    from lib.storage import competition
    archive = competition.get_archive(archive_id)
    if not archive:
        abort_with_error('Archive not found', 404)
    response = make_response(jsonify(archive))
    response.headers['Content-Disposition'] = 'attachment; filename="round1-archive-' + archive_id + '.json"'
    response.headers['Cache-Control'] = 'no-store'
    return response


def battle_report_download(archive_id=None):
    check_session()
    from flask import make_response
    from lib.storage import competition, battle_log
    if archive_id:
        archive = competition.get_archive(archive_id)
        if not archive:
            abort_with_error('Archive not found', 404)
        tables = archive['snapshot']['tables']
    else:
        tables = battle_log.read_live()
        lifecycle = (tables.get('MekodataRound1') or [{}])[0]
        if lifecycle.get('phase') not in ('finished', 'archived', 'recreating'):
            abort_with_error('Hồ sơ tải được khi kết thúc hoặc đóng và lưu cuộc thi.', 409)
        # Archived reports must remain immutable even after rejected late requests.
        if lifecycle.get('archive_id'):
            archive_id = lifecycle['archive_id']
            archive = competition.get_archive(archive_id)
            if not archive:
                abort_with_error('Archive not found', 404)
            tables = archive['snapshot']['tables']
    report = battle_log.build_report(tables, archive_id)
    response = make_response(jsonify(report))
    # Only a fixed filename: archive_id comes from a URL parameter.
    response.headers['Content-Disposition'] = 'attachment; filename="battle-report.json"'
    response.headers['Cache-Control'] = 'no-store'
    return response


def round1_recreate():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get('confirm') != 'RECREATE ROUND1':
        abort_with_error('Recreate confirmation required', 400)
    from lib.storage import competition
    try:
        with competition.lifecycle_lock():
            competition.recreate_from_archive(data.get('archive_id'), data.get('verified_hosts'))
    except ValueError as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'status': 'ready', 'round': 0, 'running': False})


def round_control_update():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('running')) is not bool:
        abort_with_error('Expected boolean running', 400)
    round_control.ensure_table()
    try:
        round_control.set_enabled(data['running'])
    except round_control.ResetUnavailable as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'running': round_control.get_enabled()})


def round_control_reset():
    check_session()
    if request.headers.get('Origin') != request.host_url.rstrip('/'):
        abort_with_error('Invalid origin', 403)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get('confirm') != 'RESET':
        abort_with_error('Reset confirmation required', 400)
    try:
        round_control.reset_health_demo()
    except round_control.ResetUnavailable as exc:
        abort_with_error(str(exc), 409)
    return jsonify({'round': 0, 'running': False})


def arena_data():
    check_session()
    from lib.storage import utils
    with utils.db_cursor(dict_cursor=True) as (_, c):
        c.execute("SELECT tt.team_id,t.name AS team,k.name AS service,tt.status,tt.checks,tt.checks_passed FROM TeamTasks tt JOIN Teams t ON t.id=tt.team_id JOIN Tasks k ON k.id=tt.task_id WHERE t.active AND k.active ORDER BY t.name,k.name")
        services=[dict(r) for r in c.fetchall()]
        c.execute("SELECT f.id AS capture_flag_id,s.attacker_id,f.team_id AS victim_id,a.name AS attacker,v.name AS victim,k.name AS service,f.round AS tick,s.submit_time FROM StolenFlags s JOIN Flags f ON f.id=s.flag_id JOIN Teams a ON a.id=s.attacker_id JOIN Teams v ON v.id=f.team_id JOIN Tasks k ON k.id=f.task_id ORDER BY s.submit_time DESC,f.id DESC,s.attacker_id LIMIT 50")
        captures=[dict(r) for r in c.fetchall()]
        c.execute("SELECT l.team_id,t.name AS team,l.tick,l.status,l.points::float AS points FROM MekodataSLA l JOIN Teams t ON t.id=l.team_id ORDER BY l.tick DESC,t.name LIMIT 120")
        checks=[dict(r) for r in c.fetchall()]
    response=jsonify({'services':services,'captures':captures,'checks':checks})
    response.headers['Cache-Control']='no-store'
    return response
