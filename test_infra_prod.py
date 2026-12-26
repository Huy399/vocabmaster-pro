"""Slice 4 TDD Test Suite: GCE e2-micro Production Infrastructure & Safe SQLite WAL Backup."""

import os
import pathlib
import sqlite3
import stat
import subprocess
import tarfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent


class TestProductionComposeAndCaddy:
    def test_docker_compose_prod_security_and_limits(self):
        compose_path = ROOT / "docker-compose.prod.yml"
        assert compose_path.is_file(), "docker-compose.prod.yml must exist"
        text = compose_path.read_text(encoding="utf-8")

        # Must define vocabmaster and caddy services with memory caps
        assert "vocabmaster:" in text
        assert "caddy:" in text
        assert "caddy:2-alpine" in text
        assert "mem_limit: 512m" in text
        assert "mem_limit: 128m" in text
        assert "no-new-privileges:true" in text
        assert "restart: unless-stopped" in text
        assert "json-file" in text
        assert "max-size:" in text
        assert "max-file:" in text
        assert "80:80" in text
        assert "443:443" in text
        assert "vocab_data:/app/data" in text
        assert "./Caddyfile:/etc/caddy/Caddyfile:ro" in text

        # MUST NOT expose port 8000 on host or enable DEV_NO_AUTH / ALLOW_LOCAL_AI
        assert "8000:8000" not in text
        assert "DEV_NO_AUTH=1" not in text
        assert "ALLOW_LOCAL_AI=1" not in text
        # Safety flags explicitly pinned in production compose
        assert "DEV_NO_AUTH=0" in text
        assert "BLOCK_LOCAL_AI=1" in text

    def test_caddyfile_directives(self):
        caddy_path = ROOT / "Caddyfile"
        assert caddy_path.is_file(), "Caddyfile must exist"
        text = caddy_path.read_text(encoding="utf-8")
        assert "{$DOMAIN}" in text
        assert "reverse_proxy vocabmaster:8000" in text
        assert "request_body" in text
        assert "max_size" in text
        assert "encode" in text
        assert "gzip" in text

    def test_env_example_complete_and_safe(self):
        env_path = ROOT / ".env.example"
        assert env_path.is_file(), ".env.example must exist"
        text = env_path.read_text(encoding="utf-8")
        for key in (
            "DOMAIN=",
            "AUTH_ENABLED=1",
            "FIREBASE_PROJECT_ID=",
            "FIREBASE_API_KEY=",
            "FIREBASE_AUTH_DOMAIN=",
            "FIREBASE_APP_ID=",
            "FIREBASE_STORAGE_BUCKET=",
            "FIREBASE_MESSAGING_SENDER_ID=",
            "ALLOWED_EMAILS=",
            "GCS_BACKUP_BUCKET=",
            "BACKUP_RETENTION_DAYS=",
        ):
            assert key in text, f"Missing {key} in .env.example"
        assert "DEV_NO_AUTH=1" not in text
        assert "ALLOW_LOCAL_AI=1" not in text


class TestSafeSqliteWalBackupScript:
    def test_backup_script_syntax_executable_and_uses_sqlite_backup_api(self):
        script = ROOT / "scripts" / "backup_gcs.sh"
        assert script.is_file(), "scripts/backup_gcs.sh must exist"
        mode = script.stat().st_mode
        assert bool(mode & stat.S_IXUSR), "scripts/backup_gcs.sh must be executable"

        src = script.read_text(encoding="utf-8")
        assert "set -euo pipefail" in src
        assert ".backup(" in src, "Must use sqlite3.Connection.backup() for WAL safety"
        assert "integrity_check" in src
        assert "GCS_BACKUP_BUCKET" in src

        # Syntax check with bash -n
        proc = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
        assert proc.returncode == 0, f"bash -n failed: {proc.stderr}"

    def test_backup_script_dry_run_creates_valid_wal_backup_archive(self, tmp_path):
        script = ROOT / "scripts" / "backup_gcs.sh"
        data_dir = tmp_path / "vocab_data"
        out_dir = tmp_path / "out"
        out_dir.mkdir()

        # Simulate active WAL-mode per-user SQLite DB + uploads
        u1_dir = data_dir / "users" / "user_alpha"
        u1_uploads = u1_dir / "uploads"
        u1_uploads.mkdir(parents=True)
        (u1_uploads / "custom_background.png").write_bytes(b"\x89PNG\r\n\x1a\nFAKEPNG")

        db_path = u1_dir / "vocab.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE words (id INTEGER PRIMARY KEY, word TEXT);")
        conn.execute("INSERT INTO words (word) VALUES ('resilience');")
        conn.commit()
        # Keep connection open with WAL active while backup runs!
        try:
            env = os.environ.copy()
            env["VOCAB_DATA_DIR"] = str(data_dir)
            env["BACKUP_LOCAL_OUT_DIR"] = str(out_dir)
            env["GCS_BACKUP_BUCKET"] = "dummy-test-bucket"
            env["DRY_RUN"] = "1"
            proc = subprocess.run(
                ["bash", str(script)],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            assert proc.returncode == 0, f"Backup dry-run failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
        finally:
            conn.close()

        archives = list(out_dir.glob("vocabmaster-backup-*.tar.gz"))
        assert len(archives) == 1, f"Expected 1 backup archive, found {archives}"

        # Extract and verify backed-up SQLite DB passes integrity_check and has our row
        extract_dir = tmp_path / "restored"
        extract_dir.mkdir()
        with tarfile.open(archives[0], "r:gz") as tf:
            tf.extractall(extract_dir, filter="data")

        restored_db = extract_dir / "users" / "user_alpha" / "vocab.db"
        restored_bg = extract_dir / "users" / "user_alpha" / "uploads" / "custom_background.png"
        assert restored_db.is_file()
        assert restored_bg.is_file()
        assert restored_bg.read_bytes() == b"\x89PNG\r\n\x1a\nFAKEPNG"

        rconn = sqlite3.connect(str(restored_db))
        try:
            assert rconn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
            rows = rconn.execute("SELECT word FROM words;").fetchall()
            assert rows == [("resilience",)]
        finally:
            rconn.close()


class TestDeployDocumentation:
    def test_deploy_gce_guide_covers_required_sections(self):
        doc_path = ROOT / "docs" / "deploy-gce.md"
        assert doc_path.is_file(), "docs/deploy-gce.md must exist"
        text = doc_path.read_text(encoding="utf-8")
        for marker in (
            "Firebase",
            "Authorized Domains",
            "e2-micro",
            "us-central1",
            "swap",
            "DuckDNS",
            "docker-compose.prod.yml",
            "backup_gcs.sh",
            "cron",
            "AGPL-3.0",
            "pymupdf",
            "pypdf",
        ):
            assert marker.lower() in text.lower(), f"Missing '{marker}' in docs/deploy-gce.md"
