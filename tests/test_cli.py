"""Tests for ucal CLI commands."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from ucal.cli import commands
from ucal.cli.dates import parse_date_arg, parse_date_range
from ucal.logic.cache import CacheEntry


def _sample_raw_events() -> list[dict]:
    """Return minimal raw event dicts for testing.

    Uses today's date so the day command always finds events.
    """
    today = date.today().isoformat()
    return [
        {
            "id": "e1",
            "summary": "Standup",
            "start": {"dateTime": f"{today}T09:00:00-05:00"},
            "end": {"dateTime": f"{today}T10:00:00-05:00"},
            "calendar_id": "cal1",
            "calendar_name": "Work",
            "calendar_color": "#4285f4",
        },
    ]


class TestParseDateArg:
    """Tests for the flexible date parser."""

    def test_none_returns_today(self) -> None:
        """No argument defaults to today."""
        assert parse_date_arg(None) == date.today()

    def test_bare_day(self) -> None:
        """Single number is treated as day of this month."""
        result = parse_date_arg("15")
        assert result == date.today().replace(day=15)

    def test_month_day(self) -> None:
        """Two-part value is month-day this year."""
        result = parse_date_arg("3-15")
        assert result == date(date.today().year, 3, 15)

    def test_year_month_day(self) -> None:
        """Three-part value is year-month-day."""
        result = parse_date_arg("2025-12-25")
        assert result == date(2025, 12, 25)

    def test_positive_offset(self) -> None:
        """Plus prefix is a forward day offset."""
        result = parse_date_arg("+3")
        assert result == date.today() + timedelta(days=3)

    def test_negative_offset_underscore(self) -> None:
        """Underscore prefix is a backward day offset."""
        result = parse_date_arg("_1")
        assert result == date.today() - timedelta(days=1)

    def test_positive_offset_weeks(self) -> None:
        """Plus prefix with unit='weeks' offsets by weeks."""
        result = parse_date_arg("+3", unit="weeks")
        assert result == date.today() + timedelta(weeks=3)

    def test_negative_offset_weeks(self) -> None:
        """Underscore prefix with unit='weeks' offsets by weeks."""
        result = parse_date_arg("_2", unit="weeks")
        assert result == date.today() - timedelta(weeks=2)

    def test_weeks_unit_no_effect_on_absolute(self) -> None:
        """unit='weeks' does not affect absolute date formats."""
        result = parse_date_arg("3-15", unit="weeks")
        assert result == date(date.today().year, 3, 15)

    def test_weeks_unit_no_effect_on_named(self) -> None:
        """unit='weeks' does not affect named shortcuts."""
        result = parse_date_arg("tomorrow", unit="weeks")
        assert result == date.today() + timedelta(days=1)

    def test_yesterday(self) -> None:
        """Named shortcut 'yesterday'."""
        assert parse_date_arg("yesterday") == date.today() - timedelta(days=1)

    def test_tomorrow(self) -> None:
        """Named shortcut 'tomorrow'."""
        assert parse_date_arg("tomorrow") == date.today() + timedelta(days=1)

    def test_invalid_raises(self) -> None:
        """Bad input raises click.BadParameter."""
        import click

        try:
            parse_date_arg("notadate")
            assert False, "Expected BadParameter"
        except click.BadParameter:
            pass


class TestParseDateRange:
    """Tests for the date range parser used by the day command."""

    def test_no_args_returns_today(self) -> None:
        """Empty tuple defaults to (today, today)."""
        today = date.today()
        assert parse_date_range(()) == (today, today)

    def test_single_date(self) -> None:
        """A plain date returns a single-day range."""
        result = parse_date_range(("15",))
        expected = date.today().replace(day=15)
        assert result == (expected, expected)

    def test_tomorrow(self) -> None:
        """Named shortcut produces single-day range."""
        tomorrow = date.today() + timedelta(days=1)
        assert parse_date_range(("tomorrow",)) == (tomorrow, tomorrow)

    def test_plus_n(self) -> None:
        """+N means next N days starting from today."""
        today = date.today()
        assert parse_date_range(("+3",)) == (today, today + timedelta(days=2))

    def test_plus_1(self) -> None:
        """+1 means just today."""
        today = date.today()
        assert parse_date_range(("+1",)) == (today, today)

    def test_underscore_n(self) -> None:
        """_N means past N days ending today."""
        today = date.today()
        assert parse_date_range(("_3",)) == (today - timedelta(days=2), today)

    def test_underscore_plus_range(self) -> None:
        """_M +N means from today-M through today+N."""
        today = date.today()
        assert parse_date_range(("_3", "+3")) == (
            today - timedelta(days=3),
            today + timedelta(days=3),
        )

    def test_date_plus_n(self) -> None:
        """<date> +N means N days starting from that date."""
        d = date.today().replace(day=15)
        assert parse_date_range(("15", "+3")) == (d, d + timedelta(days=2))

    def test_too_many_args(self) -> None:
        """More than 2 args raises BadParameter."""
        import click

        try:
            parse_date_range(("1", "2", "3"))
            assert False, "Expected BadParameter"
        except click.BadParameter:
            pass


class TestBareCommand:
    """Running ``ucal`` with no subcommand invokes day."""

    @patch("ucal.cli.day.cache")
    def test_no_subcommand_invokes_day(self, mock_cache: MagicMock) -> None:
        """Bare ``ucal`` delegates to the day command."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands)
        assert result.exit_code == 0
        assert "Standup" in result.output


