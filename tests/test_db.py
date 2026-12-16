"""Tests for app.db query routing — get_scan_data_agg date handling.

Regression tests for the bug where the default (no retailer/region) path
read the full-range mart_sku_scan_totals and silently dropped the
start_quarter/end_quarter filters, while views divided the totals by
days_in_quarter_range() of the narrower selection — producing wrong SPPD
for any date range other than the full default range.

These tests patch app.db._execute_query to inspect the SQL and params
actually issued, so they run without a live Postgres connection.
"""

from unittest.mock import patch

import pandas as pd
import psycopg2
import pytest

from app import db
from app.filters import DEFAULT_END_QUARTER, DEFAULT_START_QUARTER


def _fake_agg_df():
    """Minimal frame matching get_scan_data_agg() output columns."""
    return pd.DataFrame([
        {"sku": "CHP-AS-001", "total_units": 100.0, "total_dollars": 500.0, "door_count": 10},
    ])


@pytest.fixture(autouse=True)
def _clear_db_cache():
    """Isolate each test from the module-level query cache."""
    db.clear_cache()
    yield
    db.clear_cache()


class TestGetScanDataAggDateRouting:
    """get_scan_data_agg must respect start/end quarter without a store filter."""

    def test_narrow_range_applies_date_filter_in_default_state(self):
        """No retailer/region + narrowed quarters must query fct_scan_data with WHERE."""
        with patch("app.db._execute_query", return_value=_fake_agg_df()) as mock_q:
            db.get_scan_data_agg({
                "retailers": [],
                "region": None,
                "start_quarter": "Q2 2025",
                "end_quarter": "Q3 2025",
            })

        sql, params = mock_q.call_args[0]
        assert "fct_scan_data" in sql
        assert "mart_sku_scan_totals" not in sql
        assert "sd.week_ending >= %s" in sql
        assert "sd.week_ending <= %s" in sql
        assert params == ["2025-04-01", "2025-09-30"]
        # No retailer/region filter -> no dim_stores join needed.
        assert "dim_stores" not in sql

    @pytest.mark.parametrize("filters", [
        {},
        {"retailers": [], "region": None,
         "start_quarter": DEFAULT_START_QUARTER, "end_quarter": DEFAULT_END_QUARTER},
    ])
    def test_default_period_is_date_limited(self, filters):
        """The default view once read a three-year mart and divided by one
        year of days. It must query the default period like any other."""
        with patch("app.db._execute_query", return_value=_fake_agg_df()) as mock_q:
            result = db.get_scan_data_agg(filters)

        sql, params = mock_q.call_args[0]
        assert "mart_sku_scan_totals" not in sql
        assert params == ["2025-01-01", "2025-12-31"]
        assert set(result["period_days"]) == {364}

    def test_single_quarter_periods_differ(self):
        """Migration-style per-quarter filters must issue distinct date-bounded queries.

        Before the fix, both periods fell through to the same full-range
        mart query in the default state, so the two periods never differed.
        """
        with patch("app.db._execute_query", return_value=_fake_agg_df()) as mock_q:
            db.get_scan_data_agg({
                "retailers": [],
                "region": None,
                "start_quarter": "Q3 2025",
                "end_quarter": "Q3 2025",
            })
            db.get_scan_data_agg({
                "retailers": [],
                "region": None,
                "start_quarter": "Q4 2025",
                "end_quarter": "Q4 2025",
            })

        assert mock_q.call_count == 2
        (sql1, params1), (sql2, params2) = (c[0] for c in mock_q.call_args_list)
        assert "fct_scan_data" in sql1 and "fct_scan_data" in sql2
        assert params1 == ["2025-07-01", "2025-09-30"]
        assert params2 == ["2025-10-01", "2025-12-31"]
        assert params1 != params2

    def test_retailer_filter_with_dates_applies_both(self):
        """Store-filtered path keeps applying date clauses alongside the join."""
        with patch("app.db._execute_query", return_value=_fake_agg_df()) as mock_q:
            db.get_scan_data_agg({
                "retailers": ["Walmart"],
                "region": None,
                "start_quarter": "Q2 2025",
                "end_quarter": "Q2 2025",
            })

        sql, params = mock_q.call_args[0]
        assert "fct_scan_data" in sql
        assert "dim_stores" in sql
        assert "sd.week_ending >= %s" in sql
        assert "sd.week_ending <= %s" in sql
        assert params == ["2025-04-01", "2025-06-30", "Walmart"]


# ── Dropped-connection retry ─────────────────────────────────────────


class _FakeCursor:
    def __init__(self, conn):
        self._conn = conn
        self.description = [("x",)]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params):
        if self._conn.dead:
            raise psycopg2.OperationalError("server closed the connection unexpectedly")

    def fetchall(self):
        return [(1,)]


class _FakeConn:
    def __init__(self, dead):
        self.dead = dead

    def cursor(self):
        return _FakeCursor(self)

    def rollback(self):
        pass


class _FakePool:
    """Hands out connections in order; records how each was returned."""

    def __init__(self, conns):
        self._conns = list(conns)
        self.returned = []

    def getconn(self):
        return self._conns.pop(0)

    def putconn(self, conn, close=False):
        self.returned.append((conn, close))


class TestExecuteQueryRetry:
    """A stale pooled connection must not blank the first page load."""

    def test_stale_connection_is_discarded_and_query_retried(self):
        stale, fresh = _FakeConn(dead=True), _FakeConn(dead=False)
        fake = _FakePool([stale, fresh])
        with patch("app.db._get_pool", return_value=fake):
            df = db._execute_query("SELECT 1")

        assert df["x"].tolist() == [1]
        assert fake.returned == [(stale, True), (fresh, False)]

    def test_every_stale_idle_connection_is_flushed_before_giving_up(self):
        """A DB restart kills all idle pooled connections at once."""
        dead = [_FakeConn(dead=True) for _ in range(db._POOL_MAXCONN)]
        fresh = _FakeConn(dead=False)
        fake = _FakePool([*dead, fresh])
        with patch("app.db._get_pool", return_value=fake):
            df = db._execute_query("SELECT 1")

        assert df["x"].tolist() == [1]
        assert fake.returned == [*[(c, True) for c in dead], (fresh, False)]

    def test_gives_up_when_the_database_stays_unreachable(self):
        dead = [_FakeConn(dead=True) for _ in range(db._POOL_MAXCONN + 1)]
        fake = _FakePool(dead)
        with patch("app.db._get_pool", return_value=fake):
            df = db._execute_query("SELECT 1")

        assert df.empty
        assert fake.returned == [(c, True) for c in dead]

    def test_query_timeout_is_not_retried(self):
        """QueryCanceledError subclasses OperationalError; it must not retry."""
        conn = _FakeConn(dead=False)
        fake = _FakePool([conn, _FakeConn(dead=False)])

        def _cancel(sql, params):
            raise psycopg2.extensions.QueryCanceledError("statement timeout")

        with patch("app.db._get_pool", return_value=fake), \
                patch.object(_FakeCursor, "execute", side_effect=_cancel, autospec=False):
            df = db._execute_query("SELECT 1")

        assert df.empty
        assert fake.returned == [(conn, False)]
