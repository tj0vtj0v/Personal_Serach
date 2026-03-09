import pytest
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from app.db.models import Base


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def set_pragmas(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def file_tree(tmp_path: Path) -> Path:
    """Creates a tmp directory tree for scanner tests.

    Structure:
      root/
        docs/
          report.pdf
          notes.txt
        projects/
          myapp/
            main.py
          .git/
            config          <- must be excluded
        __pycache__/
          cache.pyc         <- must be excluded
        node_modules/
          lodash/
            index.js        <- must be excluded
        .venv/
          pyvenv.cfg        <- must be excluded
        Thumbs.db           <- must be excluded by filename pattern
        photo.jpg
    """
    root = tmp_path / "root"
    # Included files
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "report.pdf").write_text("pdf content")
    (root / "docs" / "notes.txt").write_text("notes content")
    (root / "projects" / "myapp").mkdir(parents=True)
    (root / "projects" / "myapp" / "main.py").write_text("print('hello')")
    # Excluded directories
    (root / "projects" / ".git").mkdir()
    (root / "projects" / ".git" / "config").write_text("git config")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "cache.pyc").write_bytes(b"\x00\x01")
    (root / "node_modules" / "lodash").mkdir(parents=True)
    (root / "node_modules" / "lodash" / "index.js").write_text("module.exports={}")
    (root / ".venv").mkdir()
    (root / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin")
    # Excluded filename patterns
    (root / "Thumbs.db").write_bytes(b"\x00")
    # Included file at root
    (root / "photo.jpg").write_bytes(b"\xff\xd8")
    return root