class TestDay:
    """Tests for the ``day`` subcommand."""

    @patch("ucal.cli.day.cache")
    def test_cache_hit(self, mock_cache: MagicMock) -> None:
        """Displays events from cache when data exists."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day"])
        assert result.exit_code == 0
        assert "Standup" in result.output

    @patch("ucal.cli.day.cache")
    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.cli.day._require_creds")
    def test_cache_miss_other_week(
        self,
        mock_creds: MagicMock,
        mock_fetch: MagicMock,
        mock_cache: MagicMock,
    ) -> None:
        """Auto-fetches from Google on cache miss for any week."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day", "2025-1-1"])
        assert result.exit_code == 0
        mock_fetch.assert_called_once()

    @patch("ucal.cli.day.cache")
    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.cli.day._require_creds")
    def test_auto_refresh_current_week(
        self,
        mock_creds: MagicMock,
        mock_fetch: MagicMock,
        mock_cache: MagicMock,
    ) -> None:
        """Auto-fetches from Google on cache miss for the current week."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day"])
        assert result.exit_code == 0
        mock_fetch.assert_called_once()

    @patch("ucal.cli.day.cache")
    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.cli.day._require_creds")
    def test_refresh_flag(
        self,
        mock_creds: MagicMock,
        mock_fetch: MagicMock,
        mock_cache: MagicMock,
    ) -> None:
        """--refresh bypasses cache and fetches from Google."""
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day", "--refresh"])
        assert result.exit_code == 0
        assert "Standup" in result.output
        mock_fetch.assert_called_once()

    @patch("ucal.cli.day.cache")
    def test_date_argument(self, mock_cache: MagicMock) -> None:
        """Accepts a date argument."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day", "28"])
        assert result.exit_code == 0

    @patch("ucal.cli.day.cache")
    def test_multi_day_range(self, mock_cache: MagicMock) -> None:
        """``+3`` shows multiple days."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day", "+3"])
        assert result.exit_code == 0

    @patch("ucal.cli.day.cache")
    def test_two_arg_range(self, mock_cache: MagicMock) -> None:
        """``_1 +1`` shows 3 days."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["day", "_1", "+1"])
        assert result.exit_code == 0


class TestWeek:
    """Tests for the ``week`` subcommand."""

    @patch("ucal.cli.week.cache")
    def test_cache_hit(self, mock_cache: MagicMock) -> None:
        """Displays events from cache when data exists."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["week"])
        assert result.exit_code == 0
        # Should have day headers
        assert "Mon" in result.output
        assert "Sun" in result.output

    @patch("ucal.cli.week.cache")
    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.cli.week._require_creds")
    def test_cache_miss_other_week(
        self,
        mock_creds: MagicMock,
        mock_fetch: MagicMock,
        mock_cache: MagicMock,
    ) -> None:
        """Auto-fetches from Google on cache miss for any week."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["week", "2025-1-1"])
        assert result.exit_code == 0
        mock_fetch.assert_called_once()

    @patch("ucal.cli.week.cache")
    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.cli.week._require_creds")
    def test_auto_refresh_current_week(
        self,
        mock_creds: MagicMock,
        mock_fetch: MagicMock,
        mock_cache: MagicMock,
    ) -> None:
        """Auto-fetches from Google on cache miss for the current week."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["week"])
        assert result.exit_code == 0
        mock_fetch.assert_called_once()

    @patch("ucal.cli.week.cache")
    def test_date_argument(self, mock_cache: MagicMock) -> None:
        """Accepts a date argument to show that week."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = CacheEntry(
            events=_sample_raw_events(),
            cached_at=datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["week", "3-15"])
        assert result.exit_code == 0


class TestCacheClear:
    """Tests for ``ucal cache clear``."""

    @patch("ucal.cli.cache_cmd.cache")
    def test_clears_cache(self, mock_cache: MagicMock) -> None:
        """Calls cache.clear() and prints confirmation."""
        runner = CliRunner()
        result = runner.invoke(commands, ["cache", "clear"])
        assert result.exit_code == 0
        assert "Cache cleared" in result.output
        mock_cache.clear.assert_called_once()


class TestCacheRefresh:
    """Tests for ``ucal cache refresh``."""

    @patch("ucal.logic.google_client.list_all_events_cached")
    @patch("ucal.logic.auth.get_credentials")
    def test_refreshes_cache(
        self, mock_creds: MagicMock, mock_fetch: MagicMock
    ) -> None:
        """Fetches from Google and prints event count."""
        mock_creds.return_value = MagicMock()
        mock_fetch.return_value = (
            _sample_raw_events(),
            datetime.now(UTC).isoformat(),
        )
        runner = CliRunner()
        result = runner.invoke(commands, ["cache", "refresh"])
        assert result.exit_code == 0
        assert "1 events fetched" in result.output

    @patch("ucal.logic.auth.get_credentials")
    def test_no_creds(self, mock_creds: MagicMock) -> None:
        """Prints error when not authenticated."""
        mock_creds.return_value = None
        runner = CliRunner()
        result = runner.invoke(commands, ["cache", "refresh"])
        assert result.exit_code != 0
        assert "Not authenticated" in result.output


class TestBrowse:
    """Tests for the ``browse`` subcommand."""

    def test_help(self) -> None:
        """Browse command shows help text."""
        runner = CliRunner()
        result = runner.invoke(commands, ["browse", "--help"])
        assert result.exit_code == 0
        assert "Start the ucal web server" in result.output
