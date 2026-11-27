
# ==================== 管理员权限（env 管理员优先） ====================

def test_env_admin_gets_all_permissions_even_with_legacy_managers_json(monkeypatch):
    from routes import admin

    # 模拟服务器上的旧 managers.json：ThomasGan 只有旧权限，没有新加的 manage_polls
    monkeypatch.setattr(admin, '_read_managers', lambda: {
        'ThomasGan': {'permissions': [{'name': 'view_log'}]}
    })
    monkeypatch.setattr(admin.settings, 'ADMIN_USERNAME', 'ThomasGan', raising=False)
    monkeypatch.setattr(admin.settings, 'ADMIN_PASSWORD', 'test-password', raising=False)

    permissions = admin.get_admin_user_permissions('ThomasGan')
    names = {permission['name'] for permission in permissions}
    assert 'view_log' in names
    assert 'manage_wall_message' in names
    assert 'manage_polls' in names


def test_legacy_manager_permissions_still_work_when_not_env_admin(monkeypatch):
    from routes import admin

    monkeypatch.setattr(admin, '_read_managers', lambda: {
        'legacy-admin': {'permissions': [{'name': 'view_log'}]}
    })
    monkeypatch.setattr(admin.settings, 'ADMIN_USERNAME', 'ThomasGan', raising=False)
    monkeypatch.setattr(admin.settings, 'ADMIN_PASSWORD', 'test-password', raising=False)

    assert admin.get_admin_user_permissions('legacy-admin') == [{'name': 'view_log'}]
