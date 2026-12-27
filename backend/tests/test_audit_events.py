import hashlib
import json
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app import audit
from app.models import AuditChainCheck, AuditLog
from app.security import sign_audit_hash
from tests.helpers import delete_audit_rows, tamper_audit_row

IP = "203.0.113.9"


def add_events(db, count=3):
    rows = []
    for index in range(count):
        rows.append(
            audit.log_event(db, f"test_event_{index}", ip=IP, metadata={"n": index, "ok": True})
        )
    db.commit()
    return rows


# --------------------------------------------------------------- appending
def test_first_entry_links_to_genesis_and_later_ones_chain(db):
    first, second, third = add_events(db)
    assert first.prev_hash == audit.GENESIS_HASH
    assert second.prev_hash == first.entry_hash
    assert third.prev_hash == second.entry_hash


def test_entries_in_one_transaction_still_chain(db):
    first = audit.log_event(db, "a")
    second = audit.log_event(db, "b")  # no commit in between
    db.commit()
    assert second.prev_hash == first.entry_hash


def test_hash_follows_the_documented_recipe(db):
    actor = uuid.uuid4()
    row = audit.log_event(
        db, "demo", actor_id=actor, actor_role="admin", ip=IP, metadata={"b": 2, "a": 1}
    )
    db.commit()
    canonical = json.dumps(
        {
            "event_type": "demo",
            "actor_id": str(actor),
            "actor_role": "admin",
            "ip": IP,
            "metadata": {"a": 1, "b": 2},
            "created_at": row.created_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    expected = hashlib.sha256((audit.GENESIS_HASH + canonical).encode()).hexdigest()
    assert row.entry_hash == expected
    assert row.entry_hmac == sign_audit_hash(expected)


def test_a_forked_chain_is_impossible(db):
    first = add_events(db, 1)[0]
    db.add(
        AuditLog(
            prev_hash=audit.GENESIS_HASH,  # same parent as `first`
            entry_hash="e" * 64,
            entry_hmac="f" * 64,
            event_type="fork",
            created_at=first.created_at,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()


# ------------------------------------------------------------ verification
def test_empty_log_verifies(db):
    result = audit.verify_chain(db)
    assert result.ok and result.rows_checked == 0 and result.head_id is None


def test_untouched_chain_verifies(db):
    rows = add_events(db, 5)
    result = audit.verify_chain(db)
    assert result.ok
    assert result.rows_checked == 5
    assert result.head_id == rows[-1].id
    assert result.head_hash == rows[-1].entry_hash


@pytest.mark.parametrize(
    "changes",
    [
        {"event_type": "something_else"},
        {"event_metadata": {"n": 999, "ok": True}},
        {"actor_role": "admin"},
        {"ip": "198.51.100.1"},
    ],
)
def test_editing_any_field_is_detected(db, changes):
    rows = add_events(db, 3)
    tamper_audit_row(db, rows[1].id, **changes)
    result = audit.verify_chain(db)
    assert not result.ok
    assert result.first_bad_id == rows[1].id


def test_editing_the_timestamp_is_detected(db):
    from datetime import timedelta

    rows = add_events(db, 3)
    tamper_audit_row(db, rows[1].id, created_at=rows[1].created_at + timedelta(seconds=1))
    assert audit.verify_chain(db).first_bad_id == rows[1].id


def test_deleting_a_middle_entry_is_detected(db):
    rows = add_events(db, 4)
    delete_audit_rows(db, rows[1].id)
    result = audit.verify_chain(db)
    assert not result.ok
    assert result.first_bad_id == rows[2].id  # its parent has vanished


def test_recomputed_hashes_without_the_key_fail_the_signature(db):
    row = add_events(db, 1)[0]
    forged_entry = audit._entry("forged", None, None, IP, {}, row.created_at)
    forged_hash = audit.chain_hash(audit.GENESIS_HASH, forged_entry)
    tamper_audit_row(db, row.id, event_type="forged", event_metadata={}, entry_hash=forged_hash)
    result = audit.verify_chain(db)
    assert not result.ok
    assert "signature" in result.detail


# ---------------------------------------------------------- integrity runs
def test_integrity_run_is_recorded(db):
    add_events(db, 2)
    result = audit.run_integrity_check(db)
    assert result.ok
    check = db.query(AuditChainCheck).one()
    assert check.ok and check.rows_checked == 2 and check.head_hash == result.head_hash


def test_truncating_the_tail_is_caught_by_the_next_run(db):
    rows = add_events(db, 4)
    assert audit.run_integrity_check(db).ok  # records head = rows[3]
    delete_audit_rows(db, rows[3].id, rows[2].id)  # attacker removes the newest entries
    assert audit.verify_chain(db).ok  # the remaining chain is internally consistent...
    result = audit.run_integrity_check(db)  # ...but the recorded head has disappeared
    assert not result.ok
    assert "truncated" in result.detail


def test_failed_run_is_recorded_with_the_bad_row(db):
    rows = add_events(db, 3)
    tamper_audit_row(db, rows[0].id, event_type="x")
    audit.run_integrity_check(db)
    check = db.query(AuditChainCheck).one()
    assert not check.ok and check.first_bad_id == rows[0].id


def test_cli_exit_codes(db, capsys):
    from app import verify_audit

    rows = add_events(db, 2)
    assert verify_audit.main() == 0
    tamper_audit_row(db, rows[0].id, event_type="x")
    assert verify_audit.main() == 1
    assert "BROKEN" in capsys.readouterr().out
