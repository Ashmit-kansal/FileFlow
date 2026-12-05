def test_postgres_urls_use_psycopg_driver():
    from backend.app.db import normalize_database_url

    assert normalize_database_url('postgres://user:pass@host/db') == 'postgresql+psycopg://user:pass@host/db'
    assert normalize_database_url('postgresql://user:pass@host/db') == 'postgresql+psycopg://user:pass@host/db'
    assert normalize_database_url('sqlite:///local.db') == 'sqlite:///local.db'


def test_production_seed_disables_demo_logins(tmp_path, monkeypatch):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session as DbSession
    from backend.app.db import Base
    from backend.app.models import File, User
    from backend.app.services import seed

    monkeypatch.setenv('SEED_DEMO_USERS', 'false')
    monkeypatch.setenv('ADMIN_EMAIL', 'ops@example.test')
    monkeypatch.setenv('ADMIN_PASSWORD', 'ProductionPassword123!')
    monkeypatch.setenv('FILEFLOW_UPLOAD_DIR', str(tmp_path / 'uploads'))
    engine = create_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    Base.metadata.create_all(engine)

    with DbSession(engine) as db:
        seed(db)
        active_users = list(db.scalars(select(User).where(User.active.is_(True))))
        demo_users = list(db.scalars(select(User).where(User.email.like('%@fileflow.app'))))
        assert len(list(db.scalars(select(File)))) == 30
        assert {user.email for user in active_users} == {'ops@example.test'}
        assert all(not user.active for user in demo_users)

    engine.dispose()


def test_production_bootstrap_replaces_shared_demo_admin_password(tmp_path, monkeypatch):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session as DbSession
    from backend.app.db import Base
    from backend.app.models import User
    from backend.app.security import verify_password
    from backend.app.services import seed

    monkeypatch.setenv('SEED_DEMO_USERS', 'true')
    monkeypatch.setenv('FILEFLOW_UPLOAD_DIR', str(tmp_path / 'uploads'))
    engine = create_engine(f"sqlite:///{tmp_path / 'existing.db'}")
    Base.metadata.create_all(engine)

    with DbSession(engine) as db:
        seed(db)
        monkeypatch.setenv('SEED_DEMO_USERS', 'false')
        monkeypatch.setenv('ADMIN_EMAIL', 'admin@fileflow.app')
        monkeypatch.setenv('ADMIN_PASSWORD', 'ProductionPassword123!')
        seed(db)
        admin = db.scalar(select(User).where(User.email == 'admin@fileflow.app'))
        officer = db.scalar(select(User).where(User.email == 'officer@fileflow.app'))
        assert admin.active
        assert verify_password('ProductionPassword123!', admin.password)
        assert not verify_password('FileFlow@123', admin.password)
        assert not officer.active

    engine.dispose()
