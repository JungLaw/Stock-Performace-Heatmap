"""
Database-Integrated Technical Analysis Calculator

Technical analysis calculator that uses database cache first, then yfinance fallback.
Follows the same proven pattern as DatabaseIntegratedPerformanceCalculator and
DatabaseIntegratedVolumeCalculator for consistency and reliability.
"""
import pandas as pd
import numpy as np
import sqlite3
import yfinance as yf
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional, Tuple, Union, Any
from pathlib import Path
import logging
from src.config.settings import USE_NEW_TA_ENGINE, TA_RULES_ENGINE, DEBUG_DF_COLUMNS, TI_TILES_USE_RULE_ENGINE

# Import trading day logic from performance module
from .performance import (
    get_last_completed_trading_day,
    get_last_n_trading_days,
    is_us_trading_day,
    get_trading_day_target
)

# Rule-engine harness: Option-C signals via rulebook + DSL
try:
    from .signal_classifier import run_optionc_heatmap, DEFAULT_SIGNAL_SCORES
except Exception:  # keep broad during migration; narrow later
    run_optionc_heatmap = None
    DEFAULT_SIGNAL_SCORES = {"strong_sell": -2, "sell": -1, "neutral": 0, "buy": 1, "strong_buy": 2}


try:
    # package-relative import (when running as part of src.calculations)
    from .indicator_preprocessor import compute_all_indicators
except ImportError:  # pragma: no cover
    # Fallback: absolute import (e.g., when running this file standalone)
    from src.calculations.indicator_preprocessor import compute_all_indicators


# Rulebook repository + compute-config builder
try:
    from .signals_loader import RulesRepository, build_compute_config
except Exception:  # pragma: no cover
    RulesRepository = None
    build_compute_config = None


# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Helper: to direct to path for 'master_rules_normalized.json'
def _resolve_rulebook_path(rules_path: Union[str, Path]) -> str:
    rp = Path(rules_path)

    # 1) As-given (absolute or relative)
    if rp.exists():
        return str(rp)

    # 2) Common repo layout fallback
    candidate = Path("src/config") / rp
    if candidate.exists():
        return str(candidate)

    # 3) Return original string (so caller logs the meaningful path)
    return str(rp)

class DatabaseIntegratedTechnicalCalculator:
    """
    Technical analysis calculator that uses database cache first, then yfinance fallback.
    Implements corrected signal logic and follows proven DatabaseIntegrated* patterns.
    """
    
    # Define available technical indicators
    TECHNICAL_INDICATORS = {
        # Momentum Oscillators
        'rsi': {'periods': [14], 'label': 'RSI', 'type': 'oscillator'},
        'stoch': {'periods': [14], 'label': 'Stochastic', 'type': 'oscillator'},
        'stochrsi': {'periods': [14], 'label': 'Stochastic RSI', 'type': 'oscillator'},
        'williams_r': {'periods': [14], 'label': 'Williams %R', 'type': 'oscillator'},
        'cci': {'periods': [14], 'label': 'CCI', 'type': 'oscillator'},
        'ultimate_osc': {'periods': [7, 14, 28], 'label': 'Ultimate Oscillator', 'type': 'oscillator'},
        'roc': {'periods': [12], 'label': 'Rate of Change', 'type': 'momentum'},
        
        # Trend Indicators
        'macd': {'periods': [12, 26, 9], 'label': 'MACD', 'type': 'trend'},
        'adx': {'periods': [14], 'label': 'ADX', 'type': 'trend'},
        'elder_ray': {'periods': [13], 'label': 'Elder Ray Index', 'type': 'trend'},
        
        # Moving Averages
        'sma': {'periods': [5, 9, 10, 20, 21, 50, 100, 200], 'label': 'Simple MA', 'type': 'moving_average'},
        'ema': {'periods': [5, 9, 10, 20, 21, 50, 100, 200], 'label': 'Exponential MA', 'type': 'moving_average'},
        
        # Volatility
        'atr': {'periods': [14], 'label': 'Average True Range', 'type': 'volatility'}
    }
    
    # Signal strength thresholds (corrected logic)
    SIGNAL_THRESHOLDS = {
        'rsi': {
            'strong_buy': 20,      # RSI <= 20
            'buy': 35,             # RSI <= 35 
            'neutral_low': 35,     # RSI > 35
            'neutral_high': 70,    # RSI < 70
            'sell': 70,            # RSI >= 70
            'strong_sell': 80      # RSI >= 80
        },
        'moving_average': {
            'neutral_threshold': 0.025  # ±0.025% neutral zone
        },
        'adx': {
            'weak_trend': 25,      # ADX < 25
            'strong_trend': 50     # ADX >= 50
        }
    }
    
    def __init__(self, db_file: str = "data/stock_data.db"):
        self.db_file = db_file
        self.daily_prices_table = "daily_prices"
        self.extremes_table = "price_extremes_periods"
        self.pivot_table = "pivot_points_daily"
        
        # Import and initialize performance calculator for current price fetching
        from .performance import DatabaseIntegratedPerformanceCalculator
        self.performance_calculator = DatabaseIntegratedPerformanceCalculator(db_file)
        
        # Session-level cache for technical data when save_to_db=False
        self.session_technical_cache = {}  # {ticker: {date: indicators_dict}}
        
        # Verify database exists
        db_path = Path(db_file)
        if not db_path.exists():
            logger.warning(f"Database file {db_file} not found. Will rely on yfinance only.")
            self.db_available = False
        else:
            self.db_available = True
            logger.info(f"Technical analysis database found: {db_file}")
    
    def _get_database_connection(self) -> Optional[sqlite3.Connection]:
        """Get database connection if available"""
        if not self.db_available:
            return None
        
        try:
            return sqlite3.connect(self.db_file)
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return None
    
    def _fetch_ohlcv_data_from_db(self, ticker: str, start_date: datetime, end_date: datetime) -> Optional[pd.DataFrame]:
        """
        Fetch OHLCV data from database for technical analysis calculations
        
        Args:
            ticker: Stock ticker symbol
            start_date: Start date for data range
            end_date: End date for data range
            
        Returns:
            DataFrame with OHLCV data or None if insufficient data
        """
        conn = self._get_database_connection()
        if not conn:
            return None
        
        try:
            # Keep adjusted price ROC-only; exposing "Adj Close" here would
            # change the shared price basis for unrelated indicators.
            query = f"""
            SELECT Date, Open, High, Low, Close,
                   "Adj Close" AS ROC_DB_Adj_Close, Volume
            FROM {self.daily_prices_table}
            WHERE Ticker = ? AND Date >= ? AND Date <= ?
            ORDER BY Date ASC
            """
            
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            df = pd.read_sql_query(query, conn, params=(ticker, start_str, end_str))
            
            if df.empty:
                logger.info(f"❌ No database OHLCV data for {ticker} between {start_str} and {end_str}")
                return None
            
            # Set Date as index and convert to datetime
            df['Date'] = pd.to_datetime(df['Date'])
            df.set_index('Date', inplace=True)
            
            logger.info(f"✅ Found {len(df)} OHLCV records for {ticker} in database ({start_str} to {end_str})")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching OHLCV data for {ticker}: {e}")
            return None
        finally:
            conn.close()
    
    def _fetch_ohlcv_data_from_yfinance(self, ticker: str, start_date: datetime, end_date: datetime, save_to_db: bool = True) -> Optional[pd.DataFrame]:
        """
        Fetch OHLCV data from yfinance with auto-save capability
        
        Args:
            ticker: Stock ticker symbol
            start_date: Start date for data range
            end_date: End date for data range
            save_to_db: Whether to save fetched data to database
            
        Returns:
            DataFrame with OHLCV data or None if fetch failed
        """
        try:
            stock = yf.Ticker(ticker)
            
            # Add buffer to ensure we get enough data
            buffer_start = start_date - timedelta(days=10)
            buffer_end = end_date + timedelta(days=5)
            
            hist_data = stock.history(start=buffer_start, end=buffer_end)
            
            if hist_data.empty:
                logger.warning(f"⚠️ No historical data returned from yfinance for {ticker}")
                return None
            
            logger.info(f"📡 Fetched {len(hist_data)} records from yfinance for {ticker}")
            
            # Auto-save to database if enabled
            if save_to_db and self.db_available:
                self._save_ohlcv_data_to_db(ticker, hist_data, save_to_db=save_to_db)
            
            # Align timezone-awareness between yfinance index and start/end datetimes.
            # yfinance often returns a tz-aware DatetimeIndex (e.g., America/New_York),
            # while our start_date/end_date are naive -> comparison raises.
            idx = hist_data.index
            start_ts = pd.Timestamp(start_date)
            end_ts = pd.Timestamp(end_date)
            if getattr(idx, "tz", None) is not None:
                # Make bounds tz-aware in the same timezone as the index
                if start_ts.tzinfo is None:
                    start_ts = start_ts.tz_localize(idx.tz)
                else:
                    start_ts = start_ts.tz_convert(idx.tz)
                if end_ts.tzinfo is None:
                    end_ts = end_ts.tz_localize(idx.tz)
                else:
                    end_ts = end_ts.tz_convert(idx.tz)

            # Filter to requested date range
            #filtered_data = hist_data[(hist_data.index >= start_date) & (hist_data.index <= end_date)]
            filtered_data = hist_data[(idx >= start_ts) & (idx <= end_ts)]

            logger.info(f"✅ Filtered to {len(filtered_data)} records for {ticker} in requested range")
            return filtered_data
            
        except Exception as e:
            logger.error(f"Error fetching OHLCV data from yfinance for {ticker}: {e}")
            return None
    
    def _save_ohlcv_data_to_db(self, ticker: str, historical_data: pd.DataFrame, save_to_db: bool = True) -> bool:
        """
        Save fetched OHLCV data to database (reusing logic from performance calculator)

        Args:
            ticker: Stock ticker symbol
            historical_data: DataFrame with historical OHLCV data
            save_to_db: Whether to save fetched data to database

        Returns:
            True if saved successfully, False otherwise
        """
        # Import the save method from performance calculator to avoid code duplication
        from .performance import DatabaseIntegratedPerformanceCalculator

        try:
            perf_calc = DatabaseIntegratedPerformanceCalculator(db_file=self.db_file)
            success = perf_calc._save_historical_data_to_db(ticker, historical_data, save_to_db=save_to_db)

            if success:
                logger.info(f"✅ OHLCV data saved to database for {ticker}")
            else:
                logger.warning(f"⚠️ Failed to save OHLCV data for {ticker}")

            return success

        except Exception as e:
            logger.error(f"Error saving OHLCV data for {ticker}: {e}")
            return False
            
# technical.py

    def _get_ohlcv_data_for_heatmap_scenario_b(
        self,
        *,
        ticker: str,
        window_days: int,
        anchor_mode: str,
        anchor_date: Any | None,
        historical_buffer_days: int = 435,
    ) -> Optional[pd.DataFrame]:
        """
        Scenario B OHLCV acquisition path for Rolling Heatmap only.

        Rules enforced:
        - DB-first coverage detection
        - Fetch only missing trading-session ranges from yfinance
        - DB authoritative on overlaps
        - No implicit persistence from this path
        - Anchor-relative historical buffer policy
        """
        try:
            # Local import to minimize module-level import churn / circular-risk
            from .performance import is_us_trading_day, get_last_completed_trading_day

            # Resolve the effective anchor date from the UI contract.
            # UI sends anchor_mode in {"asof", "start"} and may separately pass anchor_date.
            if anchor_date is not None:
                requested_anchor_date = pd.Timestamp(anchor_date).to_pydatetime()
                if requested_anchor_date.tzinfo is not None:
                    requested_anchor_date = requested_anchor_date.replace(tzinfo=None)
                requested_anchor_date = pd.Timestamp(requested_anchor_date).normalize().to_pydatetime()

                # Move backward to the nearest valid trading day
                while not is_us_trading_day(requested_anchor_date):
                    requested_anchor_date -= timedelta(days=1)
            else:
                requested_anchor_date = get_last_completed_trading_day()
                requested_anchor_date = pd.Timestamp(requested_anchor_date).normalize().to_pydatetime()

            # Build the acquisition window in a way that matches the downstream
            # rolling-window contract:
            # - asof: visible window ends at anchor date
            # - start: visible window starts at anchor date
            if anchor_mode == "start":
                earliest_heatmap_date = requested_anchor_date

                # Approximate forward calendar span for the requested visible window,
                # then move to the nearest valid trading day on or after that date.
                requested_end_date = requested_anchor_date + timedelta(days=max(int(window_days) - 1, 0))
                requested_end_date = pd.Timestamp(requested_end_date).normalize().to_pydatetime()
                while not is_us_trading_day(requested_end_date):
                    requested_end_date += timedelta(days=1)
            else:
                # Default / "asof" behavior
                requested_end_date = requested_anchor_date
                earliest_heatmap_date = requested_end_date - timedelta(days=max(int(window_days) - 1, 0))

            raw_required_start_date = earliest_heatmap_date - timedelta(days=int(historical_buffer_days))
            raw_required_start_date = pd.Timestamp(raw_required_start_date).normalize().to_pydatetime()

            required_start_date = raw_required_start_date
            while not is_us_trading_day(required_start_date):
                required_start_date += timedelta(days=1)

            logger.info(
                f"[Scenario B] {ticker}: "
                f"window_days={window_days}, anchor_mode={anchor_mode}, "
                f"anchor_date={requested_anchor_date:%Y-%m-%d}, "
                f"raw_required_start={raw_required_start_date:%Y-%m-%d}, "
                f"adjusted_required_start={required_start_date:%Y-%m-%d}, "
                f"requested_end={requested_end_date:%Y-%m-%d}, "
                f"historical_buffer_days={historical_buffer_days}, "
                f"non_persistent=True"
            )

            # DB-first read across the full required window
            db_data = self._fetch_ohlcv_data_from_db(
                ticker,
                required_start_date,
                requested_end_date,
            )

            db_count = 0 if db_data is None else len(db_data)

            # Normalize DB index and build actual DB trading-date set
            actual_db_dates = set()
            if db_data is not None and not db_data.empty:
                db_data = db_data.copy().sort_index()
                db_index = pd.DatetimeIndex(db_data.index)
                if db_index.tz is not None:
                    db_index = db_index.tz_localize(None)
                db_data.index = db_index
                actual_db_dates = {ts.date() for ts in db_index}
            else:
                db_data = None

            # Build expected trading-session sequence for the required window
            expected_trading_dates = []
            cursor = required_start_date
            while cursor <= requested_end_date:
                if is_us_trading_day(cursor):
                    expected_trading_dates.append(cursor.date())
                cursor += timedelta(days=1)

            expected_position = {d: i for i, d in enumerate(expected_trading_dates)}

            # Identify missing trading sessions
            missing_trading_dates = sorted(
                d for d in expected_trading_dates
                if d not in actual_db_dates
            )

            # Compress missing trading sessions into contiguous expected-session ranges
            missing_ranges = []
            if missing_trading_dates:
                range_start = missing_trading_dates[0]
                prev_date = missing_trading_dates[0]

                for curr_date in missing_trading_dates[1:]:
                    if expected_position[curr_date] == expected_position[prev_date] + 1:
                        prev_date = curr_date
                    else:
                        missing_ranges.append((
                            datetime.combine(range_start, datetime.min.time()),
                            datetime.combine(prev_date, datetime.min.time()),
                        ))
                        range_start = curr_date
                        prev_date = curr_date

                missing_ranges.append((
                    datetime.combine(range_start, datetime.min.time()),
                    datetime.combine(prev_date, datetime.min.time()),
                ))

            logger.info(
                f"[Scenario B] {ticker}: missing_ranges="
                f"{[(s.strftime('%Y-%m-%d'), e.strftime('%Y-%m-%d')) for s, e in missing_ranges]}"
            )

            # Gap-fill only the missing ranges; never persist from Scenario B
            fetched_frames = []
            yf_rows = 0

            for gap_start, gap_end in missing_ranges:
                if gap_start > gap_end:
                    continue

                gap_start = pd.Timestamp(gap_start).normalize().to_pydatetime()
                gap_end = pd.Timestamp(gap_end).normalize().to_pydatetime()

                gap_df = self._fetch_ohlcv_data_from_yfinance(
                    ticker,
                    gap_start,
                    gap_end,
                    save_to_db=False,
                )

                if gap_df is not None and not gap_df.empty:
                    gap_df = gap_df.copy()
                    gap_index = pd.DatetimeIndex(gap_df.index)
                    if gap_index.tz is not None:
                        gap_index = gap_index.tz_localize(None)
                    gap_df.index = gap_index

                    fetched_frames.append(gap_df)
                    yf_rows += len(gap_df)

            # Merge with DB precedence on overlaps
            frames = []
            if db_data is not None and not db_data.empty:
                frames.append(db_data)

            frames.extend(fetched_frames)

            if not frames:
                logger.error(f"[Scenario B] No OHLCV data assembled for {ticker}")
                return None

            combined = pd.concat(frames).sort_index()

            # DB precedence: DB data is concatenated first
            overlap_count = int(combined.index.duplicated(keep="first").sum())
            combined = combined[~combined.index.duplicated(keep="first")]

            # Canonicalize final frame
            combined = combined.sort_index()
            combined = combined.loc[
                (combined.index >= pd.Timestamp(required_start_date)) &
                (combined.index <= pd.Timestamp(requested_end_date))
            ]

            if combined.empty:
                logger.error(f"[Scenario B] Combined OHLCV frame is empty for {ticker}")
                return None

            logger.info(
                f"[Scenario B] {ticker}: "
                f"db_rows={db_count}, gaps={len(missing_ranges)}, "
                f"yf_rows={yf_rows}, overlap_resolved_db_wins={overlap_count}, "
                f"final_rows={len(combined)}, "
                f"final_window={combined.index.min():%Y-%m-%d}→{combined.index.max():%Y-%m-%d}"
            )

            return combined

        except Exception as e:
            logger.error(f"[Scenario B] Error assembling OHLCV data for {ticker}: {e}")
            return None


    def _get_sufficient_ohlcv_data(self, ticker: str, periods_needed: int = 200, save_to_db: bool = True) -> Optional[pd.DataFrame]:
        """
        Get sufficient OHLCV data for technical analysis calculations
        
        Args:
            ticker: Stock ticker symbol
            periods_needed: Number of periods needed for calculations (default 200 for 200-day MA)
            save_to_db: Whether to save fetched data to database
            
        Returns:
            DataFrame with sufficient OHLCV data or None if insufficient
        """
        # Calculate date range needed
        end_date = datetime.now()
        
        # Get approximately periods_needed trading days worth of calendar days
        # Assuming ~252 trading days per year, add buffer for weekends/holidays
        days_buffer = int(periods_needed * 4) + 30  # For 200 periods = ~824 days/~2.3 years ('5':~1030 days/~3 years)
        start_date = end_date - timedelta(days=days_buffer)
        
        logger.info(f"🔍 Getting OHLCV data for {ticker}: need {periods_needed} periods, fetching {days_buffer} calendar days")
        
        # Try database first
        db_data = self._fetch_ohlcv_data_from_db(ticker, start_date, end_date)
        
        if db_data is not None and len(db_data) >= periods_needed:
            logger.info(f"✅ Sufficient database data for {ticker}: {len(db_data)} records")
            return db_data
        
        # Fallback to yfinance if insufficient database data
        if db_data is not None:
            logger.info(f"⚠️ Insufficient database data for {ticker}: {len(db_data)} < {periods_needed} needed")
        
        yf_data = self._fetch_ohlcv_data_from_yfinance(ticker, start_date, end_date, save_to_db=save_to_db)
        
        if yf_data is not None and len(yf_data) >= periods_needed:
            logger.info(f"✅ Sufficient yfinance data for {ticker}: {len(yf_data)} records")
            return yf_data
        elif yf_data is not None:
            logger.warning(f"⚠️ Insufficient yfinance data for {ticker}: {len(yf_data)} < {periods_needed} needed")
            return yf_data  # Return what we have, indicators will handle insufficient data
        else:
            logger.error(f"❌ No OHLCV data available for {ticker}")
            return None

    # A private helper that calls the new indicator engine (12/7/25; GPT+)    
    def _compute_indicators_with_engine(
        self,
        df: pd.DataFrame,
        config: Dict[str, Any] | None = None,
    ) -> pd.DataFrame:
        """
        Enrich an OHLCV DataFrame with Option-C indicator columns using the
        new TA Rule Engine preprocessor (indicator_preprocessor.compute_all_indicators).

        This is a parallel path that does NOT alter or depend on the legacy
        pandas-ta-classic logic. It simply returns a new DataFrame with the
        same index plus additional indicator columns.
        """

        return compute_all_indicators(df, config=config)        

    # New public method that fetches OHLCV via the existing DB/yfinance logic, runs the new `compute_all_indicators`, 
    # returns a DataFrame enriched with Option C indicator columns. (12/7/25; GPT+)   

    def calculate_optionc_indicators(
        self,
        ticker: str,
        save_to_db: bool = False,
        config: Dict[str, Any] | None = None,
        rules_path: Union[str, Path] = "master_rules_normalized.json",
        ohlcv_request: Dict[str, Any] | None = None,
    ) -> Optional[pd.DataFrame]:
        """
        Fetch sufficient OHLCV data for `ticker` and compute Option-C indicators
        using the TA Rule Engine preprocessor.

        - If `TA_RULES_ENGINE` is enabled and `config` is None, we will build a
          rulebook-driven compute config from `master_rules_normalized.json`.
        - Otherwise we use the provided `config` (or fall back to the preprocessor default).

        Returns:
            DataFrame with OHLCV + indicator columns, or None on failure.
        """
        if ohlcv_request and ohlcv_request.get("mode") == "rolling_heatmap_scenario_b":
            df = self._get_ohlcv_data_for_heatmap_scenario_b(
                ticker=ticker,
                window_days=int(ohlcv_request["window_days"]),
                anchor_mode=str(ohlcv_request["anchor_mode"]),
                anchor_date=ohlcv_request.get("anchor_date"),
                historical_buffer_days=int(ohlcv_request.get("historical_buffer_days", 435)),
            )
        else:
            df = self._get_sufficient_ohlcv_data(
                ticker=ticker,
                periods_needed=200,
                save_to_db=save_to_db,
            )

        if df is None or df.empty:
            logger.error(f"Unable to retrieve sufficient OHLCV data for {ticker}")
            return None

        # When TA_RULES_ENGINE is enabled, prefer a rulebook-driven compute config.
        # This eliminates drift against indicator_preprocessor.DEFAULT_CONFIG.
        if (
            config is None
            and TA_RULES_ENGINE
            and RulesRepository is not None
            and build_compute_config is not None
        ):
            try:
                repo = RulesRepository.from_file(_resolve_rulebook_path(rules_path)) #repo = RulesRepository.from_file(rules_path)
                config = build_compute_config(repo)
            except Exception as e:
                logger.warning(
                    f"[TA_RULES_ENGINE] Unable to build rulebook-driven compute config: {e}"
                )

        if DEBUG_DF_COLUMNS:
            # ---- DEBUG: confirm which config path we’re using ----
            logger.info("=== DEBUG CONFIG PATH MARKER v1 ===")
            logger.info(f"[TA_RULES_ENGINE] enabled={TA_RULES_ENGINE} config_type={type(config)} config_is_none={config is None}")

            try:
                if isinstance(config, dict):
                    bb = config.get("BB")
                    slope_cfg = config.get("SLOPE")
                    sma_cfg = config.get("SMA")
                    atrp_cfg = config.get("ATRP")
                    
                    logger.info(f"[TA_RULES_ENGINE] HMA config slice: {config.get('HMA')}")
                    logger.info(f"[TA_RULES_ENGINE] BB config slice: {bb}")
                    logger.info(f"[TA_RULES_ENGINE] SMA config slice: {sma_cfg}")
                    logger.info(f"[TA_RULES_ENGINE] ATRP config slice: {atrp_cfg}")
                    logger.info(f"[TA_RULES_ENGINE] SLOPE config slice: {slope_cfg}")
                else:
                    logger.info("[TA_RULES_ENGINE] No config dict passed to preprocessor (will use preprocessor defaults).")
            except Exception as e:
                logger.warning(f"[TA_RULES_ENGINE] Unable to log config slices: {e}")

        df_ind = self._compute_indicators_with_engine(df, config=config)

        # ---- DEBUG: inspect emitted columns for alias wiring ----
        #logger.info("=== Option-C indicator DF columns (sample) ===")
        #logger.info(sorted(df_ind.columns))

        # Or (recommended) filtered view:
        if DEBUG_DF_COLUMNS:
            logger.info("=== Columns containing BB/MACD/CCI/UO/Ultimate/HMA ===")
            logger.info(
                sorted(
                    c for c in df_ind.columns
                    if (
                        "BB" in c
                        or "MACD" in c
                        or "CCI" in c
                        or "UO" in c
                        or "Ultimate" in c
                        or "HMA" in c
                    )
                )
            )
            logger.info("=== END columns ===")

        if DEBUG_DF_COLUMNS:
            logger.info("=== Columns containing SMA / slope / ATRP ===")
            logger.info(
                sorted(
                    c for c in df_ind.columns
                    if (
                        "SMA" in c
                        or "slope" in c
                        or "ATRP" in c
                    )
                )
            )
            logger.info("=== END columns: SMA/Slope/ATRP===")

        return df_ind


    def _calculate_technical_indicators_optionc(
        self,
        ticker: str,
        save_to_db: bool = False,
        config: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """
        New-engine variant of calculate_technical_indicators().

        Uses:
          - calculate_optionc_indicators() to compute Option-C indicator columns
          - Existing *_signal helper methods to generate legacy-style signals

        Returns a dict shaped like the legacy implementation: a flat mapping
        of indicator values and their signals. For now this covers the subset
        of indicators we currently compute via indicator_preprocessor:
          - RSI(14)
          - MACD(12,26,9)
          - Stochastic (14,3,3)
          - SMA/EMA (20, 50, 200)
          - Bollinger (20, 2σ) is computed but not yet used in signals.
        """
        logger.info(f"🎯 [NEW ENGINE] Calculating Option-C technical indicators for {ticker}")

        # Use the existing DB-first OHLCV pipeline + preprocessor
        df_ind = self.calculate_optionc_indicators(
            ticker=ticker,
            save_to_db=save_to_db,
            config=config,
        )

        if df_ind is None or df_ind.empty or len(df_ind) < 50:
            logger.error(
                f"❌ [NEW ENGINE] Insufficient data for {ticker}: "
                f"{0 if df_ind is None else len(df_ind)} records"
            )
            return {
                "ticker": ticker,
                "error": True,
                "error_message": "Insufficient OHLCV data for technical analysis (Option-C engine)",
                "data_source": "error",
            }

        indicators: Dict[str, Any] = {}

        latest = df_ind.iloc[-1]
        # Index is usually DatetimeIndex; be defensive
        if hasattr(df_ind.index[-1], "date"):
            latest_date = df_ind.index[-1].date()
        else:
            latest_date = None

        # ------------------ RSI (14) ------------------
        if "RSI_14" in df_ind.columns and not pd.isna(latest["RSI_14"]):
            rsi_val = float(latest["RSI_14"])
            indicators["rsi_14"] = rsi_val
            indicators["rsi_signal"] = self._generate_rsi_signal(rsi_val)

        # ------------------ MACD (12,26,9) ------------------
        macd_cols = {"MACD_12_26_9_line", "MACD_12_26_9_signal", "MACD_12_26_9_hist"}
        if macd_cols.issubset(df_ind.columns):
            macd_line = float(latest["MACD_12_26_9_line"])
            macd_signal = float(latest["MACD_12_26_9_signal"])
            macd_hist = float(latest["MACD_12_26_9_hist"])

            indicators["macd_value"] = macd_line
            indicators["macd_signal"] = macd_signal
            indicators["macd_histogram"] = macd_hist

            histogram_list = (
                df_ind["MACD_12_26_9_hist"].dropna().tolist()
                if "MACD_12_26_9_hist" in df_ind.columns
                else []
            )

            indicators["macd_signal_interpretation"] = self._generate_macd_signal(
                macd_value=macd_line,
                signal_value=macd_signal,
                fast=12,
                slow=26,
                signal_period=9,
                histogram_data=histogram_list,
            )

        # ------------------ Stochastic (14,3,3) ------------------
        if {"STOCHK_14_3_3", "STOCHD_14_3_3"}.issubset(df_ind.columns):
            k_val = float(latest["STOCHK_14_3_3"])
            d_val = float(latest["STOCHD_14_3_3"])
            indicators["stoch_k"] = k_val
            indicators["stoch_d"] = d_val
            indicators["stoch_signal"] = self._generate_stochastic_signal(k_val, d_val)

        # ------------------ Moving Averages (20, 50, 200) ------------------
        close_latest = float(latest["Close"]) if "Close" in df_ind.columns else None
        ma_periods = [20, 50, 200]

        for period in ma_periods:
            sma_col = f"SMA_{period}"
            ema_col = f"EMA_{period}"

            # SMA
            if sma_col in df_ind.columns and not pd.isna(latest[sma_col]):
                sma_val = float(latest[sma_col])
                indicators[f"sma_{period}"] = sma_val
                if close_latest is not None:
                    indicators[f"sma_{period}_signal"] = self._generate_ma_signal(
                        close_latest, sma_val
                    )

            # EMA (only for those we actually compute → 20, 50 right now)
            if ema_col in df_ind.columns and not pd.isna(latest[ema_col]):
                ema_val = float(latest[ema_col])
                indicators[f"ema_{period}"] = ema_val
                if close_latest is not None:
                    indicators[f"ema_{period}_signal"] = self._generate_ma_signal(
                        close_latest, ema_val
                    )

        # ------------------ ADX (14) + DI+/DI- ------------------ (12/8, GPT+)
        if {"ADX_14", "DIp_14", "DIn_14"}.issubset(df_ind.columns):
            adx_val = float(latest["ADX_14"])
            plus_di = float(latest["DIp_14"])
            minus_di = float(latest["DIn_14"])

            indicators["adx_value"] = adx_val
            indicators["plus_di"] = plus_di
            indicators["minus_di"] = minus_di
            indicators["adx_signal"] = self._generate_adx_signal(
                adx_value=adx_val,
                plus_di=plus_di,
                minus_di=minus_di,
            )

        # NOTE:
        #  - This block is building the *legacy-style* `technical_indicators` dict
        #    (values + *_signal helpers) for the existing Streamlit tables.
        #  - The Option-C preprocessor now computes additional columns (e.g., ROC_*,
        #    WILLR_*), and the rule-engine/rolling-heatmap path can consume them.
        #  - However, we have not yet added legacy-style mappings/signals for those
        #    indicators in this dict. When/if we want them to appear in the legacy
        #    tables, we should add explicit mappings here.

        return indicators

    @staticmethod
    def _rolling_midrank_percentile(
        series: pd.Series,
        lookback: int,
    ) -> pd.Series:
        """
        Return the rolling percentile rank of the current observation within
        its own trailing history using the midrank convention.

        Percentile =
            (# observations below current
             + 0.5 * # observations equal to current)
            / lookback

        A complete valid lookback is required. Incomplete or invalid windows
        remain NaN.
        """
        s = pd.to_numeric(series, errors="coerce").astype("float64")

        def _rank_current(values: np.ndarray) -> float:
            arr = np.asarray(values, dtype="float64")

            if arr.size != lookback or np.isnan(arr).any():
                return np.nan

            current = arr[-1]
            lower = np.sum(arr < current)
            equal = np.sum(arr == current)

            return float((lower + 0.5 * equal) / arr.size)

        return s.rolling(
            window=lookback,
            min_periods=lookback,
        ).apply(
            _rank_current,
            raw=True,
        )

    @staticmethod
    def _classify_bb_bw_state(
        percentile: pd.Series,
        boundaries: Tuple[float, float, float, float],
    ) -> pd.Series:
        """
        Classify an initialized BB_BW historical percentile into the approved
        five-state volatility vocabulary.

        Boundary equality is intentional:
          p < p1            -> Very Compressed
          p1 <= p < p2      -> Compressed
          p2 <= p <= p3     -> Normal
          p3 < p <= p4      -> Expanded
          p > p4            -> Very Expanded
        """
        p1, p2, p3, p4 = boundaries

        out = pd.Series(
            pd.NA,
            index=percentile.index,
            dtype="object",
        )

        valid = percentile.notna()

        out.loc[
            valid & (percentile < p1)
        ] = "Very Compressed"

        out.loc[
            valid
            & (percentile >= p1)
            & (percentile < p2)
        ] = "Compressed"

        out.loc[
            valid
            & (percentile >= p2)
            & (percentile <= p3)
        ] = "Normal"

        out.loc[
            valid
            & (percentile > p3)
            & (percentile <= p4)
        ] = "Expanded"

        out.loc[
            valid & (percentile > p4)
        ] = "Very Expanded"

        return out

    @staticmethod
    def _classify_bb_bw_direction(
        series: pd.Series,
        tolerance: float,
    ) -> Tuple[pd.Series, pd.Series]:
        """
        Classify one-bar BB_BW direction from raw fractional Bandwidth.

        Relative change =
            current_BB_BW / prior_BB_BW - 1

        Direction:
          change > +tolerance -> Expanding
          change < -tolerance -> Contracting
          otherwise           -> Stable

        Exact +/- tolerance is Stable. Direction remains missing when either
        the current or prior BB_BW observation is unavailable.

        Returns:
            (relative_change, direction)
        """
        s = pd.to_numeric(series, errors="coerce").astype("float64")
        prior = s.shift(1)

        relative_change = (s / prior) - 1.0
        relative_change = relative_change.replace(
            [np.inf, -np.inf],
            np.nan,
        )

        direction = pd.Series(
            pd.NA,
            index=s.index,
            dtype="object",
        )

        valid = (
            s.notna()
            & prior.notna()
            & relative_change.notna()
        )

        # Treat floating-point representations of the exact +/- tolerance
        # boundaries as equal to the boundary. This preserves the approved
        # semantic contract that exact threshold values are Stable.
        at_upper_boundary = pd.Series(
            np.isclose(
                relative_change.to_numpy(dtype="float64"),
                tolerance,
                rtol=1e-12,
                atol=1e-12,
            ),
            index=relative_change.index,
        )

        at_lower_boundary = pd.Series(
            np.isclose(
                relative_change.to_numpy(dtype="float64"),
                -tolerance,
                rtol=1e-12,
                atol=1e-12,
            ),
            index=relative_change.index,
        )

        expanding = (
            valid
            & (relative_change > tolerance)
            & ~at_upper_boundary
        )

        contracting = (
            valid
            & (relative_change < -tolerance)
            & ~at_lower_boundary
        )

        stable = (
            valid
            & ~expanding
            & ~contracting
        )

        direction.loc[expanding] = "Expanding"
        direction.loc[contracting] = "Contracting"
        direction.loc[stable] = "Stable"

        return relative_change, direction

    @staticmethod
    def _confirmed_swing_low_5bar(series: pd.Series) -> pd.Series:
        """
        Identify five-bar structural swing lows on the actual pivot date.

        A pivot at t is lower than the two lows before and two lows after.
        Because two future trading bars are required, the pivot becomes
        knowable only at t+2. Consumers must emit any divergence event
        on or after that confirmation date rather than back-painting it.
        """
        s = pd.to_numeric(series, errors="coerce")

        valid = (
            s.notna()
            & s.shift(1).notna()
            & s.shift(2).notna()
            & s.shift(-1).notna()
            & s.shift(-2).notna()
        )

        return (
            valid
            & (s < s.shift(1))
            & (s < s.shift(2))
            & (s < s.shift(-1))
            & (s < s.shift(-2))
        )

    @staticmethod
    def _confirmed_swing_high_5bar(series: pd.Series) -> pd.Series:
        """
        Identify five-bar structural swing highs on the actual pivot date.

        A pivot at t is higher than the two highs before and two highs after.
        The pivot becomes knowable only at t+2.
        """
        s = pd.to_numeric(series, errors="coerce")

        valid = (
            s.notna()
            & s.shift(1).notna()
            & s.shift(2).notna()
            & s.shift(-1).notna()
            & s.shift(-2).notna()
        )

        return (
            valid
            & (s > s.shift(1))
            & (s > s.shift(2))
            & (s > s.shift(-1))
            & (s > s.shift(-2))
        )


    @classmethod
    def _build_mfi_divergence_context(
        cls, df_ind: pd.DataFrame
    ) -> Dict[str, Dict[str, Any]]:
        """Confirmed price-pivot/local-MFI nonconfirmation (A-prime).

        Event truth is dated at the second price pivot's confirmation bar.
        This never changes the primary MFI Signal or score.
        """
        output: Dict[str, Dict[str, Any]] = {}
        if not {"Low", "High"}.issubset(df_ind.columns):
            return output
        if df_ind.index.has_duplicates:
            raise ValueError("MFI divergence requires unique history dates")

        df = df_ind.sort_index()
        prices = {
            "Bullish": pd.to_numeric(df["Low"], errors="coerce").astype("float64"),
            "Bearish": pd.to_numeric(df["High"], errors="coerce").astype("float64"),
        }
        for side, series in prices.items():
            prices[side] = series.where(np.isfinite(series) & (series > 0.0))

        pivots = {
            "Bullish": np.flatnonzero(
                cls._confirmed_swing_low_5bar(prices["Bullish"]).to_numpy()
            ),
            "Bearish": np.flatnonzero(
                cls._confirmed_swing_high_5bar(prices["Bearish"]).to_numpy()
            ),
        }

        for period in (10, 14, 30):
            key = f"MFI_{period}"
            if key not in df.columns:
                continue
            mfi = pd.to_numeric(df[key], errors="coerce").to_numpy(dtype="float64")
            events: Dict[Any, List[Dict[str, Any]]] = {}
            evaluations: Dict[Any, Dict[str, str]] = {}

            for side in ("Bullish", "Bearish"):
                price_array = prices[side].to_numpy(dtype="float64")
                for previous, current in zip(pivots[side][:-1], pivots[side][1:]):
                    event_pos = current + 2
                    event_date = df.index[event_pos]
                    status = evaluations.setdefault(event_date, {})
                    p0, p1 = float(price_array[previous]), float(price_array[current])
                    price_extends = p1 < p0 if side == "Bullish" else p1 > p0
                    if not price_extends:
                        status[side] = "None"
                        continue

                    w0 = mfi[previous - 2:previous + 3]
                    w1 = mfi[current - 2:current + 3]
                    if (len(w0) != 5 or len(w1) != 5
                            or not np.isfinite(w0).all()
                            or not np.isfinite(w1).all()):
                        status[side] = "Unavailable"
                        continue

                    extreme = np.min if side == "Bullish" else np.max
                    m0, m1 = float(extreme(w0)), float(extreme(w1))
                    qualifies = m1 > m0 if side == "Bullish" else m1 < m0
                    status[side] = side if qualifies else "None"
                    if not qualifies:
                        continue

                    def extreme_pos(pivot: int, window: np.ndarray, value: float) -> int:
                        candidates = np.flatnonzero(window == value) + pivot - 2
                        return int(min(candidates, key=lambda j: (abs(j - pivot), j)))

                    m0_pos = extreme_pos(previous, w0, m0)
                    m1_pos = extreme_pos(current, w1, m1)
                    events.setdefault(event_date, []).append({
                        "direction": side,
                        "prior_pivot_date": pd.Timestamp(df.index[previous]).date().isoformat(),
                        "current_pivot_date": pd.Timestamp(df.index[current]).date().isoformat(),
                        "confirmation_date": pd.Timestamp(event_date).date().isoformat(),
                        "prior_price": p0,
                        "current_price": p1,
                        "prior_mfi_extreme_date": pd.Timestamp(df.index[m0_pos]).date().isoformat(),
                        "current_mfi_extreme_date": pd.Timestamp(df.index[m1_pos]).date().isoformat(),
                        "prior_mfi_extreme": m0,
                        "current_mfi_extreme": m1,
                        "price_delta_pct": 100.0 * (p1 / p0 - 1.0),
                        "mfi_delta_points": m1 - m0,
                        "price_basis": "Low" if side == "Bullish" else "High",
                    })
            output[key] = {"events": events, "evaluations": evaluations}
        return output



    @staticmethod
    def _build_mfi_failure_swing_context(
        df_ind: pd.DataFrame
    ) -> Dict[str, Dict[str, Any]]:
        """Causal MFI 20/80 failure swings; no change to Signal or score."""
        if df_ind.index.has_duplicates:
            raise ValueError("MFI failure swings require unique history dates")
        df = df_ind.sort_index()
        output: Dict[str, Dict[str, Any]] = {}

        for period in (10, 14, 30):
            key = f"MFI_{period}"
            if key not in df.columns:
                continue
            values = pd.to_numeric(
                df[key], errors="coerce"
            ).to_numpy(dtype="float64")
            events: Dict[Any, List[Dict[str, Any]]] = {}
            evaluations: Dict[Any, Dict[str, str]] = {}
            active = None

            def oriented(value: float, direction: str) -> float:
                return value if direction == "Bullish" else 100.0 - value

            def arm(direction: str, i: int) -> Dict[str, Any]:
                return {"direction": direction, "stage": "Extreme", "a": i}

            for i, value in enumerate(values):
                when = df.index[i]
                if not np.isfinite(value) or not 0.0 <= value <= 100.0:
                    active = None
                    evaluations[when] = {"status": "Unavailable"}
                    continue

                if active is None:
                    if value <= 20.0:
                        active = arm("Bullish", i)
                    elif value >= 80.0:
                        active = arm("Bearish", i)
                else:
                    direction = active["direction"]
                    x = oriented(value, direction)
                    stage = active["stage"]
                    confirmed = False

                    if stage == "Extreme":
                        if x <= 20.0:
                            if x < oriented(values[active["a"]], direction):
                                active["a"] = i
                        else:
                            active.update(stage="Recovery", b=i)

                    elif stage == "Recovery":
                        if x <= 20.0:
                            active = arm(direction, i)
                        elif x > oriented(values[active["b"]], direction):
                            active["b"] = i
                        elif x < oriented(values[active["b"]], direction):
                            active.update(stage="Retest", c=i)

                    elif stage == "Retest":
                        if x <= 20.0:
                            active = arm(direction, i)
                        elif x < oriented(values[active["c"]], direction):
                            active["c"] = i
                        elif x > oriented(values[active["c"]], direction):
                            active.update(stage="Turned", turn=i)
                            confirmed = x > oriented(
                                values[active["b"]], direction
                            )

                    elif stage == "Turned":
                        if x <= 20.0:
                            active = arm(direction, i)
                        elif x < oriented(values[active["c"]], direction):
                            active.update(stage="Retest", c=i)
                            active.pop("turn", None)
                        else:
                            confirmed = x > oriented(
                                values[active["b"]], direction
                            )

                    if confirmed:
                        a, b, c, turn = (
                            active[k] for k in ("a", "b", "c", "turn")
                        )
                        dates = df.index

                        def date_at(pos: int) -> str:
                            return pd.Timestamp(
                                dates[pos]
                            ).date().isoformat()

                        events.setdefault(when, []).append({
                            "direction": direction,
                            "extreme_date": date_at(a),
                            "extreme_mfi": float(values[a]),
                            "recovery_date": date_at(b),
                            "recovery_mfi": float(values[b]),
                            "retest_date": date_at(c),
                            "retest_mfi": float(values[c]),
                            "retest_turn_date": date_at(turn),
                            "confirmation_date": date_at(i),
                            "completion_mfi": float(value),
                            "breakout_level": float(values[b]),
                            "breakout_delta_points": float(
                                value - values[b]
                            ),
                            "extreme_boundary": (
                                20.0 if direction == "Bullish" else 80.0
                            ),
                        })
                        active = None

                    # Opposite extreme supersedes an unfinished setup.
                    # A new episode can start on a completion session.
                    if value <= 20.0 and (
                        active is None
                        or active["direction"] == "Bearish"
                    ):
                        active = arm("Bullish", i)
                    elif value >= 80.0 and (
                        active is None
                        or active["direction"] == "Bullish"
                    ):
                        active = arm("Bearish", i)

                if when in events:
                    evaluations[when] = {
                        "status": "Confirmed",
                        "direction": events[when][0]["direction"],
                    }
                elif active is None:
                    evaluations[when] = {"status": "None"}
                else:
                    evaluations[when] = {
                        "status": "Developing",
                        "direction": active["direction"],
                        "stage": active["stage"],
                    }

            output[key] = {
                "events": events,
                "evaluations": evaluations,
            }
        return output


    @staticmethod
    def _build_mfi_standing_context(
        df_ind: pd.DataFrame
    ) -> Dict[str, Dict[str, pd.Series]]:
        """Causal 252-session midrank standing for each available MFI period."""
        df = df_ind.sort_index()
        if df.index.has_duplicates:
            raise ValueError("MFI standing requires unique history dates")
        window = 252
        count = len(df)
        output: Dict[str, Dict[str, pd.Series]] = {}

        for period in (10, 14, 30):
            key = f"MFI_{period}"
            if key not in df.columns:
                continue
            values = pd.to_numeric(df[key], errors="coerce").to_numpy(dtype="float64")
            percentile = np.full(count, np.nan, dtype="float64")
            higher_count = np.full(count, np.nan, dtype="float64")
            if count >= window:
                windows = np.lib.stride_tricks.sliding_window_view(values, window)
                eligible = np.isfinite(windows).all(axis=1)
                current = windows[:, -1, None]
                lower = (windows < current).sum(axis=1)
                equal = (windows == current).sum(axis=1)
                higher = window - lower - equal
                percentile[window - 1:] = np.where(
                    eligible, 100.0 * (lower + 0.5 * equal) / window, np.nan
                )
                higher_count[window - 1:] = np.where(
                    eligible, higher, np.nan
                )
            output[key] = {
                "historical_percentile": pd.Series(percentile, index=df.index),
                "historical_higher_count": pd.Series(higher_count, index=df.index),
            }
        return output


    @staticmethod
    def _build_mfi_session_context(
        df_ind: pd.DataFrame,
    ) -> Dict[str, Dict[str, Any]]:
        """Full-history MFI predecessor, price/volume and extreme-zone facts."""
        if df_ind.index.has_duplicates:
            raise ValueError("MFI session context requires unique history dates")

        df = df_ind.sort_index()
        price_basis = "Adj Close" if "Adj Close" in df.columns else "Close"
        volume_basis = "Volume" if "Volume" in df.columns else "volume"

        def numeric_column(name: str, *, positive: bool) -> pd.Series:
            source = (
                df[name] if name in df.columns
                else pd.Series(np.nan, index=df.index)
            )
            values = pd.to_numeric(
                source, errors="coerce"
            ).astype("float64")
            allowed = np.isfinite(values) & (
                values > 0 if positive else values >= 0
            )
            return values.where(allowed)

        price = numeric_column(price_basis, positive=True)
        volume = numeric_column(volume_basis, positive=False)

        # MFI itself classifies raw money flow using H/L/Close typical price,
        # not the adjusted/closing-price display series.
        typical = (
            numeric_column("High", positive=True)
            + numeric_column("Low", positive=True)
            + numeric_column("Close", positive=True)
        ) / 3.0
        prior_typical = typical.shift(1)
        valid_flow = typical.notna() & prior_typical.notna() & volume.notna()
        flow_direction = pd.Series("Unavailable", index=df.index, dtype="object")
        flow_direction.loc[valid_flow & (volume > 0) & (typical > prior_typical)] = "Positive"
        flow_direction.loc[valid_flow & (volume > 0) & (typical < prior_typical)] = "Negative"
        flow_direction.loc[valid_flow & ((volume == 0) | (typical == prior_typical))] = "None"

        # Match VWMA's trailing-120 percentile convention; calculate only
        # once for all MFI periods, using complete valid volume windows.
        volume_percentile_120 = (
            volume.rolling(window=120, min_periods=120).rank(pct=True) * 100.0
        )
        output: Dict[str, Dict[str, Any]] = {}

        for period in (10, 14, 30):
            key = f"MFI_{period}"
            if key not in df.columns:
                continue

            raw = pd.to_numeric(
                df[key], errors="coerce"
            ).astype("float64")
            mfi = raw.where(np.isfinite(raw) & raw.between(0, 100))
            prior = mfi.shift(1)

            average_volume = volume.rolling(
                window=period, min_periods=period
            ).mean().replace(0.0, np.nan)
            volume_ratio = (volume / average_volume).replace(
                [np.inf, -np.inf], np.nan
            )

            durations = pd.Series(
                np.nan, index=df.index, dtype="float64"
            )
            lower_bounds = pd.Series(
                False, index=df.index, dtype="bool"
            )
            transitions = pd.Series(
                "", index=df.index, dtype="object"
            )

            prior_zone = None
            consecutive = 0
            truncated_start = False

            for pos, (date, number) in enumerate(mfi.items()):
                if pd.isna(number):
                    prior_zone, consecutive, truncated_start = (
                        None, 0, False
                    )
                    continue

                zone = (
                    "Oversold" if number <= 25 else
                    "Overbought" if number >= 75 else None
                )
                previous = prior.iloc[pos]

                if zone is None:
                    prior_zone, consecutive, truncated_start = (
                        None, 0, False
                    )
                elif zone == prior_zone:
                    consecutive += 1
                    durations.at[date] = consecutive
                    lower_bounds.at[date] = truncated_start
                else:
                    consecutive = 1
                    truncated_start = pd.isna(previous)
                    durations.at[date] = consecutive
                    lower_bounds.at[date] = truncated_start
                    prior_zone = zone

                if pd.notna(previous):
                    changes = []

                    if previous <= 25 and number > 25:
                        changes.append("Exited Oversold")
                    if previous >= 75 and number < 75:
                        changes.append("Exited Overbought")
                    if previous > 25 and number <= 25:
                        changes.append("Entered Oversold")
                    if previous < 75 and number >= 75:
                        changes.append("Entered Overbought")

                    if changes:
                        transitions.at[date] = "; ".join(changes)

            output[key] = {
                "prior_value": prior,
                "extreme_duration": durations,
                "extreme_duration_at_least": lower_bounds,
                "zone_transition": transitions,
                "price_current": price,
                "price_prior": price.shift(1),
                "volume_current": volume,
                "volume_prior": volume.shift(1),
                "volume_ratio": volume_ratio,
                "volume_percentile_120": volume_percentile_120,
                "typical_price_current": typical,
                "typical_price_prior": prior_typical,
                "flow_direction": flow_direction,
                "price_basis": price_basis,
            }

        return output


    @staticmethod
    def _build_willr_momentum_events(values, dates):
        """Dated recognition only; NaN interrupts an episode. No scoring."""
        events = {}
        for direction in ("Bullish", "Bearish"):
            bullish = direction == "Bullish"

            def extreme(v):
                return v < -80.0 if bullish else v > -20.0

            def advances(a, b):
                # Compare original values; do not reflect around -50.
                return a > b if bullish else a < b

            active = None
            for i, value in enumerate(values):
                if not np.isfinite(value) or not -100.0 <= value <= 0.0:
                    active = None
                    continue
                if extreme(value):
                    active = {"origin": i, "stage": "Extreme"}
                    continue
                if active is None or i - active["origin"] > 20:
                    active = None
                    continue
                stage = active["stage"]
                developing = False
                confirmed = False
                if stage == "Extreme":
                    active.update(stage="Reaction", exit=i, reaction=i)
                elif stage == "Reaction":
                    reaction = values[active["reaction"]]
                    if advances(value, reaction):
                        active["reaction"] = i
                    elif advances(reaction, value):
                        active.update(stage="Retest", retest=i)
                elif stage == "Retest":
                    retest = values[active["retest"]]
                    if advances(retest, value):
                        active["retest"] = i
                    elif advances(value, retest):
                        active.update(stage="Developed", turn=i)
                        developing = True
                        confirmed = advances(value, values[active["reaction"]])
                elif stage == "Developed":
                    # Retain the original dated failed retest until expiry,
                    # same-side extreme re-entry, or strict structural break.
                    confirmed = advances(value, values[active["reaction"]])
                if developing or confirmed:
                    event = {
                        "direction": direction,
                        "status": "Confirmed" if confirmed else "Developing",
                        "event_date": dates[i],
                        "event_value": float(value),
                        "origin_age": i - active["origin"],
                        "boundary": -80.0 if bullish else -20.0,
                    }
                    for field in ("origin", "exit", "reaction", "retest", "turn"):
                        pos = active[field]
                        event[f"{field}_date"] = dates[pos]
                        event[f"{field}_value"] = float(values[pos])
                    if confirmed:
                        event["breakout_pps"] = float(value - values[active["reaction"]])
                    events.setdefault(i, []).append(event)
                    if confirmed:
                        active = None
        return events

    @staticmethod
    def _build_willr_event_context(df_ind: pd.DataFrame) -> Dict[str, Dict[Any, Any]]:
        """WILLR-only full-history evidence; never modify values or scores.

        Rule facts use original observed rows (matching DSL window semantics).
        Secondary events use contiguous, numerically verified trading sessions.
        Price-adjustment provenance is not certified by formula agreement.
        """
        periods = [n for n in (5, 14, 20) if f"WILLR_{n}" in df_ind.columns]
        if not periods or df_ind.empty:
            return {}
        df = df_ind.sort_index()
        if not isinstance(df.index, pd.DatetimeIndex) or df.index.hasnans:
            return {}
        days = df.index.tz_localize(None).normalize()
        if days.has_duplicates:
            return {}
        expected = pd.DatetimeIndex([
            d for d in pd.date_range(days[0], days[-1], freq="D")
            if is_us_trading_day(d.to_pydatetime())
        ])
        if not days.isin(expected).all():
            # Do not silently treat an unexpected date as an expected session.
            return {}
        date_labels = [d.date().isoformat() for d in expected]
        locations = expected.get_indexer(days)
        actual_dates = [d.date().isoformat() for d in days]

        def numeric(name):
            if name not in df.columns:
                return pd.Series(np.nan, index=df.index, dtype="float64")
            return pd.to_numeric(df[name], errors="coerce").astype("float64")

        def grid(series):
            return pd.Series(series.to_numpy(), index=days).reindex(expected)

        def finite(value):
            return float(value) if np.isfinite(value) else None

        def bounded(value):
            return np.isfinite(value) and -100.0 <= value <= 0.0

        def point(series, i):
            return finite(series.iloc[i]) if i >= 0 else None

        def direction(now, old):
            if now is None or old is None:
                return "Unavailable"
            return "Rising" if now > old else "Falling" if now < old else "Unchanged"

        def extreme_date(series, boundary, i, period):
            # Called only for a complete, numerically verified range. Match
            # the exact High/Low and use the latest session when prices tie.
            start = i - period + 1
            if start < 0 or boundary is None:
                return None
            matches = np.flatnonzero(series.iloc[start:i + 1].to_numpy() == boundary)
            return date_labels[start + int(matches[-1])] if matches.size else None

        # Exactly the price/High/Low column-selection convention used by the
        # preprocessor. No basis conversion, data fetch, or persistence.
        price_basis = "Adj Close" if "Adj Close" in df.columns else "Close"
        close = grid(numeric(price_basis))
        high = grid(numeric("High" if "High" in df.columns else "high"))
        low = grid(numeric("Low" if "Low" in df.columns else "low"))
        volume = grid(numeric("Volume" if "Volume" in df.columns else "volume"))
        volume = volume.where(np.isfinite(volume) & (volume >= 0.0))
        close = close.where(np.isfinite(close) & (close > 0.0))
        daily_valid = (
            np.isfinite(high) & np.isfinite(low) & close.notna()
            & (low > 0.0) & (high >= low) & (close >= low) & (close <= high)
        )
        # A corporate-action row is not by itself proof of incompatible bases.
        # The existing dataframe has no reliable per-row adjustment provenance.
        output = {}
        for period in periods:
            key = f"WILLR_{period}"
            raw = numeric(key)
            observed = raw.to_numpy()
            raw_grid = grid(raw)
            valid_value = np.isfinite(raw_grid) & raw_grid.between(-100.0, 0.0)
            roll_high = high.where(daily_valid).rolling(period, min_periods=period).max()
            roll_low = low.where(daily_valid).rolling(period, min_periods=period).min()
            width = roll_high - roll_low
            reconstructed = -100.0 * (roll_high - close) / width.where(width > 0.0)
            # Tolerance is only for independent formula agreement, never for
            # thresholds, comparisons, directions, or event boundaries.
            range_valid = valid_value & (width > 0.0) & np.isclose(
                raw_grid, reconstructed, rtol=1e-9, atol=1e-8,
                equal_nan=False,
            )
            event_values = raw_grid.where(range_valid).to_numpy(dtype="float64")
            momentum = DatabaseIntegratedTechnicalCalculator._build_willr_momentum_events(
                event_values, date_labels
            )
            records = {}
            by_pos = {int(pos): j for j, pos in enumerate(locations)}
            valid_run = 0
            prior_zone = None
            duration = 0
            duration_at_least = False
            last_extreme = {"Oversold": None, "Overbought": None}
            for i, value in enumerate(event_values):
                j = by_pos.get(i)
                prev = event_values[i - 1] if i else np.nan
                if not bounded(value):
                    valid_run = 0
                    prior_zone, duration, duration_at_least = None, 0, False
                    last_extreme = {"Oversold": None, "Overbought": None}
                    zone_record = None
                else:
                    valid_run += 1
                    zone = "Oversold" if value < -80.0 else "Overbought" if value > -20.0 else None
                    old_zone, old_duration, old_lower_bound = prior_zone, duration, duration_at_least
                    transitions = []
                    if bounded(prev) and old_zone is not None and zone != old_zone:
                        transitions.append({"kind": "Exit", "zone": old_zone,
                                            "duration": old_duration, "at_least": old_lower_bound})
                    if zone is None:
                        duration, duration_at_least = 0, False
                    elif zone == old_zone:
                        duration += 1
                    else:
                        duration, duration_at_least = 1, not bounded(prev)
                        if bounded(prev):
                            origin = last_extreme[zone]
                            reentry = origin is not None and i - origin <= 20
                            transition = {"kind": "Reentry" if reentry else "Entry", "zone": zone}
                            if reentry:
                                transition.update(previous_extreme_date=date_labels[origin],
                                                  sessions_outside=i - origin - 1)
                            transitions.append(transition)
                    if zone is not None:
                        last_extreme[zone] = i
                        opposite = "Overbought" if zone == "Oversold" else "Oversold"
                        last_extreme[opposite] = None
                    prior_zone = zone
                    zone_record = {"zone": zone, "duration": duration if zone else None,
                                   "at_least": duration_at_least, "transitions": transitions}
                if j is None:
                    continue
                current = finite(observed[j])
                previous = point(raw_grid, i - 1)
                if previous is not None and not bounded(previous):
                    previous = None
                prior = previous if current is not None and bounded(current) else None
                evidence = {
                    "schema_version": 1, "period": period, "date": actual_dates[j],
                    "value": current, "prior_value": prior,
                    "prior_date": date_labels[i - 1] if prior is not None and i else None,
                    "price_basis": price_basis, "price_basis_status": "Unverified",
                    "price_current": point(close, i), "price_prior": point(close, i - 1),
                    "volume_current": point(volume, i), "volume_prior": point(volume, i - 1),
                    "range_valid": bool(range_valid.iloc[i]),
                    "prior_range_valid": bool(i and range_valid.iloc[i - 1]),
                    "midpoint_evaluable": valid_run >= 21,
                    "midpoint": None, "momentum_failure": None,
                    "momentum_history_complete": valid_run >= 21,
                    "extreme_zone": zone_record, "alignment": None,
                    "rule_history": [finite(x) for x in observed[max(0, j - 3):j + 1]],
                    "rule_history_dates": actual_dates[max(0, j - 3):j + 1],
                    "rule_prior_value": finite(observed[j - 1]) if j else None,
                    "rule_prior_date": actual_dates[j - 1] if j else None,
                }
                # Match count_below's observed-row windows, while separating
                # actual counts from the helper's incomplete-history zero.
                if period in (14, 20):
                    for length, threshold in ((2, -90.0 if period == 14 else -85.0), (4, -90.0)):
                        window = observed[max(0, j - length + 1):j + 1]
                        complete = len(window) == length and bool(np.isfinite(window).all())
                        evidence[f"count{length}"] = int((window < threshold).sum()) if complete else None
                        evidence[f"count{length}_complete"] = complete
                        evidence[f"count{length}_known_below"] = int((np.isfinite(window) & (window < threshold)).sum())
                        evidence[f"count{length}_valid_observations"] = int(np.isfinite(window).sum())
                        evidence[f"count{length}_threshold"] = threshold
                if evidence["range_valid"]:
                    evidence.update(range_high=point(roll_high, i), range_low=point(roll_low, i))
                    evidence.update(
                        range_high_date=extreme_date(high, evidence["range_high"], i, period),
                        range_low_date=extreme_date(low, evidence["range_low"], i, period),
                    )
                if evidence["prior_range_valid"]:
                    evidence.update(prior_range_high=point(roll_high, i - 1),
                                    prior_range_low=point(roll_low, i - 1))
                    evidence.update(
                        prior_range_high_date=extreme_date(high, evidence["prior_range_high"], i - 1, period),
                        prior_range_low_date=extreme_date(low, evidence["prior_range_low"], i - 1, period),
                    )
                if evidence["range_valid"] and evidence["prior_range_valid"]:
                    wd = direction(current, prior)
                    pdirection = direction(evidence["price_current"], evidence["price_prior"])
                    relation = (
                        "Opposing" if {wd, pdirection} == {"Rising", "Falling"}
                        else "Aligned" if wd == pdirection and wd != "Unchanged"
                        else "Unchanged" if wd == pdirection else "One unchanged"
                    )
                    evidence["alignment"] = {"relation": relation, "willr_direction": wd,
                                             "price_direction": pdirection}
                if valid_run >= 21:
                    bullish = prev <= -50.0 and value > -50.0
                    bearish = prev >= -50.0 and value < -50.0
                    if bullish or bearish:
                        candidates = [k for k in range(i - 20, i)
                                      if (event_values[k] < -80.0 if bullish else event_values[k] > -20.0)]
                        if candidates:
                            origin = candidates[-1]
                            earlier_crosses = [k for k in range(origin + 1, i)
                                               if (event_values[k-1] <= -50.0 and event_values[k] > -50.0
                                                   if bullish else event_values[k-1] >= -50.0 and event_values[k] < -50.0)]
                            opposite = [k for k in range(origin + 1, i)
                                        if (event_values[k] > -20.0 if bullish else event_values[k] < -80.0)]
                            evidence["midpoint"] = {
                                "direction": "Bullish" if bullish else "Bearish",
                                "event_date": date_labels[i], "prior_value": float(prev), "value": float(value),
                                "origin_date": date_labels[origin], "origin_value": float(event_values[origin]),
                                "origin_age": i - origin,
                                "prior_cross_date": date_labels[earlier_crosses[-1]] if earlier_crosses else None,
                                "opposite_extreme_date": date_labels[opposite[-1]] if opposite else None,
                                "context": "Intervening extreme" if opposite else "Repeated" if earlier_crosses else "Fresh",
                            }
                dated = momentum.get(i, [])
                # Opposing events should be impossible; do not invent precedence.
                if len(dated) == 1:
                    evidence["momentum_failure"] = dated[0]
                records[df.index[j]] = evidence
            output[key] = records
        return output


    @staticmethod
    def _build_roc_event_context(df_ind: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """Full-history ROC evidence; never changes classifier scores.

        ROC is fractional internally. Price-pivot deltas are percent, while
        ROC-pivot deltas are percentage points. Event evidence is dated only
        when its qualifying observations are available (no back-painting).
        """
        output: Dict[str, Dict[str, Any]] = {}
        if "ROC_Canonical_Price" not in df_ind.columns:
            return output

        price = pd.to_numeric(
            df_ind["ROC_Canonical_Price"], errors="coerce"
        ).astype("float64")
        price = price.where(np.isfinite(price) & (price > 0.0))
        count = len(price)

        # 11-session price pivots: candidate +/- five observed sessions.
        # These masks are shared by every ROC period, not recomputed per cell.
        valid_window = price.notna()
        high_mask = price.notna()
        low_mask = price.notna()
        for offset in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5):
            neighbor = price.shift(offset)
            valid_window = valid_window & neighbor.notna()
            high_mask = high_mask & (price > neighbor)
            low_mask = low_mask & (price < neighbor)
        high_positions = np.flatnonzero((valid_window & high_mask).to_numpy())
        low_positions = np.flatnonzero((valid_window & low_mask).to_numpy())

        # RVOL compares today's activity with the 20 PREVIOUS sessions.
        rvol20 = None
        if "Volume" in df_ind.columns:
            volume = pd.to_numeric(df_ind["Volume"], errors="coerce")
            volume = volume.where(np.isfinite(volume) & (volume >= 0.0))
            prior_mean = volume.shift(1).rolling(20, min_periods=20).mean()
            rvol20 = (volume / prior_mean.where(prior_mean > 0.0)).replace(
                [np.inf, -np.inf], np.nan
            )

        for period in (9, 12, 14, 20, 50):
            key = f"ROC_{period}"
            if key not in df_ind.columns:
                continue
            roc = pd.to_numeric(df_ind[key], errors="coerce").astype("float64")
            roc = roc.where(np.isfinite(roc))
            arr = roc.to_numpy(dtype="float64")
            dated_events: Dict[Any, Dict[str, Any]] = {}

            # A transition is confirmed on session 3 of the new nonzero sign.
            # Zero interrupts the run; missing observations also reset the
            # prior sign, so a crossover cannot span missing ROC history.
            last_sign = 0
            run_sign = 0
            run_length = 0
            run_started_opposite = False
            for i, value in enumerate(arr):
                if not np.isfinite(value):
                    last_sign = run_sign = run_length = 0
                    run_started_opposite = False
                    continue
                sign = int(np.sign(value))
                if sign == 0:
                    run_sign = run_length = 0
                    run_started_opposite = False
                    continue
                if sign != run_sign:
                    run_sign = sign
                    run_length = 1
                    run_started_opposite = (last_sign == -sign)
                else:
                    run_length += 1
                if run_length == 3 and run_started_opposite:
                    dated_events.setdefault(df_ind.index[i], {})[
                        "roc_zero_line_crossover"
                    ] = "Positive" if sign > 0 else "Negative"
                last_sign = sign

            # Compare consecutive price pivots of the SAME kind. The price
            # owns both pivot dates; ROC is sampled on those two dates only.
            first_evaluable: Dict[str, int] = {}
            for direction, positions in (
                ("Bullish", low_positions), ("Bearish", high_positions)
            ):
                for previous, current in zip(positions[:-1], positions[1:]):
                    p0, p1 = float(price.iloc[previous]), float(price.iloc[current])
                    r0, r1 = float(arr[previous]), float(arr[current])
                    if not all(np.isfinite(x) for x in (p0, p1, r0, r1)):
                        continue
                    event_pos = current + 5
                    if event_pos >= count:
                        continue
                    if direction not in first_evaluable:
                        first_evaluable[direction] = event_pos
                    price_delta_pct = 100.0 * (p1 / p0 - 1.0)
                    roc_delta_pps = 100.0 * (r1 - r0)
                    qualifies = (
                        (direction == "Bullish"
                         and price_delta_pct <= -0.5 and roc_delta_pps >= 0.5)
                        or
                        (direction == "Bearish"
                         and price_delta_pct >= 0.5 and roc_delta_pps <= -0.5)
                    )
                    if not qualifies:
                        continue
                    event_date = df_ind.index[event_pos]
                    event = dated_events.setdefault(event_date, {})
                    # Fail closed on any pathological opposite-direction
                    # collision instead of assigning arbitrary precedence.
                    if "roc_divergence" in event:
                        event["roc_divergence"] = "Collision"
                        continue
                    event.update({
                        "roc_divergence": direction,
                        "roc_divergence_prior_pivot_date": pd.Timestamp(
                            df_ind.index[previous]
                        ).date().isoformat(),
                        "roc_divergence_current_pivot_date": pd.Timestamp(
                            df_ind.index[current]
                        ).date().isoformat(),
                        "roc_divergence_confirmation_date": pd.Timestamp(
                            event_date
                        ).date().isoformat(),
                        "roc_divergence_prior_price": p0,
                        "roc_divergence_current_price": p1,
                        "roc_divergence_price_delta_pct": price_delta_pct,
                        "roc_divergence_prior_roc_fraction": r0,
                        "roc_divergence_current_roc_fraction": r1,
                        "roc_divergence_roc_delta_pps": roc_delta_pps,
                    })
            for event in dated_events.values():
                if event.get("roc_divergence") == "Collision":
                    for field in list(event):
                        if field.startswith("roc_divergence"):
                            del event[field]

            # Historical standing: causal, 120 consecutive valid readings,
            # with midrank for ties. Vectorized so no per-cell scans.
            standing = np.full(count, np.nan)
            higher = np.full(count, np.nan)
            if count >= 120:
                windows = np.lib.stride_tricks.sliding_window_view(arr, 120)
                ready = np.isfinite(windows).all(axis=1)
                current_values = windows[:, -1, None]
                lower_counts = (windows < current_values).sum(axis=1)
                tie_counts = (windows == current_values).sum(axis=1)
                higher_counts = 120 - lower_counts - tie_counts
                standing[119:] = np.where(
                    ready, 100.0 * (lower_counts + 0.5 * tie_counts) / 120, np.nan
                )
                higher[119:] = np.where(ready, higher_counts, np.nan)

            # Carry one-session and full-history observations for hover.
            output[key] = {
                "events": dated_events,
                "prior_roc": roc.shift(1),
                "current_price": price,
                "prior_price": price.shift(1),
                "historical_percentile": pd.Series(standing, index=df_ind.index),
                "historical_higher_count": pd.Series(higher, index=df_ind.index),
                "rvol20": rvol20,
                "divergence_ready_from": max(first_evaluable.values())
                if len(first_evaluable) == 2 else None,
            }
        return output

    @staticmethod
    def _build_adx_visual_context(df_ind: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """Read-only ADX display observations from the complete chronology.

        Diamond: consecutive confirmed 5-bar PRICE swing highs/lows with a
        lower nearby (pivot +/-2) ADX maximum; emit on newer pivot +2 only.
        High-high means Bearish *price/strength nonconfirmation*; low-low
        means Bullish. Record DI leadership on the event date and explicitly
        distinguish aligned, contrary and tied cases; never infer direction
        from ADX itself. Suppress simultaneous opposing candidates rather
        than assigning artificial precedence.

        Numeric font: same DI leader in three successive observations, with
        two successive strict increases/decreases in |+DI - -DI| and ADX>20.
        Widen/Narrow color describes DI separation, never ADX's own slope.
        No score, rulebook, DB, or numeric indicator values are changed.
        """
        result: Dict[str, Dict[str, Any]] = {}
        if (
            df_ind is None or df_ind.empty or not df_ind.index.is_unique
            or not {"High", "Low"}.issubset(df_ind.columns)
        ):
            return result

        dates = df_ind.index
        n = len(df_ind)
        highs = pd.to_numeric(df_ind["High"], errors="coerce")
        lows = pd.to_numeric(df_ind["Low"], errors="coerce")
        high_indices = np.flatnonzero(
            DatabaseIntegratedTechnicalCalculator._confirmed_swing_high_5bar(highs).to_numpy(dtype=bool)
        )
        low_indices = np.flatnonzero(
            DatabaseIntegratedTechnicalCalculator._confirmed_swing_low_5bar(lows).to_numpy(dtype=bool)
        )

        for period in (9, 14, 20):
            key = f"ADX_{period}"
            dip_key, din_key = f"DIp_{period}", f"DIn_{period}"
            if not {key, dip_key, din_key}.issubset(df_ind.columns):
                continue
            adx = pd.to_numeric(df_ind[key], errors="coerce")
            plus = pd.to_numeric(df_ind[dip_key], errors="coerce")
            minus = pd.to_numeric(df_ind[din_key], errors="coerce")

            gap = plus - minus
            magnitude = gap.abs()
            sign = np.sign(gap)
            valid = adx.notna() & plus.notna() & minus.notna()
            history_ok = valid & valid.shift(1, fill_value=False) & valid.shift(2, fill_value=False)
            same_leader = (
                history_ok & (sign != 0)
                & (sign == sign.shift(1)) & (sign == sign.shift(2))
            )
            move = magnitude.diff()
            prior_move = move.shift(1)
            spread_style = pd.Series(None, index=dates, dtype="object")
            spread_style.loc[same_leader & (adx > 20) & (move > 0) & (prior_move > 0)] = "Widening"
            spread_style.loc[same_leader & (adx > 20) & (move < 0) & (prior_move < 0)] = "Narrowing"
            leader = pd.Series(None, index=dates, dtype="object")
            leader.loc[valid & (gap > 0)] = "Bulls"
            leader.loc[valid & (gap < 0)] = "Bears"

            events = pd.Series([None] * n, index=dates, dtype="object")
            blocked = set()
            adx_values = adx.to_numpy(dtype=float)
            plus_values = plus.to_numpy(dtype=float)
            minus_values = minus.to_numpy(dtype=float)
            for kind, pivot_indices, prices, direction in (
                ("higher_high", high_indices, highs.to_numpy(dtype=float), "Bearish"),
                ("lower_low", low_indices, lows.to_numpy(dtype=float), "Bullish"),
            ):
                for old, new in zip(pivot_indices[:-1], pivot_indices[1:]):
                    confirmation = int(new) + 2
                    if confirmation >= n or new < 2 or old < 2 or confirmation in blocked:
                        continue
                    old_price, new_price = prices[old], prices[new]
                    if not (np.isfinite(old_price) and np.isfinite(new_price)):
                        continue
                    if kind == "higher_high" and not new_price > old_price:
                        continue
                    if kind == "lower_low" and not new_price < old_price:
                        continue
                    older = adx_values[old - 2:old + 3]
                    newer = adx_values[new - 2:new + 3]
                    if not (len(older) == len(newer) == 5
                            and np.isfinite(older).all() and np.isfinite(newer).all()):
                        continue
                    old_peak, new_peak = float(older.max()), float(newer.max())
                    if not new_peak < old_peak:
                        continue
                    if not (np.isfinite(plus_values[confirmation])
                            and np.isfinite(minus_values[confirmation])):
                        continue
                    # Price-swing direction defines the divergence *type*.
                    # DI at confirmation qualifies its meaning instead of
                    # discarding counter-directional evidence from the user.
                    plus_leads = plus_values[confirmation] > minus_values[confirmation]
                    minus_leads = minus_values[confirmation] > plus_values[confirmation]
                    aligned = plus_leads if direction == "Bearish" else minus_leads
                    leadership = "Aligned" if aligned else (
                        "Contrary" if (plus_leads or minus_leads) else "Tied"
                    )
                    item = {
                        "adx_visual_divergence": direction,
                        "adx_visual_di_alignment": leadership,
                        "adx_visual_price_pattern": kind,
                        "adx_visual_prior_pivot": pd.Timestamp(dates[old]).strftime("%Y-%m-%d"),
                        "adx_visual_current_pivot": pd.Timestamp(dates[new]).strftime("%Y-%m-%d"),
                        "adx_visual_confirmation": pd.Timestamp(dates[confirmation]).strftime("%Y-%m-%d"),
                        "adx_visual_prior_price": float(old_price),
                        "adx_visual_current_price": float(new_price),
                        "adx_visual_prior_adx_peak": old_peak,
                        "adx_visual_current_adx_peak": new_peak,
                    }
                    existing = events.iloc[confirmation]
                    if existing is not None:
                        events.iloc[confirmation] = None
                        blocked.add(confirmation)
                    else:
                        events.iat[confirmation] = item
            result[key] = {"events": events, "spread_style": spread_style, "leader": leader}
        return result

    def _build_stoch_emerging_divergence_context(
        self,
        df_ind: pd.DataFrame,
    ) -> Dict[str, pd.Series]:
        """First-observable price/%K divergence, based on complete history.

        The reference is the latest five-bar PRICE pivot that was *already*
        knowable by this observation (pivot position + 2). Today's price is
        not required to be a confirmed pivot. Only a fresh extreme since the
        reference qualifies, and only the first event per direction/reference
        episode is emitted. This is awareness-only, never score truth.

        Matches the approved read-only diagnostic's strict comparisons and
        episode semantics. Event dictionaries contain factual evidence for
        downstream display; there is no forward-looking event reassignment.
        """
        output: Dict[str, pd.Series] = {}
        if not {"Low", "High"}.issubset(df_ind.columns):
            return output

        lows = pd.to_numeric(df_ind["Low"], errors="coerce").to_numpy(dtype=float)
        highs = pd.to_numeric(df_ind["High"], errors="coerce").to_numpy(dtype=float)
        low_pivots = self._confirmed_swing_low_5bar(df_ind["Low"]).to_numpy()
        high_pivots = self._confirmed_swing_high_5bar(df_ind["High"]).to_numpy()
        dates = df_ind.index
        n = len(df_ind)

        for variant in ("5_3_3", "14_3_3", "21_5_5"):
            k_col = f"STOCHK_{variant}"
            d_col = f"STOCHD_{variant}"
            if k_col not in df_ind.columns or d_col not in df_ind.columns:
                continue
            k = pd.to_numeric(df_ind[k_col], errors="coerce").to_numpy(dtype=float)
            d = pd.to_numeric(df_ind[d_col], errors="coerce").to_numpy(dtype=float)
            events = pd.Series([None] * n, index=dates, dtype="object")
            references = {"Bullish": None, "Bearish": None}
            alerted = {"Bullish": None, "Bearish": None}

            for i in range(n):
                j = i - 2
                if j >= 2:
                    if low_pivots[j]:
                        references["Bullish"] = j if np.isfinite(k[j]) else None
                        alerted["Bullish"] = None
                    if high_pivots[j]:
                        references["Bearish"] = j if np.isfinite(k[j]) else None
                        alerted["Bearish"] = None

                # Exactly as in the diagnostic: both production oscillator
                # values must be present before evaluating either direction.
                if not np.isfinite([k[i], d[i]]).all():
                    continue

                matches = []
                for direction, price in (("Bullish", lows), ("Bearish", highs)):
                    p = references[direction]
                    if p is None or p >= i:
                        continue
                    if not np.isfinite([price[i], price[p], k[p]]).all():
                        continue
                    history = price[p:i]
                    if not np.isfinite(history).all():
                        continue

                    if direction == "Bullish":
                        is_new_extreme = price[i] < np.min(history)
                        oscillator_disagrees = k[i] > k[p]
                    else:
                        is_new_extreme = price[i] > np.max(history)
                        oscillator_disagrees = k[i] < k[p]

                    if not (is_new_extreme and oscillator_disagrees):
                        continue
                    if alerted[direction] == p:
                        continue
                    matches.append((direction, p, price))

                # No implicit precedence if both directions ever qualify.
                if len(matches) != 1:
                    continue
                direction, p, price = matches[0]
                alerted[direction] = p
                events.at[dates[i]] = {
                    "stoch_divergence": direction,
                    "stoch_divergence_reference_date": pd.Timestamp(dates[p]).strftime("%Y-%m-%d"),
                    "stoch_divergence_reference_known_date": pd.Timestamp(dates[p + 2]).strftime("%Y-%m-%d"),
                    "stoch_divergence_reference_price": float(price[p]),
                    "stoch_divergence_current_price": float(price[i]),
                    "stoch_divergence_reference_k": float(k[p]),
                    "stoch_divergence_current_k": float(k[i]),
                }

            output[f"STOCH_{variant}"] = events
        return output

    def _build_uo_semantic_context(
        self,
        df_ind: pd.DataFrame,
        optionc_meta: list[dict[str, Any]],
    ) -> Dict[str, Dict[str, pd.Series]]:
        """
        Build full-history Ultimate Oscillator staged-reversal context.

        This helper owns UO semantic/event truth used by both scoring and the
        rolling payload. It derives seven semantic states:

          Bullish Watch
          Bullish Divergence
          Bullish Confirmed
          No Active Setup
          Bearish Watch
          Bearish Divergence
          Bearish Confirmed

        The five-state rule-engine projection is exposed through mutually
        exclusive Boolean dataframe columns. Divergence uses confirmed
        five-bar PRICE pivots, becomes knowable at current pivot + 2 bars,
        and remains active until Classic Confirmation or the end of the
        approved 10-bar confirmation window. A newer same-direction
        divergence supersedes an older still-pending setup.
        """
        context: Dict[str, Dict[str, pd.Series]] = {}

        if df_ind is None or df_ind.empty:
            return context

        required_price_cols = {"High", "Low"}
        if not required_price_cols.issubset(df_ind.columns):
            return context

        if "Adj Close" in df_ind.columns:
            close = pd.to_numeric(
                df_ind["Adj Close"],
                errors="coerce",
            ).astype("float64")
        elif "Close" in df_ind.columns:
            close = pd.to_numeric(
                df_ind["Close"],
                errors="coerce",
            ).astype("float64")
        else:
            return context

        high = pd.to_numeric(
            df_ind["High"],
            errors="coerce",
        ).astype("float64")
        low = pd.to_numeric(
            df_ind["Low"],
            errors="coerce",
        ).astype("float64")

        prior_close = close.shift(1)

        lower_ref = pd.concat(
            [low, prior_close],
            axis=1,
        ).min(axis=1, skipna=True)

        upper_ref = pd.concat(
            [high, prior_close],
            axis=1,
        ).max(axis=1, skipna=True)

        buying_pressure = close - lower_ref
        true_range = upper_ref - lower_ref

        low_pivots = self._confirmed_swing_low_5bar(low)
        high_pivots = self._confirmed_swing_high_5bar(high)

        low_positions = np.flatnonzero(
            low_pivots.to_numpy()
        )

        high_positions = np.flatnonzero(
            high_pivots.to_numpy()
        )

        thresholds = {
            "5_10_15": (30.0, 70.0),
            "7_14_28": (35.0, 70.0),
            "10_20_40": (35.0, 70.0),
        }

        for meta in optionc_meta:
            if (
                meta.get("engine_indicator")
                != "Ultimate_Oscillator"
            ):
                continue

            param_key = str(
                meta.get("param_key", "")
            )
            display_key = str(
                meta.get("display_key", "")
            )
            value_col = str(
                meta.get("value_col", "")
            )

            if (
                param_key not in thresholds
                or not display_key
                or value_col not in df_ind.columns
            ):
                continue

            try:
                fast_len, medium_len, slow_len = (
                    int(part)
                    for part in param_key.split("_")
                )
            except (TypeError, ValueError):
                continue

            bullish_threshold, bearish_threshold = (
                thresholds[param_key]
            )

            uo = pd.to_numeric(
                df_ind[value_col],
                errors="coerce",
            ).astype("float64")

            def _pressure_average(
                length: int,
            ) -> pd.Series:
                bp_sum = buying_pressure.rolling(
                    window=length,
                    min_periods=length,
                ).sum()

                tr_sum = true_range.rolling(
                    window=length,
                    min_periods=length,
                ).sum()

                return (
                    bp_sum
                    / tr_sum.replace(
                        0.0,
                        np.nan,
                    )
                )

            pressure_fast = _pressure_average(
                fast_len
            )
            pressure_medium = _pressure_average(
                medium_len
            )
            pressure_slow = _pressure_average(
                slow_len
            )

            zone = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            valid_uo = uo.notna()

            zone.loc[
                valid_uo
            ] = "Neither Extreme"

            zone.loc[
                valid_uo
                & (uo < bullish_threshold)
            ] = "Oversold"

            zone.loc[
                valid_uo
                & (uo > bearish_threshold)
            ] = "Overbought"

            pressure_bias = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            pressure_bias.loc[
                valid_uo
                & (uo > 50.0)
            ] = "Positive"

            pressure_bias.loc[
                valid_uo
                & (uo < 50.0)
            ] = "Negative"

            pressure_bias.loc[
                valid_uo
                & (uo == 50.0)
            ] = "Balanced"

            prior_uo = uo.shift(1)

            crossover_valid = (
                valid_uo
                & prior_uo.notna()
            )

            centerline_crossover = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            centerline_crossover.loc[
                crossover_valid
            ] = "None"

            centerline_crossover.loc[
                crossover_valid
                & (prior_uo <= 50.0)
                & (uo > 50.0)
            ] = "Cross Above 50"

            centerline_crossover.loc[
                crossover_valid
                & (prior_uo >= 50.0)
                & (uo < 50.0)
            ] = "Cross Below 50"

            semantic_state = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            divergence_direction = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            confirmation_status = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            confirmation_level = pd.Series(
                np.nan,
                index=df_ind.index,
                dtype="float64",
            )

            confirmation_event_date = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            confirmation_sessions_remaining = (
                pd.Series(
                    pd.NA,
                    index=df_ind.index,
                    dtype="Int64",
                )
            )

            prior_pivot_date = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            current_pivot_date = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            divergence_event_date = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            prior_price_pivot = pd.Series(
                np.nan,
                index=df_ind.index,
                dtype="float64",
            )

            current_price_pivot = pd.Series(
                np.nan,
                index=df_ind.index,
                dtype="float64",
            )

            prior_uo_pivot = pd.Series(
                np.nan,
                index=df_ind.index,
                dtype="float64",
            )

            current_uo_pivot = pd.Series(
                np.nan,
                index=df_ind.index,
                dtype="float64",
            )

            events_by_start: Dict[
                int,
                list[dict[str, Any]],
            ] = {}

            def _register_event(
                *,
                direction: str,
                previous_pos: int,
                current_pos: int,
                previous_price: float,
                current_price: float,
                previous_uo_value: float,
                current_uo_value: float,
                level: float,
            ) -> None:
                event_pos = current_pos + 2

                if event_pos >= len(df_ind):
                    return

                confirmation_pos: int | None = None
                confirmation_value: float | None = None

                last_confirmation_pos = min(
                    event_pos + 10,
                    len(df_ind) - 1,
                )

                for candidate_pos in range(
                    event_pos,
                    last_confirmation_pos + 1,
                ):
                    candidate_uo = uo.iloc[
                        candidate_pos
                    ]

                    if pd.isna(candidate_uo):
                        continue

                    if (
                        direction == "Bullish"
                        and candidate_uo > level
                    ):
                        confirmation_pos = (
                            candidate_pos
                        )
                        confirmation_value = float(
                            candidate_uo
                        )
                        break

                    if (
                        direction == "Bearish"
                        and candidate_uo < level
                    ):
                        confirmation_pos = (
                            candidate_pos
                        )
                        confirmation_value = float(
                            candidate_uo
                        )
                        break

                record: dict[str, Any] = {
                    "direction": direction,
                    "prior_pos": int(
                        previous_pos
                    ),
                    "current_pos": int(
                        current_pos
                    ),
                    "event_pos": int(
                        event_pos
                    ),
                    "expiry_pos": int(
                        event_pos + 11
                    ),
                    "confirmation_pos": (
                        confirmation_pos
                    ),
                    "confirmation_value": (
                        confirmation_value
                    ),
                    "level": float(level),
                    "prior_price": float(
                        previous_price
                    ),
                    "current_price": float(
                        current_price
                    ),
                    "prior_uo": float(
                        previous_uo_value
                    ),
                    "current_uo": float(
                        current_uo_value
                    ),
                }

                events_by_start.setdefault(
                    event_pos,
                    [],
                ).append(record)

            for (
                previous_pos,
                current_pos,
            ) in zip(
                low_positions[:-1],
                low_positions[1:],
            ):
                previous_price = low.iloc[
                    previous_pos
                ]
                current_price = low.iloc[
                    current_pos
                ]
                previous_uo_value = uo.iloc[
                    previous_pos
                ]
                current_uo_value = uo.iloc[
                    current_pos
                ]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_uo_value,
                        current_uo_value,
                    )
                ):
                    continue

                qualifying_extreme = (
                    previous_uo_value
                    < bullish_threshold
                    or current_uo_value
                    < bullish_threshold
                )

                if not (
                    current_price
                    < previous_price
                    and current_uo_value
                    > previous_uo_value
                    and qualifying_extreme
                ):
                    continue

                span = uo.iloc[
                    previous_pos:
                    current_pos + 1
                ].dropna()

                if span.empty:
                    continue

                _register_event(
                    direction="Bullish",
                    previous_pos=previous_pos,
                    current_pos=current_pos,
                    previous_price=float(
                        previous_price
                    ),
                    current_price=float(
                        current_price
                    ),
                    previous_uo_value=float(
                        previous_uo_value
                    ),
                    current_uo_value=float(
                        current_uo_value
                    ),
                    level=float(
                        span.max()
                    ),
                )

            for (
                previous_pos,
                current_pos,
            ) in zip(
                high_positions[:-1],
                high_positions[1:],
            ):
                previous_price = high.iloc[
                    previous_pos
                ]
                current_price = high.iloc[
                    current_pos
                ]
                previous_uo_value = uo.iloc[
                    previous_pos
                ]
                current_uo_value = uo.iloc[
                    current_pos
                ]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_uo_value,
                        current_uo_value,
                    )
                ):
                    continue

                qualifying_extreme = (
                    previous_uo_value
                    > bearish_threshold
                    or current_uo_value
                    > bearish_threshold
                )

                if not (
                    current_price
                    > previous_price
                    and current_uo_value
                    < previous_uo_value
                    and qualifying_extreme
                ):
                    continue

                span = uo.iloc[
                    previous_pos:
                    current_pos + 1
                ].dropna()

                if span.empty:
                    continue

                _register_event(
                    direction="Bearish",
                    previous_pos=previous_pos,
                    current_pos=current_pos,
                    previous_price=float(
                        previous_price
                    ),
                    current_price=float(
                        current_price
                    ),
                    previous_uo_value=float(
                        previous_uo_value
                    ),
                    current_uo_value=float(
                        current_uo_value
                    ),
                    level=float(
                        span.min()
                    ),
                )

            active: Dict[
                str,
                dict[str, Any] | None,
            ] = {
                "Bullish": None,
                "Bearish": None,
            }

            conflict_count = 0

            def _write_record_context(
                position: int,
                record: dict[str, Any],
            ) -> None:
                direction = str(
                    record["direction"]
                )

                divergence_direction.iloc[
                    position
                ] = direction

                confirmation_level.iloc[
                    position
                ] = float(
                    record["level"]
                )

                prior_pivot_date.iloc[
                    position
                ] = df_ind.index[
                    int(
                        record["prior_pos"]
                    )
                ]

                current_pivot_date.iloc[
                    position
                ] = df_ind.index[
                    int(
                        record["current_pos"]
                    )
                ]

                divergence_event_date.iloc[
                    position
                ] = df_ind.index[
                    int(
                        record["event_pos"]
                    )
                ]

                prior_price_pivot.iloc[
                    position
                ] = float(
                    record["prior_price"]
                )

                current_price_pivot.iloc[
                    position
                ] = float(
                    record["current_price"]
                )

                prior_uo_pivot.iloc[
                    position
                ] = float(
                    record["prior_uo"]
                )

                current_uo_pivot.iloc[
                    position
                ] = float(
                    record["current_uo"]
                )

                confirmation_pos = record.get(
                    "confirmation_pos"
                )

                if confirmation_pos is not None:
                    confirmation_event_date.iloc[
                        position
                    ] = df_ind.index[
                        int(
                            confirmation_pos
                        )
                    ]

            for position in range(
                len(df_ind)
            ):
                if pd.isna(
                    uo.iloc[position]
                ):
                    continue

                expired_records: list[
                    dict[str, Any]
                ] = []

                for direction in (
                    "Bullish",
                    "Bearish",
                ):
                    record = active[
                        direction
                    ]

                    if (
                        record is not None
                        and position
                        >= int(
                            record[
                                "expiry_pos"
                            ]
                        )
                    ):
                        expired_records.append(
                            record
                        )
                        active[
                            direction
                        ] = None

                for record in (
                    events_by_start.get(
                        position,
                        [],
                    )
                ):
                    direction = str(
                        record[
                            "direction"
                        ]
                    )

                    active[
                        direction
                    ] = record

                confirming_directions = [
                    direction
                    for (
                        direction,
                        record,
                    ) in active.items()
                    if (
                        record is not None
                        and record.get(
                            "confirmation_pos"
                        )
                        == position
                    )
                ]

                if (
                    len(
                        confirming_directions
                    )
                    > 1
                ):
                    conflict_count += 1
                    continue

                if confirming_directions:
                    direction = (
                        confirming_directions[0]
                    )

                    record = active[
                        direction
                    ]

                    if record is None:
                        continue

                    semantic_state.iloc[
                        position
                    ] = (
                        f"{direction} Confirmed"
                    )

                    confirmation_status.iloc[
                        position
                    ] = (
                        f"{direction} Confirmed"
                    )

                    _write_record_context(
                        position,
                        record,
                    )

                    active[
                        direction
                    ] = None

                    continue

                active_directions = [
                    direction
                    for (
                        direction,
                        record,
                    ) in active.items()
                    if record is not None
                ]

                if (
                    len(
                        active_directions
                    )
                    > 1
                ):
                    conflict_count += 1
                    continue

                if active_directions:
                    direction = (
                        active_directions[0]
                    )

                    record = active[
                        direction
                    ]

                    if record is None:
                        continue

                    semantic_state.iloc[
                        position
                    ] = (
                        f"{direction} Divergence"
                    )

                    confirmation_status.iloc[
                        position
                    ] = "Pending"

                    confirmation_sessions_remaining.iloc[
                        position
                    ] = max(
                        0,
                        10
                        - (
                            position
                            - int(
                                record[
                                    "event_pos"
                                ]
                            )
                        ),
                    )

                    _write_record_context(
                        position,
                        record,
                    )

                    continue

                current_uo_value = float(
                    uo.iloc[position]
                )

                if (
                    current_uo_value
                    < bullish_threshold
                ):
                    semantic_state.iloc[
                        position
                    ] = "Bullish Watch"

                elif (
                    current_uo_value
                    > bearish_threshold
                ):
                    semantic_state.iloc[
                        position
                    ] = "Bearish Watch"

                else:
                    semantic_state.iloc[
                        position
                    ] = "No Active Setup"

                if expired_records:
                    record = (
                        expired_records[-1]
                    )

                    confirmation_status.iloc[
                        position
                    ] = "Expired"

                    _write_record_context(
                        position,
                        record,
                    )

                else:
                    confirmation_status.iloc[
                        position
                    ] = "None"

            if conflict_count:
                logger.warning(
                    "UO semantic-state collision for %s: "
                    "%s rows left unavailable",
                    display_key,
                    conflict_count,
                )

            prefix = f"UO_{param_key}"

            bullish_confirmed = (
                semantic_state.eq(
                    "Bullish Confirmed"
                )
            )

            bullish_setup = (
                semantic_state.isin(
                    [
                        "Bullish Watch",
                        "Bullish Divergence",
                    ]
                )
            )

            no_active_setup = (
                semantic_state.eq(
                    "No Active Setup"
                )
            )

            bearish_setup = (
                semantic_state.isin(
                    [
                        "Bearish Watch",
                        "Bearish Divergence",
                    ]
                )
            )

            bearish_confirmed = (
                semantic_state.eq(
                    "Bearish Confirmed"
                )
            )

            column_map = {
                f"{prefix}_SEMANTIC_STATE":
                    semantic_state,
                f"{prefix}_ZONE":
                    zone,
                f"{prefix}_DIVERGENCE_DIRECTION":
                    divergence_direction,
                f"{prefix}_CONFIRMATION_STATUS":
                    confirmation_status,
                f"{prefix}_CONFIRMATION_LEVEL":
                    confirmation_level,
                f"{prefix}_CONFIRMATION_EVENT_DATE":
                    confirmation_event_date,
                f"{prefix}_CONFIRMATION_SESSIONS_REMAINING":
                    confirmation_sessions_remaining,
                f"{prefix}_PRIOR_PIVOT_DATE":
                    prior_pivot_date,
                f"{prefix}_CURRENT_PIVOT_DATE":
                    current_pivot_date,
                f"{prefix}_DIVERGENCE_EVENT_DATE":
                    divergence_event_date,
                f"{prefix}_PRIOR_PRICE_PIVOT":
                    prior_price_pivot,
                f"{prefix}_CURRENT_PRICE_PIVOT":
                    current_price_pivot,
                f"{prefix}_PRIOR_UO_PIVOT":
                    prior_uo_pivot,
                f"{prefix}_CURRENT_UO_PIVOT":
                    current_uo_pivot,
                f"{prefix}_PRESSURE_BIAS":
                    pressure_bias,
                f"{prefix}_CENTERLINE_CROSSOVER":
                    centerline_crossover,
                f"{prefix}_PRESSURE_FAST":
                    pressure_fast,
                f"{prefix}_PRESSURE_MEDIUM":
                    pressure_medium,
                f"{prefix}_PRESSURE_SLOW":
                    pressure_slow,
                f"{prefix}_BULLISH_CONFIRMED":
                    bullish_confirmed,
                f"{prefix}_BULLISH_SETUP":
                    bullish_setup,
                f"{prefix}_NO_ACTIVE_SETUP":
                    no_active_setup,
                f"{prefix}_BEARISH_SETUP":
                    bearish_setup,
                f"{prefix}_BEARISH_CONFIRMED":
                    bearish_confirmed,
            }

            for (
                column_name,
                series,
            ) in column_map.items():
                df_ind[
                    column_name
                ] = series

            context[display_key] = {
                "semantic_state":
                    semantic_state,
                "zone":
                    zone,
                "divergence_direction":
                    divergence_direction,
                "confirmation_status":
                    confirmation_status,
                "confirmation_level":
                    confirmation_level,
                "confirmation_event_date":
                    confirmation_event_date,
                "confirmation_sessions_remaining":
                    confirmation_sessions_remaining,
                "prior_pivot_date":
                    prior_pivot_date,
                "current_pivot_date":
                    current_pivot_date,
                "divergence_event_date":
                    divergence_event_date,
                "prior_price_pivot":
                    prior_price_pivot,
                "current_price_pivot":
                    current_price_pivot,
                "prior_uo_pivot":
                    prior_uo_pivot,
                "current_uo_pivot":
                    current_uo_pivot,
                "pressure_bias":
                    pressure_bias,
                "centerline_crossover":
                    centerline_crossover,
                "pressure_fast":
                    pressure_fast,
                "pressure_medium":
                    pressure_medium,
                "pressure_slow":
                    pressure_slow,
            }

        return context

    def _build_bb_bw_semantic_context(
        self,
        df_ind: pd.DataFrame,
        optionc_meta: list[dict[str, Any]],
    ) -> Dict[str, Dict[str, pd.Series]]:
        """
        Build full-history semantic context for configured BB_BW rows.

        The returned series remain aligned to the full chronological indicator
        dataframe. Visible-date subsetting happens later in the rolling payload
        builder.

        Context is keyed by BB_BW display key and contains:
          - percentile
          - relative_change
          - volatility_state
          - bandwidth_direction
        """
        context: Dict[str, Dict[str, pd.Series]] = {}

        if df_ind is None or df_ind.empty:
            return context

        for meta in optionc_meta:
            if "bb_bw_lookback" not in meta:
                continue

            display_key = meta["display_key"]
            value_col = meta["value_col"]

            if value_col not in df_ind.columns:
                continue

            lookback = int(meta["bb_bw_lookback"])
            boundaries = tuple(meta["bb_bw_state_boundaries"])
            tolerance = float(meta["bb_bw_direction_tolerance"])

            bandwidth = pd.to_numeric(
                df_ind[value_col],
                errors="coerce",
            ).astype("float64")

            percentile = self._rolling_midrank_percentile(
                bandwidth,
                lookback=lookback,
            )

            volatility_state = self._classify_bb_bw_state(
                percentile,
                boundaries=boundaries,
            )

            relative_change, bandwidth_direction = (
                self._classify_bb_bw_direction(
                    bandwidth,
                    tolerance=tolerance,
                )
            )

            # Full-history factual changes; no new scores or thresholds.
            prior_bw = bandwidth.shift(1)
            five_prior_bw = bandwidth.shift(5)
            five_valid = bandwidth.rolling(6, min_periods=6).count().eq(6)
            bw_delta_1d = (bandwidth - prior_bw).replace(
                [np.inf, -np.inf], np.nan,
            )
            bw_delta_5d = (bandwidth - five_prior_bw).where(
                five_valid,
            ).replace([np.inf, -np.inf], np.nan)
            bw_relative_5d = (bandwidth / five_prior_bw - 1.0).where(
                five_valid & five_prior_bw.gt(0) & bandwidth.ge(0),
            ).replace([np.inf, -np.inf], np.nan)

            # Streaks count existing tolerance-qualified Direction states,
            # not merely positive/negative mathematical changes.
            # An unknown run start is explicitly flagged as inexact.
            streak = pd.Series(pd.NA, index=bandwidth.index, dtype="Int64")
            streak_exact = pd.Series(pd.NA, index=bandwidth.index, dtype="boolean")
            run_direction = None
            run_length = 0
            run_exact = False
            direction_values = bandwidth_direction.tolist()
            for pos, current_direction in enumerate(direction_values):
                if pd.isna(current_direction):
                    run_direction = None
                    run_length = 0
                    run_exact = False
                    continue
                if current_direction not in ("Expanding", "Contracting"):
                    streak.iloc[pos] = 0
                    streak_exact.iloc[pos] = True
                    run_direction = None
                    run_length = 0
                    run_exact = True
                    continue
                if current_direction == run_direction:
                    run_length += 1
                else:
                    run_length = 1
                    run_exact = (
                        pos > 0 and pd.notna(direction_values[pos - 1])
                    )
                run_direction = current_direction
                streak.iloc[pos] = run_length
                streak_exact.iloc[pos] = run_exact

            previous_state = volatility_state.shift(1)
            valid_exit = (
                previous_state.notna()
                & volatility_state.notna()
                & bandwidth_direction.notna()
            )
            compression_exit = pd.Series(
                pd.NA, index=bandwidth.index, dtype="boolean",
            )
            compression_exit.loc[valid_exit] = False
            compression_exit.loc[
                valid_exit
                & previous_state.isin(("Very Compressed", "Compressed"))
                & volatility_state.isin(("Normal", "Expanded", "Very Expanded"))
                & bandwidth_direction.eq("Expanding")
            ] = True

            context[display_key] = {
                "percentile": percentile,
                "relative_change": relative_change,
                "volatility_state": volatility_state,
                "bandwidth_direction": bandwidth_direction,
                "delta_1d": bw_delta_1d,
                "delta_5d": bw_delta_5d,
                "relative_5d": bw_relative_5d,
                "direction_streak": streak,
                "direction_streak_exact": streak_exact,
                "compression_exit": compression_exit,
            }

        return context

    def _build_bb_pct_b_breach_context(
        self,
        df_ind: pd.DataFrame,
        optionc_meta: list[dict[str, Any]],
    ) -> Dict[str, Dict[str, pd.Series]]:
        """Full-history %B breach facts; hover-only, independent of scores.

        Raw %B has a 0..1 in-band scale; strict <0 and >1 are breaches.
        A missing current observation breaks the streak, while a missing
        predecessor makes the onset/transition unknown, not a fresh event.
        The count is a known lower bound if its start is outside the history.
        """
        context: Dict[str, Dict[str, pd.Series]] = {}
        if df_ind is None or df_ind.empty:
            return context

        for meta in optionc_meta:
            display_key = meta.get("display_key")
            if display_key not in ("BB_PCT_B_ST", "BB_PCT_B", "BB_PCT_B_LT"):
                continue
            value_col = meta.get("value_col")
            if value_col not in df_ind.columns:
                continue

            pct_b = pd.to_numeric(
                df_ind[value_col], errors="coerce",
            ).astype("float64").replace([np.inf, -np.inf], np.nan)
            status = pd.Series(pd.NA, index=pct_b.index, dtype="object")
            count = pd.Series(pd.NA, index=pct_b.index, dtype="Int64")
            count_exact = pd.Series(pd.NA, index=pct_b.index, dtype="boolean")

            previous_zone = None
            active_side = None
            active_count = 0
            active_exact = False

            for pos, current in enumerate(pct_b.to_numpy(dtype="float64")):
                if not np.isfinite(current):
                    previous_zone = None
                    active_side = None
                    active_count = 0
                    active_exact = False
                    continue

                zone = "lower" if current < 0.0 else (
                    "upper" if current > 1.0 else "inside"
                )

                if zone == "inside":
                    count.iloc[pos] = 0
                    count_exact.iloc[pos] = True
                    if previous_zone == "lower":
                        status.iloc[pos] = "Lower-Band Re-entry"
                    elif previous_zone == "upper":
                        status.iloc[pos] = "Upper-Band Re-entry"
                    elif previous_zone == "inside":
                        status.iloc[pos] = "No Active Breach"
                    else:
                        status.iloc[pos] = "Transition Unavailable"
                    active_side = None
                    active_count = 0
                    active_exact = True
                else:
                    if zone == active_side:
                        active_count += 1
                    else:
                        active_count = 1
                        active_exact = previous_zone is not None
                    active_side = zone
                    count.iloc[pos] = active_count
                    count_exact.iloc[pos] = active_exact

                    side_label = "Lower" if zone == "lower" else "Upper"
                    if previous_zone is None:
                        status.iloc[pos] = (
                            f"Outside {side_label} Band (Onset Unknown)"
                        )
                    elif previous_zone == zone:
                        status.iloc[pos] = f"Continuing {side_label} Breach"
                    else:
                        # A direct jump across both bands is a new breach of
                        # the destination band, not an in-band re-entry.
                        status.iloc[pos] = f"Fresh {side_label} Breach"

                previous_zone = zone

            context[display_key] = {
                "status": status,
                "count": count,
                "count_exact": count_exact,
            }
        return context


    def _build_bbp_downside_exhaustion_context(
        self,
        df_ind: pd.DataFrame,
        optionc_meta: list[dict[str, Any]],
    ) -> Dict[str, Dict[str, pd.Series]]:
        """
        Build full-history factual context for BBP Downside Exhaustion rows.

        This helper does not classify the signal. Score truth remains in the
        rulebook / signal-classifier path.

        For each configured exhaustion row it derives:

          - bbp_3bar_decline
              BBP[t-3] - BBP[t]

          - bbp_3bar_decline_atr_ratio
              (BBP[t-3] - BBP[t]) / ATR14[t]

          - ema_5bar_decline
              EMA[t-5] - EMA[t]

          - ema_5bar_decline_atr_ratio
              (EMA[t-5] - EMA[t]) / ATR14[t]

        Series remain aligned to the complete chronological indicator
        dataframe. Visible-window subsetting occurs later in the rolling
        payload builder.
        """
        context: Dict[str, Dict[str, pd.Series]] = {}

        if df_ind is None or df_ind.empty:
            return context

        for meta in optionc_meta:
            period = meta.get("bbp_downside_exhaustion_period")

            if period is None:
                continue

            try:
                period_int = int(period)
            except (TypeError, ValueError):
                continue

            display_key = meta["display_key"]
            bbp_col = f"BBP_{period_int}"
            ema_col = f"EMA_{period_int}"
            atr_col = "ATR_14"

            required_cols = [
                bbp_col,
                ema_col,
                atr_col,
            ]

            if not all(col in df_ind.columns for col in required_cols):
                continue

            bbp = pd.to_numeric(
                df_ind[bbp_col],
                errors="coerce",
            ).astype("float64")

            ema = pd.to_numeric(
                df_ind[ema_col],
                errors="coerce",
            ).astype("float64")

            atr = pd.to_numeric(
                df_ind[atr_col],
                errors="coerce",
            ).astype("float64")

            safe_atr = atr.where(atr != 0.0)

            bbp_3bar_decline = bbp.shift(3) - bbp
            # Factual path evidence; no Signal reclassification.
            bbp_3bar_consecutive_decline = (
                (bbp < bbp.shift(1))
                & (bbp.shift(1) < bbp.shift(2))
                & (bbp.shift(2) < bbp.shift(3))
            ).where(
                bbp.notna() & bbp.shift(1).notna()
                & bbp.shift(2).notna() & bbp.shift(3).notna()
            )
            ema_5bar_decline = ema.shift(5) - ema

            # Display-only first reversals of the rolling 3-bar BBP MOVE.
            # A movement change is not a BBP zero-line crossing or a Signal.
            move = bbp - bbp.shift(3)
            prior_move = move.shift(1)
            turn_up = (prior_move < 0) & (move > 0)
            turn_down = (prior_move > 0) & (move < 0)
            turn_type = pd.Series(pd.NA, index=bbp.index, dtype="object")
            turn_type.loc[turn_up] = "BlackUp"
            turn_type.loc[turn_down] = "BlackDown"
            # Bearish qualification is inherited from the executable model.
            bear_ema_qualified = (ema_5bar_decline / safe_atr) > 0.25
            turn_type.loc[turn_up & (bbp < 0) & bear_ema_qualified] = "BlueUp"
            # Opposite context is observational: rising EMA, not a new
            # rulebook-approved bullish trend qualification.
            turn_type.loc[turn_down & (bbp > 0) & (ema_5bar_decline < 0)] = "RedDown"

            context[display_key] = {
                "bbp_3bar_decline": bbp_3bar_decline,
                "bbp_3bar_turn_marker": turn_type,
                "bbp_3bar_consecutive_decline": bbp_3bar_consecutive_decline,
                "bbp_3bar_decline_atr_ratio": (
                    bbp_3bar_decline / safe_atr
                ),
                "ema_5bar_decline": ema_5bar_decline,
                "ema_5bar_decline_atr_ratio": (
                    ema_5bar_decline / safe_atr
                ),
            }

        return context


    def calculate_rule_engine_signals_optionc(
        self,
        ticker: str,
        feature_scope: str = "heatmap",
        rules_path: Union[str, Path] = "master_rules_normalized.json",
        save_to_db: bool = False,
        config: Dict[str, Any] | None = None,
        indicators: list[str] | None = None,   #indicators=["SMA"],  # confirm df.columns contains SMA metrics to compute score  
        use_meta_coverage: bool = False,
        return_type: str = "scores",     # "rolling", "both"
        ohlcv_request: Dict[str, Any] | None = None,
    ) -> Any:     #Dict[str, Dict[str, pd.Series]]:
        """
        Run the rulebook/DSL engine on the Option-C indicator DataFrame for `ticker`.

        Returns numeric scores in [-2, 2] for the Option C slice:
        {
            "RSI": {"14": Series[int]},
            "MACD": {"12_26_9": Series[int]},
            "Stochastic": {"14_3_3": Series[int]},
            "ADX": {"14": Series[int]},
        }

        This is a parallel path for the rolling heatmap backend and does not affect
        legacy calculate_technical_indicators() behavior.
        """
        df_ind = self.calculate_optionc_indicators(
            ticker=ticker,
            save_to_db=save_to_db,
            config=config,
            ohlcv_request=ohlcv_request,
            rules_path=rules_path,
        )

        if df_ind is None or df_ind.empty:
            logger.warning(
                "⚠️ [NEW ENGINE] No Option-C indicator data available for rule-engine "
                f"evaluation on {ticker} (df is None/empty)."
            )
            return {}

        # Default indicator set:
        # - If caller provides `indicators`, respect that explicitly.
        # - Otherwise, derive scored-family coverage from `_get_optionc_meta()`
        #   so runtime score coverage stays aligned with emitted rolling rows.
        #
        # This is the correct Option F / rolling-heatmap behavior because
        # `_get_optionc_meta()` is already the single source of truth for
        # rolling payload inclusion.
        optionc_meta = self._get_optionc_meta()

        # UO staged-reversal truth must exist before the rule engine runs because
        # the rulebook projects upstream semantic states into the canonical
        # five-state score. The helper also leaves typed context columns on
        # df_ind for later rolling-payload transport.
        self._build_uo_semantic_context(
            df_ind=df_ind,
            optionc_meta=optionc_meta,
        )

        if indicators is None:
            indicators = sorted({m["engine_indicator"] for m in optionc_meta})
            
        scores = run_optionc_heatmap(
            df_ind, 
            rules_path=_resolve_rulebook_path(rules_path),
            indicators=indicators)

#        # DELETE
        print("SCORES DEBUG families present:", sorted(scores.keys()))
        if "SMA" in scores:
            print("SMA SCORE PARAMS DEBUG:", sorted(scores["SMA"].keys()))
            for pk, series in scores["SMA"].items():
                try:
                    print(
                        f"SMA SCORE SERIES DEBUG {pk}: "
                        f"non_null={int(series.notna().sum())} "
                        f"tail={series.dropna().tail(5).tolist()}"
                    )
                except Exception as e:
                    print(f"SMA SCORE SERIES DEBUG {pk}: error={e}")

        if return_type not in ("scores", "rolling", "rolling_with_context"):
            raise ValueError(
                "return_type must be 'scores', 'rolling', or "
                f"'rolling_with_context', got: {return_type}"
            )

        if return_type in ("rolling", "rolling_with_context"):
            rolling_days = 10
            if isinstance(ohlcv_request, dict):
                try:
                    rolling_days = int(ohlcv_request.get("window_days", 10))
                except (TypeError, ValueError):
                    rolling_days = 10

            rolling_payload = self._build_optionc_rolling_signals(
                ticker=ticker,
                df_ind=df_ind,
                scores=scores,
                days=rolling_days,
            )

            if return_type == "rolling_with_context":
                return {
                    "rolling_payload": rolling_payload,
                    "indicator_context_df": df_ind,
                }

            return rolling_payload
        
        return scores

    def _get_optionc_meta(self) -> list[dict[str, Any]]:
        """
        Single source of truth for rolling heatmap indicator/param inclusion.
        Used by:
          - _build_optionc_rolling_signals() to emit payload cells
          - calculate_rule_engine_signals_optionc(use_meta_coverage=True) to ensure
            we score exactly what we emit
        """
        return [
            {
                "engine_indicator": "RSI",
                "param_key": "14",
                "display_key": "RSI_14",
                "value_col": "RSI_14",
            },
            {
                "engine_indicator": "RSI",
                "param_key": "10",
                "display_key": "RSI_10",
                "value_col": "RSI_10",
            },
            {
                "engine_indicator": "RSI",
                "param_key": "21",
                "display_key": "RSI_21",
                "value_col": "RSI_21",
            },
            {
                "engine_indicator": "RSI",
                "param_key": "30",
                "display_key": "RSI_30",
                "value_col": "RSI_30",
            },
            {
                "engine_indicator": "MACD",
                "param_key": "12_26_9",
                "display_key": "MACD_12_26_9",
                "value_col": "MACD_12_26_9_hist",
            },
            {
                "engine_indicator": "MACD",
                "param_key": "5_34_1",
                "display_key": "MACD_5_34_1",
                "value_col": "MACD_5_34_1_hist",
            },
            {
                "engine_indicator": "MACD",
                "param_key": "8_17_5",
                "display_key": "MACD_8_17_5",
                "value_col": "MACD_8_17_5_hist",
            },
            {
                "engine_indicator": "MACD",
                "param_key": "20_50_10",
                "display_key": "MACD_20_50_10",
                "value_col": "MACD_20_50_10_hist",
            },
            {
                "engine_indicator": "Stochastic",
                "param_key": "14_3_3",
                "display_key": "STOCH_14_3_3",
                "value_col": "STOCHK_14_3_3",
                "extra_value_cols": {
                    "stoch_d": "STOCHD_14_3_3",
                },
            },
            {
                "engine_indicator": "Stochastic",
                "param_key": "5_3_3",
                "display_key": "STOCH_5_3_3",
                "value_col": "STOCHK_5_3_3",
                "extra_value_cols": {
                    "stoch_d": "STOCHD_5_3_3",
                },
            },
            {
                "engine_indicator": "Stochastic",
                "param_key": "21_5_5",
                "display_key": "STOCH_21_5_5",
                "value_col": "STOCHK_21_5_5",
                "extra_value_cols": {
                    "stoch_d": "STOCHD_21_5_5",
                },
            },
            {
                "engine_indicator": "ROC",
                "param_key": "9",
                "display_key": "ROC_9",
                "value_col": "ROC_9",
            },
            {
                "engine_indicator": "ROC",
                "param_key": "12",
                "display_key": "ROC_12",
                "value_col": "ROC_12",
            },
            {
                "engine_indicator": "ROC",
                "param_key": "14",
                "display_key": "ROC_14",
                "value_col": "ROC_14",
            },
            {
                "engine_indicator": "ROC",
                "param_key": "20",
                "display_key": "ROC_20",
                "value_col": "ROC_20",
            },
            {
                "engine_indicator": "ROC",
                "param_key": "50",
                "display_key": "ROC_50",
                "value_col": "ROC_50",
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "10_1.5",
                "display_key": "BB_PCT_B_ST",
                "value_col": "BB_PCT_B_10_1_5",
                "extra_value_cols": {
                    "mid": "BB_10_1.5_mid",
                    "upper": "BB_10_1.5_upper",
                    "lower": "BB_10_1.5_lower",
                },
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "10_1.5",
                "display_key": "BB_BW_ST",
                "value_col": "BB_BW_10_1_5",
                "extra_value_cols": {
                    "mid": "BB_10_1.5_mid",
                    "upper": "BB_10_1.5_upper",
                    "lower": "BB_10_1.5_lower",
                },
                "bb_bw_lookback": 60,
                "bb_bw_state_boundaries": (
                    0.10,
                    0.25,
                    0.75,
                    0.90,
                ),
                "bb_bw_direction_tolerance": 0.03,
                "directional_score_mode": "neutral",
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "20_2.0",
                "display_key": "BB_PCT_B",
                "value_col": "BB_PCT_B",
                "extra_value_cols": {
                    "mid": "BB_20_2_mid",
                    "upper": "BB_20_2_upper",
                    "lower": "BB_20_2_lower",
                },
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "20_2.0",
                "display_key": "BB_BW",
                "value_col": "BB_BW",
                "extra_value_cols": {
                    "mid": "BB_20_2_mid",
                    "upper": "BB_20_2_upper",
                    "lower": "BB_20_2_lower",
                },
                "bb_bw_lookback": 120,
                "bb_bw_state_boundaries": (
                    0.05,
                    0.15,
                    0.85,
                    0.95,
                ),
                "bb_bw_direction_tolerance": 0.02,
                "directional_score_mode": "neutral",
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "50_2.5",
                "display_key": "BB_PCT_B_LT",
                "value_col": "BB_PCT_B_50_2_5",
                "extra_value_cols": {
                    "mid": "BB_50_2.5_mid",
                    "upper": "BB_50_2.5_upper",
                    "lower": "BB_50_2.5_lower",
                },
            },
            {
                "engine_indicator": "Bollinger",
                "param_key": "50_2.5",
                "display_key": "BB_BW_LT",
                "value_col": "BB_BW_50_2_5",
                "extra_value_cols": {
                    "mid": "BB_50_2.5_mid",
                    "upper": "BB_50_2.5_upper",
                    "lower": "BB_50_2.5_lower",
                },
                "bb_bw_lookback": 120,
                "bb_bw_state_boundaries": (
                    0.05,
                    0.15,
                    0.85,
                    0.95,
                ),
                "bb_bw_direction_tolerance": 0.005,
                "directional_score_mode": "neutral",
            },
            # -------------------------
            # Signals — Crossover Event Signal Rows v1
            # -------------------------
            # Event-only rows:
            #   1.0  = bullish crossover event
            #  -1.0  = bearish crossover event
            #   0.0  = valid no-event state
            #   NaN  = missing / warmup / insufficient base or prior data
            #
            # These rows require rule-engine score coverage. They must not use
            # the display-only neutral fallback path.
            {
                "engine_indicator": "Crossover",
                "param_key": "EMA_9_X_EMA_21",
                "display_key": "EMA_9_X_EMA_21",
                "value_col": "EMA_9_X_EMA_21",
                "requires_score": True,
            },
            {
                "engine_indicator": "Crossover",
                "param_key": "SMA_20_X_SMA_50",
                "display_key": "SMA_20_X_SMA_50",
                "value_col": "SMA_20_X_SMA_50",
                "requires_score": True,
            },
            {
                "engine_indicator": "Crossover",
                "param_key": "SMA_50_X_SMA_200",
                "display_key": "SMA_50_X_SMA_200",
                "value_col": "SMA_50_X_SMA_200",
                "requires_score": True,
            },
            # -------------------------
            # Volatility — ATR display rows
            # -------------------------
            # ATR is emitted as a raw numeric/display row here. If semantic
            # score coverage is absent, _build_optionc_rolling_signals()
            # falls back to neutral score/color while preserving the value.
            {
                "engine_indicator": "ATR",
                "param_key": "10",
                "display_key": "ATR_10",
                "value_col": "ATR_10",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "14",
                "display_key": "ATR_14",
                "value_col": "ATR_14",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "50",
                "display_key": "ATR_50",
                "value_col": "ATR_50",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "5",
                "display_key": "ATR_5",
                "value_col": "ATR_5",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "9",
                "display_key": "ATR_9",
                "value_col": "ATR_9",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "13",
                "display_key": "ATR_13",
                "value_col": "ATR_13",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "20",
                "display_key": "ATR_20",
                "value_col": "ATR_20",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "21",
                "display_key": "ATR_21",
                "value_col": "ATR_21",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "100",
                "display_key": "ATR_100",
                "value_col": "ATR_100",
            },
            {
                "engine_indicator": "ATR",
                "param_key": "200",
                "display_key": "ATR_200",
                "value_col": "ATR_200",
            },            
            {
                "engine_indicator": "Williams_R",
                "param_key": "5",
                "display_key": "WILLR_5",
                "value_col": "WILLR_5",
            },
            {
                "engine_indicator": "Williams_R",
                "param_key": "14",
                "display_key": "WILLR_14",
                "value_col": "WILLR_14",
            },
            {
                "engine_indicator": "Williams_R",
                "param_key": "20",
                "display_key": "WILLR_20",
                "value_col": "WILLR_20",
            },
            {
                "engine_indicator": "ADX",
                "param_key": "9",
                "display_key": "ADX_9",
                "value_col": "ADX_9",
            },
            {
                "engine_indicator": "ADX",
                "param_key": "14",
                "display_key": "ADX_14",
                "value_col": "ADX_14",
            },
            {
                "engine_indicator": "ADX",
                "param_key": "20",
                "display_key": "ADX_20",
                "value_col": "ADX_20",
            },            
            {
                "engine_indicator": "VWMA",
                "param_key": "10",
                "display_key": "VWMA_10",
                "value_col": "VWMA_10",
            },
            {
                "engine_indicator": "VWMA",
                "param_key": "20",
                "display_key": "VWMA_20",
                "value_col": "VWMA_20",
            },
            {
                "engine_indicator": "VWMA",
                "param_key": "50",
                "display_key": "VWMA_50",
                "value_col": "VWMA_50",
            },
            # -------------------------
            # Option B — Core Volume
            # -------------------------
            {
                "engine_indicator": "MFI",
                "param_key": "10",
                "display_key": "MFI_10",
                "value_col": "MFI_10",
            },
            {
                "engine_indicator": "MFI",
                "param_key": "14",
                "display_key": "MFI_14",
                "value_col": "MFI_14",
            },
            {
                "engine_indicator": "MFI",
                "param_key": "30",
                "display_key": "MFI_30",
                "value_col": "MFI_30",
            },
            {
                "engine_indicator": "CMF",
                "param_key": "10",
                "display_key": "CMF_10",
                "value_col": "CMF_10",
            },
            {
                "engine_indicator": "CMF",
                "param_key": "21",
                "display_key": "CMF_21",
                "value_col": "CMF_21",
            },
            {
                "engine_indicator": "CMF",
                "param_key": "30",
                "display_key": "CMF_30",
                "value_col": "CMF_30",
            },
            {
                "engine_indicator": "CMF",
                "param_key": "50",
                "display_key": "CMF_50",
                "value_col": "CMF_50",
            },
            {
                "engine_indicator": "OBV",
                "param_key": "0",
                "display_key": "OBV",
                "value_col": "OBV",
            },

            # -------------------------
            # Option B — ERI / BullBearPower
            # -------------------------
            {
                "engine_indicator": "BullBearPower",
                "param_key": "10",
                "display_key": "BullBearPower_10",
                "value_col": "BullBearPower_10",   # primary numeric (alias of BBP_10)
                "extra_value_cols": {
                    "BullPower": "BullPower_10",
                    "BearPower": "BearPower_10",
                    "BBP": "BBP_10",
                }
            },
            {
                "engine_indicator": "BullBearPower",
                "param_key": "13",
                "display_key": "BullBearPower_13",
                "value_col": "BullBearPower_13",   # primary numeric (alias of BBP_13)
                "extra_value_cols": {
                    "BullPower": "BullPower_13",
                    "BearPower": "BearPower_13",
                    "BBP": "BBP_13",
                }
            },
            {
                "engine_indicator": "BullBearPower",
                "param_key": "21",
                "display_key": "BullBearPower_21",
                "value_col": "BullBearPower_21",   # primary numeric (alias of BBP_21)
                "extra_value_cols": {
                    "BullPower": "BullPower_21",
                    "BearPower": "BearPower_21",
                    "BBP": "BBP_21",
                }
            },

            # -------------------------
            # BBP Downside Exhaustion
            # -------------------------
            # Independent score identity; display value deliberately reuses
            # the corresponding existing BullBearPower numeric series.
            {
                "engine_indicator": "BBP_Downside_Exhaustion",
                "param_key": "10",
                "display_key": "BBP_DOWNSIDE_EXHAUSTION_10",
                "value_col": "BullBearPower_10",
                "bbp_downside_exhaustion_period": 10,
            },
            {
                "engine_indicator": "BBP_Downside_Exhaustion",
                "param_key": "13",
                "display_key": "BBP_DOWNSIDE_EXHAUSTION_13",
                "value_col": "BullBearPower_13",
                "bbp_downside_exhaustion_period": 13,
            },
            {
                "engine_indicator": "BBP_Downside_Exhaustion",
                "param_key": "21",
                "display_key": "BBP_DOWNSIDE_EXHAUSTION_21",
                "value_col": "BullBearPower_21",
                "bbp_downside_exhaustion_period": 21,
            },

            # -------------------------
            # Additions for UI mock (v1 expansion)
            # -------------------------
            {
                "engine_indicator": "EMA",
                "param_key": "5",
                "display_key": "EMA_5",
                "value_col": "EMA_5",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "8",
                "display_key": "EMA_8",
                "value_col": "EMA_8",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "10",
                "display_key": "EMA_10",
                "value_col": "EMA_10",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "13",
                "display_key": "EMA_13",
                "value_col": "EMA_13",
            },            
            {
                "engine_indicator": "EMA",
                "param_key": "20",
                "display_key": "EMA_20",
                "value_col": "EMA_20",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "21",
                "display_key": "EMA_21",
                "value_col": "EMA_21",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "50",
                "display_key": "EMA_50",
                "value_col": "EMA_50",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "100",
                "display_key": "EMA_100",
                "value_col": "EMA_100",
            },
            {
                "engine_indicator": "EMA",
                "param_key": "200",
                "display_key": "EMA_200",
                "value_col": "EMA_200",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "10",
                "display_key": "SMA_10",
                "value_col": "SMA_10",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "20",
                "display_key": "SMA_20",
                "value_col": "SMA_20",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "50",
                "display_key": "SMA_50",
                "value_col": "SMA_50",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "100",
                "display_key": "SMA_100",
                "value_col": "SMA_100",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "200",
                "display_key": "SMA_200",
                "value_col": "SMA_200",
            },
            {
                "engine_indicator": "SMA",
                "param_key": "250",
                "display_key": "SMA_250",
                "value_col": "SMA_250",
            },
#            {
#                "engine_indicator": "SMA",
#                "param_key": "300",
#                "display_key": "SMA_300",
#                "value_col": "SMA_300",
#            },            
            {
                "engine_indicator": "HMA",
                "param_key": "9",
                "display_key": "HMA_9",
                "value_col": "HMA_9",
            },
            {
                "engine_indicator": "HMA",
                "param_key": "16",
                "display_key": "HMA_16",
                "value_col": "HMA_16",
            }, 
            {
                "engine_indicator": "HMA",
                "param_key": "21",
                "display_key": "HMA_21",
                "value_col": "HMA_21",
            }, 
            {
                "engine_indicator": "HMA",
                "param_key": "50",
                "display_key": "HMA_50",
                "value_col": "HMA_50",
            },                       
            {
                "engine_indicator": "HMA",
                "param_key": "55",
                "display_key": "HMA_55",
                "value_col": "HMA_55",
            },
            {
                "engine_indicator": "HMA",
                "param_key": "200",
                "display_key": "HMA_200",
                "value_col": "HMA_200",
            },    
            {
                "engine_indicator": "CCI",
                "param_key": "10",
                "display_key": "CCI_10",
                "value_col": "CCI_10",
            },
            {
                "engine_indicator": "CCI",
                "param_key": "14",
                "display_key": "CCI_14",
                "value_col": "CCI_14",
            },
            {
                "engine_indicator": "CCI",
                "param_key": "20",
                "display_key": "CCI_20",
                "value_col": "CCI_20",
            },

            # Ultimate Oscillator: family name matches rulebook ("Ultimate_Oscillator"),
            # instance variables in expressions bind to UO_<fast>_<medium>_<slow>
            {
                "engine_indicator": "Ultimate_Oscillator",
                "param_key": "5_10_15",
                "display_key": "UO_5_10_15",
                "value_col": "UO_5_10_15",
            },
            {
                "engine_indicator": "Ultimate_Oscillator",
                "param_key": "7_14_28",
                "display_key": "UO_7_14_28",
                "value_col": "UO_7_14_28",
            },
            {
                "engine_indicator": "Ultimate_Oscillator",
                "param_key": "10_20_40",
                "display_key": "UO_10_20_40",
                "value_col": "UO_10_20_40",
            },
            # -------------------------
            # Momentum — DPO cycle/exhaustion rows
            # -------------------------
            # Display metric is DPO_PCT_<length>, where DPO_PCT is
            # DPO / price * 100, stored in percentage points.
            {
                "engine_indicator": "DPO",
                "param_key": "11",
                "display_key": "DPO_11",
                "value_col": "DPO_PCT_11",
                "extra_value_cols": {
                    "raw_dpo": "DPO_11",
                    "dpo_delta": "DPO_DELTA_11",
                    "dpo_delta_pct": "DPO_DELTA_PCT_11",
                },
            },
            {
                "engine_indicator": "DPO",
                "param_key": "21",
                "display_key": "DPO_21",
                "value_col": "DPO_PCT_21",
                "extra_value_cols": {
                    "raw_dpo": "DPO_21",
                    "dpo_delta": "DPO_DELTA_21",
                    "dpo_delta_pct": "DPO_DELTA_PCT_21",
                },
            },
            {
                "engine_indicator": "DPO",
                "param_key": "40",
                "display_key": "DPO_40",
                "value_col": "DPO_PCT_40",
                "extra_value_cols": {
                    "raw_dpo": "DPO_40",
                    "dpo_delta": "DPO_DELTA_40",
                    "dpo_delta_pct": "DPO_DELTA_PCT_40",
                },
            },
        ]

    # Helper to resolve trading-day windows ('As-of' vs 'Start')
    def _resolve_trading_window(
        self,
        *,
        idx: pd.DatetimeIndex,
        days: int,
        anchor_mode: str,
        anchor_date: Any | None,
    ) -> pd.DatetimeIndex:
        """
        Resolve a trading-day window from an index.

        anchor_mode:
          - "asof": window ends at (<=) anchor_date (or last available if None)
          - "start": window begins at (>=) anchor_date (or first available if None)
        """
        if idx is None or len(idx) == 0:
            return idx

        days = int(days) if days is not None else 10
        days = max(1, days)

        # Normalize anchor_date -> Timestamp (or None)
        ts = None
        if anchor_date:
            try:
                ts = pd.Timestamp(anchor_date)
            except Exception:
                ts = None

        if anchor_mode == "start":
            # Start anchor: first trading day >= ts
            if ts is None:
                start_pos = 0
            else:
                start_pos = int(idx.searchsorted(ts, side="left"))
                start_pos = min(max(start_pos, 0), len(idx) - 1)

            end_pos = min(start_pos + days, len(idx))
            return idx[start_pos:end_pos]

        # Default: "asof"
        if ts is None:
            end_pos = len(idx)
        else:
            # End anchor: last trading day <= ts
            end_pos = int(idx.searchsorted(ts, side="right"))
            end_pos = min(max(end_pos, 1), len(idx))

        start_pos = max(end_pos - days, 0)
        return idx[start_pos:end_pos]

    def _build_optionc_rolling_signals(
        self,
        ticker: str,
        df_ind: pd.DataFrame,
        scores: Dict[str, Dict[str, pd.Series]],
        days: int = 10,
        anchor_mode: str = "asof",
        anchor_date: Any | None = None,
    ) -> Dict[str, Any]:
        """
        Build rolling heatmap payload for the *rule-engine* indicator set.

        Historical note:
          - This started as "Option C only" during the initial vertical slice.
          - As we onboard additional momentum params (Option A), the same payload
            contract remains, but the indicator/param coverage expands via metadata.
        """
        if df_ind is None or df_ind.empty or not scores:
            return {
                "engine": "optionc_rulebook_v1",
                "status": "empty",
                "ticker": ticker,
                "dates": [],
                "short_term": None,
                "intermediate_term": None,
                "long_term": None,
                "composite_scores": {"short_term": None, "overall": None},
                "extras": {},
            }

        df_ind = df_ind.sort_index()

        # Rolling metadata:
        #   This list controls which indicator/param variants are emitted into the
        #   rolling heatmap payload. Resolve it before presentation-window subsetting
        #   because BB_BW semantic context requires full chronological history.
        optionc_meta = self._get_optionc_meta()


        # ROC context is calculated once from full chronological history.
        # Consumers receive dated facts only; classification remains unchanged.
        roc_context_by_display_key = self._build_roc_event_context(df_ind)

        # WILLR facts precede presentation-window selection.
        willr_context_by_display_key = self._build_willr_event_context(df_ind)

        # MFI structural events are derived once on the full chronological
        # history; visible-window subsetting and scoring remain unchanged.
        mfi_divergence_by_display_key: Dict[str, Dict[str, Any]] = {}
        mfi_failure_swing_by_display_key: Dict[str, Dict[str, Any]] = {}
        mfi_standing_by_display_key: Dict[str, Dict[str, pd.Series]] = {}
        mfi_session_by_display_key: Dict[str, Dict[str, Any]] = {}

        if any(f"MFI_{period}" in df_ind.columns for period in (10, 14, 30)):
            mfi_divergence_by_display_key = (
                self._build_mfi_divergence_context(df_ind)
            )
            mfi_failure_swing_by_display_key = (
                self._build_mfi_failure_swing_context(df_ind)
            )
            mfi_standing_by_display_key = (
                self._build_mfi_standing_context(df_ind)
            )
            mfi_session_by_display_key = (
                self._build_mfi_session_context(df_ind)
            )

        # BB_BW semantic context must be derived on the complete chronological
        # indicator history before any visible-date/window reduction.
        bb_bw_context = self._build_bb_bw_semantic_context(
            df_ind=df_ind,
            optionc_meta=optionc_meta,
        )

        # %B breach and re-entry facts are based on the complete chronological
        # indicator history, never on the cropped visible-date window.
        bb_pct_b_breach_context = self._build_bb_pct_b_breach_context(
            df_ind=df_ind,
            optionc_meta=optionc_meta,
        )

        # BBP Downside Exhaustion hover facts also depend on lagged full-history
        # observations. Derive them before any presentation-window reduction.
        bbp_downside_exhaustion_context = (
            self._build_bbp_downside_exhaustion_context(
                df_ind=df_ind,
                optionc_meta=optionc_meta,
            )
        )

        # Log line for verifying 'input date' in rolling heatmap
        #  DEBUG: rolling heatmap index alignment
        try:
            logger.info("=== RollingHeatmap DEBUG: index alignment ===")

            # df_ind index diagnostics
            logger.info(
                "[df_ind.index] type=%s tz=%s min=%s max=%s",
                type(df_ind.index),
                getattr(df_ind.index, "tz", None),
                df_ind.index.min(),
                df_ind.index.max(),
            )

            # pick one representative score series
            sample_series = None
            for fam, fam_dict in scores.items():
                for k, s in fam_dict.items():
                    if s is not None and len(s) > 0:
                        sample_series = s
                        logger.info(
                            "[score_series] family=%s key=%s type=%s tz=%s min=%s max=%s",
                            fam,
                            k,
                            type(s.index),
                            getattr(s.index, "tz", None),
                            s.index.min(),
                            s.index.max(),
                        )
                        break
                if sample_series is not None:
                    break

            if sample_series is None:
                logger.warning("[RollingHeatmap DEBUG] No non-empty score series found")

        except Exception as e:
            logger.exception("RollingHeatmap DEBUG failed: %s", e)        

        # --- Phase III (UI-only): date window selection (presentation only) ---
        window_dates = self._resolve_trading_window(
            idx=df_ind.index,
            days=int(days),
            anchor_mode=anchor_mode or "asof",
            anchor_date=anchor_date,
        )

        # ----------------------------
        # Phase III (UI-only): Price series for display row
        # Classification: Display-Only Row (never enters scoring)
        # ----------------------------
        try:
            # Prefer canonical helper when available
            from calculations.indicator_preprocessor import _get_price_series  # adjust import if needed
            price_series = _get_price_series(df_ind)
        except Exception:
            # Fallback: keep semantics aligned with canonical rule (Adj Close preferred)
            price_series = df_ind["Adj Close"] if "Adj Close" in df_ind.columns else df_ind.get("Close")

        price_values: List[Optional[float]] = []
        if price_series is not None:
            price_slice = price_series.reindex(window_dates)
            for v in price_slice.tolist():
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    price_values.append(None)
                else:
                    try:
                        price_values.append(float(v))
                    except (TypeError, ValueError):
                        price_values.append(None)

        # Ensure alignment (adapter expects one value per date)
        if len(price_values) != len(window_dates):
            price_values = (price_values + [None] * len(window_dates))[: len(window_dates)]

        date_keys = [
            d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d)
            for d in window_dates
        ]

        score_to_label = {v: k for k, v in DEFAULT_SIGNAL_SCORES.items()}

        # Bull/Bear Power — Elder-Ray setup context.
        #
        # Context only: this does not alter the primary BullBearPower
        # Buy / Neutral / Sell score.
        #
        # Derive from full df_ind history before iterating over the visible
        # rolling window so the first displayed date can still use its
        # immediately preceding trading row.
        elder_ray_setup_by_display_key: Dict[str, pd.Series] = {}
        elder_ray_divergence_by_display_key: Dict[str, pd.Series] = {}
        bbp_rule_history_by_display_key: Dict[str, Dict[str, pd.Series]] = {}
        for bbp_period in (10, 13, 21):
            bbp_col = f"BBP_{bbp_period}"
            if bbp_col in df_ind.columns:
                bbp_series = pd.to_numeric(df_ind[bbp_col], errors="coerce")
                bbp_rule_history_by_display_key[f"BullBearPower_{bbp_period}"] = {
                    "bbp_prior_value": bbp_series.shift(1),
                    "bbp_two_sessions_ago": bbp_series.shift(2),
                }

        # ADX visual events are derived once on full chronological history.
        # Confirmed swing events are emitted on pivot+2, never backpainted.
        adx_visual_by_display_key = self._build_adx_visual_context(df_ind)

        # STOCH emerging divergence: detect on full chronological history,
        # before visible-window reduction, using the approved awareness-first
        # reference pivot / first-alert episode algorithm.
        stoch_divergence_by_display_key = (
            self._build_stoch_emerging_divergence_context(df_ind)
        )

        # Fresh K/D crossovers and true predecessor values come from the full
        # chronological series, never the cropped visible heatmap window.
        # These are display facts only; scores and rule states are untouched.
        stoch_kd_context_by_display_key: Dict[str, Dict[str, pd.Series]] = {}
        for variant in ("5_3_3", "14_3_3", "21_5_5"):
            k_col, d_col = f"STOCHK_{variant}", f"STOCHD_{variant}"
            if k_col not in df_ind.columns or d_col not in df_ind.columns:
                continue
            k = pd.to_numeric(df_ind[k_col], errors="coerce")
            d = pd.to_numeric(df_ind[d_col], errors="coerce")
            spread = k - d
            previous = spread.shift(1)
            cross = pd.Series(None, index=df_ind.index, dtype="object")
            cross.loc[previous.notna() & (previous <= 0) & (spread > 0)] = "Bullish"
            cross.loc[previous.notna() & (previous >= 0) & (spread < 0)] = "Bearish"
            stoch_kd_context_by_display_key[f"STOCH_{variant}"] = {
                "cross": cross,
                "prior_k": k.shift(1),
                "prior_d": d.shift(1),
            }

        # CCI context-only event truth.
        #
        # These series are derived from full df_ind history before the
        # visible rolling window is sliced:
        #
        # - divergence uses the same confirmed five-bar PRICE pivots as BBP,
        #   while sampling the applicable CCI series on the pivot dates;
        # - zero-line crossover is an event-only transition in CCI itself.
        #
        # Neither context changes CCI rule-engine scores.
        cci_divergence_by_display_key: Dict[str, pd.Series] = {}
        cci_zero_line_crossover_by_display_key: Dict[str, pd.Series] = {}
        # Event evidence is stored at the confirmation date, never the pivot date.
        cci_divergence_evidence_by_display_key: Dict[
            str, Dict[Any, Dict[str, Any]]
        ] = {}
        cci_prior_value_by_display_key: Dict[str, pd.Series] = {}

        # Reuse the class-level five-bar pivot implementation so BBP, CCI,
        # and UO share one structural definition. Existing BBP/CCI code below
        # continues to call the local names unchanged.
        _confirmed_swing_low_5bar = self._confirmed_swing_low_5bar
        _confirmed_swing_high_5bar = self._confirmed_swing_high_5bar

        for period in (10, 13, 21):
            ema_col = f"EMA_{period}"
            bull_col = f"BullPower_{period}"
            bear_col = f"BearPower_{period}"

            required_cols = {ema_col, bull_col, bear_col}
            if not required_cols.issubset(df_ind.columns):
                continue

            ema = pd.to_numeric(df_ind[ema_col], errors="coerce")
            bull_power = pd.to_numeric(
                df_ind[bull_col],
                errors="coerce",
            )
            bear_power = pd.to_numeric(
                df_ind[bear_col],
                errors="coerce",
            )

            prior_ema = ema.shift(1)
            prior_bull_power = bull_power.shift(1)
            prior_bear_power = bear_power.shift(1)

            valid = (
                ema.notna()
                & prior_ema.notna()
                & bull_power.notna()
                & prior_bull_power.notna()
                & bear_power.notna()
                & prior_bear_power.notna()
            )

            bullish_setup = (
                valid
                & (ema > prior_ema)
                & (bear_power < 0)
                & (bear_power > prior_bear_power)
            )

            bearish_setup = (
                valid
                & (ema < prior_ema)
                & (bull_power > 0)
                & (bull_power < prior_bull_power)
            )

            setup = pd.Series(pd.NA, index=df_ind.index, dtype="object")
            setup.loc[valid] = "None"
            setup.loc[bullish_setup] = "Bullish"
            setup.loc[bearish_setup] = "Bearish"

            display_key = f"BullBearPower_{period}"

            elder_ray_setup_by_display_key[
                display_key
            ] = setup

            # Elder-Ray divergence is structural/event context only.
            #
            # Price owns the pivot dates:
            # - bullish divergence compares consecutive 5-bar PRICE swing lows
            #   and samples Bear Power on those exact pivot dates;
            # - bearish divergence compares consecutive 5-bar PRICE swing highs
            #   and samples Bull Power on those exact pivot dates.
            #
            # A pivot at t becomes confirmed at t+2 trading bars. Therefore the
            # event is emitted at t+2 and is never back-painted onto t.
            low_pivots = _confirmed_swing_low_5bar(df_ind["Low"])
            high_pivots = _confirmed_swing_high_5bar(df_ind["High"])

            low_positions = np.flatnonzero(low_pivots.to_numpy())
            high_positions = np.flatnonzero(high_pivots.to_numpy())

            bullish_confirmation_positions: set[int] = set()
            bearish_confirmation_positions: set[int] = set()

            first_bullish_evaluable_position: int | None = None
            first_bearish_evaluable_position: int | None = None

            # Bullish divergence:
            # lower PRICE swing low + higher Bear Power.
            for previous_pos, current_pos in zip(
                low_positions[:-1],
                low_positions[1:],
            ):
                previous_price = df_ind["Low"].iloc[previous_pos]
                current_price = df_ind["Low"].iloc[current_pos]
                previous_power = df_ind[bear_col].iloc[previous_pos]
                current_power = df_ind[bear_col].iloc[current_pos]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_power,
                        current_power,
                    )
                ):
                    continue

                confirmation_pos = current_pos + 2
                if confirmation_pos >= len(df_ind):
                    continue

                if first_bullish_evaluable_position is None:
                    first_bullish_evaluable_position = confirmation_pos

                if (
                    current_price < previous_price
                    and current_power > previous_power
                ):
                    bullish_confirmation_positions.add(
                        confirmation_pos
                    )

            # Bearish divergence:
            # higher PRICE swing high + lower Bull Power.
            for previous_pos, current_pos in zip(
                high_positions[:-1],
                high_positions[1:],
            ):
                previous_price = df_ind["High"].iloc[previous_pos]
                current_price = df_ind["High"].iloc[current_pos]
                previous_power = df_ind[bull_col].iloc[previous_pos]
                current_power = df_ind[bull_col].iloc[current_pos]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_power,
                        current_power,
                    )
                ):
                    continue

                confirmation_pos = current_pos + 2
                if confirmation_pos >= len(df_ind):
                    continue

                if first_bearish_evaluable_position is None:
                    first_bearish_evaluable_position = confirmation_pos

                if (
                    current_price > previous_price
                    and current_power < previous_power
                ):
                    bearish_confirmation_positions.add(
                        confirmation_pos
                    )

            divergence = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            # "None" means both bullish and bearish divergence directions are
            # operational for the date, but neither confirms an event.
            #
            # Before enough confirmed swing history exists for both sides,
            # absence is not asserted and the field remains missing.
            evaluable_positions = [
                position
                for position in (
                    first_bullish_evaluable_position,
                    first_bearish_evaluable_position,
                )
                if position is not None
            ]

            if len(evaluable_positions) == 2:
                first_fully_evaluable_position = max(
                    evaluable_positions
                )
                divergence.iloc[
                    first_fully_evaluable_position:
                ] = "None"

            # A directional event can still be valid before both directions
            # become fully evaluable, so event dates are applied after the
            # general None initialization.
            for confirmation_pos in bullish_confirmation_positions:
                divergence.iloc[confirmation_pos] = "Bullish"

            for confirmation_pos in bearish_confirmation_positions:
                divergence.iloc[confirmation_pos] = "Bearish"

            # Production diagnostics across the approved Custom-bucket sample
            # found no same-date bullish/bearish collisions. Defensively avoid
            # asserting either direction if one ever occurs rather than invent
            # an unsupported precedence rule.
            collision_positions = (
                bullish_confirmation_positions
                & bearish_confirmation_positions
            )
            for confirmation_pos in collision_positions:
                divergence.iloc[confirmation_pos] = pd.NA

            elder_ray_divergence_by_display_key[
                display_key
            ] = divergence

        # CCI — confirmed price/oscillator divergence and zero-line crossover.
        #
        # Context only:
        # - no score changes;
        # - no rulebook changes;
        # - no back-painting.
        #
        # Reuse the same confirmed five-bar PRICE pivot helpers already used
        # above by Elder-Ray divergence. CCI-specific semantics differ only in
        # the sampled oscillator series and comparison.
        for period in (10, 14, 20):
            display_key = f"CCI_{period}"
            cci_col = display_key

            if cci_col not in df_ind.columns:
                continue

            cci = pd.to_numeric(
                df_ind[cci_col],
                errors="coerce",
            )

            # ----------------------------------------------------------
            # CCI zero-line crossover
            # ----------------------------------------------------------
            prior_cci = cci.shift(1)
            cci_prior_value_by_display_key[display_key] = prior_cci
            zero_cross_valid = (
                cci.notna()
                & prior_cci.notna()
            )

            zero_line_crossover = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            zero_line_crossover.loc[
                zero_cross_valid
            ] = "None"

            uptrend_bias = (
                zero_cross_valid
                & (prior_cci <= 0)
                & (cci > 0)
            )

            downtrend_bias = (
                zero_cross_valid
                & (prior_cci >= 0)
                & (cci < 0)
            )

            zero_line_crossover.loc[
                uptrend_bias
            ] = "Uptrend Bias"

            zero_line_crossover.loc[
                downtrend_bias
            ] = "Downtrend Bias"

            cci_zero_line_crossover_by_display_key[
                display_key
            ] = zero_line_crossover

            # ----------------------------------------------------------
            # CCI divergence
            # ----------------------------------------------------------
            # Price owns the pivot dates.
            #
            # Bullish:
            # lower PRICE swing low + higher CCI at the newer pivot.
            #
            # Bearish:
            # higher PRICE swing high + lower CCI at the newer pivot.
            #
            # A pivot at t becomes knowable only at t+2, so any divergence
            # event is emitted at t+2 rather than back-painted onto t.
            low_pivots = _confirmed_swing_low_5bar(
                df_ind["Low"]
            )
            high_pivots = _confirmed_swing_high_5bar(
                df_ind["High"]
            )

            low_positions = np.flatnonzero(
                low_pivots.to_numpy()
            )
            high_positions = np.flatnonzero(
                high_pivots.to_numpy()
            )

            bullish_confirmation_positions: set[int] = set()
            bearish_confirmation_positions: set[int] = set()
            # Each record reuses the exact pivot pair that qualified the event.
            event_evidence: Dict[int, Dict[str, Any]] = {}

            first_bullish_evaluable_position: int | None = None
            first_bearish_evaluable_position: int | None = None

            for previous_pos, current_pos in zip(
                low_positions[:-1],
                low_positions[1:],
            ):
                previous_price = df_ind["Low"].iloc[
                    previous_pos
                ]
                current_price = df_ind["Low"].iloc[
                    current_pos
                ]
                previous_cci = cci.iloc[previous_pos]
                current_cci = cci.iloc[current_pos]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_cci,
                        current_cci,
                    )
                ):
                    continue

                confirmation_pos = current_pos + 2

                if confirmation_pos >= len(df_ind):
                    continue

                if first_bullish_evaluable_position is None:
                    first_bullish_evaluable_position = (
                        confirmation_pos
                    )

                if (
                    current_price < previous_price
                    and current_cci > previous_cci
                ):
                    bullish_confirmation_positions.add(
                        confirmation_pos
                    )
                    if all(np.isfinite(float(value)) for value in (
                        previous_price, current_price, previous_cci, current_cci
                    )):
                        event_evidence[confirmation_pos] = {
                            "cci_divergence_prior_pivot_date": pd.Timestamp(
                                df_ind.index[previous_pos]
                            ).date().isoformat(),
                            "cci_divergence_current_pivot_date": pd.Timestamp(
                                df_ind.index[current_pos]
                            ).date().isoformat(),
                            "cci_divergence_prior_price": float(previous_price),
                            "cci_divergence_current_price": float(current_price),
                            "cci_divergence_prior_cci": float(previous_cci),
                            "cci_divergence_current_cci": float(current_cci),
                            "cci_divergence_price_basis": "lows",
                        }

            for previous_pos, current_pos in zip(
                high_positions[:-1],
                high_positions[1:],
            ):
                previous_price = df_ind["High"].iloc[
                    previous_pos
                ]
                current_price = df_ind["High"].iloc[
                    current_pos
                ]
                previous_cci = cci.iloc[previous_pos]
                current_cci = cci.iloc[current_pos]

                if any(
                    pd.isna(value)
                    for value in (
                        previous_price,
                        current_price,
                        previous_cci,
                        current_cci,
                    )
                ):
                    continue

                confirmation_pos = current_pos + 2

                if confirmation_pos >= len(df_ind):
                    continue

                if first_bearish_evaluable_position is None:
                    first_bearish_evaluable_position = (
                        confirmation_pos
                    )

                if (
                    current_price > previous_price
                    and current_cci < previous_cci
                ):
                    bearish_confirmation_positions.add(
                        confirmation_pos
                    )
                    if all(np.isfinite(float(value)) for value in (
                        previous_price, current_price, previous_cci, current_cci
                    )):
                        event_evidence[confirmation_pos] = {
                            "cci_divergence_prior_pivot_date": pd.Timestamp(
                                df_ind.index[previous_pos]
                            ).date().isoformat(),
                            "cci_divergence_current_pivot_date": pd.Timestamp(
                                df_ind.index[current_pos]
                            ).date().isoformat(),
                            "cci_divergence_prior_price": float(previous_price),
                            "cci_divergence_current_price": float(current_price),
                            "cci_divergence_prior_cci": float(previous_cci),
                            "cci_divergence_current_cci": float(current_cci),
                            "cci_divergence_price_basis": "highs",
                        }

            cci_divergence = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            # Match the existing BBP evaluability contract:
            # "None" means both divergence directions are operational
            # for this date and neither direction confirms today.
            evaluable_positions = [
                position
                for position in (
                    first_bullish_evaluable_position,
                    first_bearish_evaluable_position,
                )
                if position is not None
            ]

            if len(evaluable_positions) == 2:
                first_fully_evaluable_position = max(
                    evaluable_positions
                )
                cci_divergence.iloc[
                    first_fully_evaluable_position:
                ] = "None"

            # Directional events may validly occur before both directions
            # become fully evaluable, so apply them after None initialization.
            for confirmation_pos in bullish_confirmation_positions:
                cci_divergence.iloc[
                    confirmation_pos
                ] = "Bullish"

            for confirmation_pos in bearish_confirmation_positions:
                cci_divergence.iloc[
                    confirmation_pos
                ] = "Bearish"

            # Do not invent event precedence if a pathological same-date
            # bullish/bearish collision ever occurs.
            collision_positions = (
                bullish_confirmation_positions
                & bearish_confirmation_positions
            )

            for confirmation_pos in collision_positions:
                cci_divergence.iloc[
                    confirmation_pos
                ] = pd.NA
                event_evidence.pop(confirmation_pos, None)

            cci_divergence_by_display_key[
                display_key
            ] = cci_divergence
            cci_divergence_evidence_by_display_key[display_key] = {
                df_ind.index[position]: evidence
                for position, evidence in event_evidence.items()
            }

        # VWMA context-only hover truth.
        #
        # Derive these series once from full chronological history before
        # presentation-window reduction. They do not alter VWMA score truth.
        #
        # Per VWMA horizon:
        # - price distance is normalized by ATR(14)
        # - VWMA/SMA spread is shown as a percentage difference
        # - spread direction compares the current spread with the prior bar
        # - VWMA/SMA trends are simple day-over-day directions
        # - volume activity compares current volume with that VWMA horizon's
        #   average volume
        #
        # The 120-session volume percentile is shared by VWMA(10/20/50)
        # because it answers a stock-relative anomaly question rather than
        # a horizon-relative participation question.
        vwma_context_by_display_key: Dict[
            str,
            Dict[str, pd.Series],
        ] = {}

        volume_series = None
        volume_percentile_120 = None
        vwma_volume_extreme_event = None

        if "Volume" in df_ind.columns:
            volume_series = pd.to_numeric(
                df_ind["Volume"],
                errors="coerce",
            )

            volume_percentile_120 = (
                volume_series
                .rolling(
                    window=120,
                    min_periods=120,
                )
                .rank(pct=True)
                * 100.0
            )

            if "Close" in df_ind.columns:
                close_for_volume_event = pd.to_numeric(
                    df_ind["Close"],
                    errors="coerce",
                )

                price_delta = close_for_volume_event.diff()

                vwma_volume_extreme_event = pd.Series(
                    pd.NA,
                    index=df_ind.index,
                    dtype="object",
                )

                high_volume = (
                    volume_percentile_120 >= 95.0
                )

                low_volume = (
                    volume_percentile_120 <= 5.0
                )

                price_up = price_delta > 0.0
                price_down = price_delta < 0.0

                vwma_volume_extreme_event.loc[
                    high_volume & price_up
                ] = "high_up"

                vwma_volume_extreme_event.loc[
                    high_volume & price_down
                ] = "high_down"

                vwma_volume_extreme_event.loc[
                    low_volume & price_up
                ] = "low_up"

                vwma_volume_extreme_event.loc[
                    low_volume & price_down
                ] = "low_down"

        for meta in optionc_meta:
            if meta.get("engine_indicator") != "VWMA":
                continue

            display_key = str(
                meta.get("display_key", "")
            )

            param_key = str(
                meta.get("param_key", "")
            )

            try:
                period = int(param_key)
            except (TypeError, ValueError):
                continue

            vwma_col = f"VWMA_{period}"
            sma_col = f"SMA_{period}"
            atr_col = "ATR_14"

            required_cols = [
                "Close",
                vwma_col,
                sma_col,
                atr_col,
            ]

            if not all(
                col in df_ind.columns
                for col in required_cols
            ):
                continue

            close = pd.to_numeric(
                df_ind["Close"],
                errors="coerce",
            )

            vwma = pd.to_numeric(
                df_ind[vwma_col],
                errors="coerce",
            )

            sma = pd.to_numeric(
                df_ind[sma_col],
                errors="coerce",
            )

            atr = (
                pd.to_numeric(
                    df_ind[atr_col],
                    errors="coerce",
                )
                .replace(0.0, np.nan)
            )

            safe_sma = sma.replace(
                0.0,
                np.nan,
            )

            price_distance_atr = (
                close - vwma
            ) / atr

            vwma_sma_spread_abs = (
                vwma - sma
            )

            # Display context only: reuse the same ATR-normalized separation
            # already referenced by VWMA Strong-state rule expressions.
            vwma_sma_spread_atr = vwma_sma_spread_abs / atr

            vwma_sma_spread_pct = (
                (vwma / safe_sma) - 1.0
            ) * 100.0

            spread_delta = (
                vwma_sma_spread_pct.diff()
            )

            spread_direction = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            spread_direction.loc[
                spread_delta > 0
            ] = "Rising"

            spread_direction.loc[
                spread_delta < 0
            ] = "Falling"

            spread_direction.loc[
                spread_delta == 0
            ] = "Unchanged"

            vwma_delta = vwma.diff()

            vwma_direction = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            vwma_direction.loc[
                vwma_delta > 0
            ] = "Rising"

            vwma_direction.loc[
                vwma_delta < 0
            ] = "Falling"

            vwma_direction.loc[
                vwma_delta == 0
            ] = "Unchanged"

            sma_delta = sma.diff()

            sma_direction = pd.Series(
                pd.NA,
                index=df_ind.index,
                dtype="object",
            )

            sma_direction.loc[
                sma_delta > 0
            ] = "Rising"

            sma_direction.loc[
                sma_delta < 0
            ] = "Falling"

            sma_direction.loc[
                sma_delta == 0
            ] = "Unchanged"

            volume_ratio = None

            if isinstance(
                volume_series,
                pd.Series,
            ):
                average_volume = (
                    volume_series
                    .rolling(
                        window=period,
                        min_periods=period,
                    )
                    .mean()
                    .replace(0.0, np.nan)
                )

                volume_ratio = (
                    volume_series
                    / average_volume
                ).replace(
                    [np.inf, -np.inf],
                    np.nan,
                )

            vwma_context_by_display_key[
                display_key
            ] = {
                "price_distance_atr": (
                    price_distance_atr
                ),
                "vwma_sma_spread_abs": (
                    vwma_sma_spread_abs
                ),
                "vwma_sma_spread_atr": (
                    vwma_sma_spread_atr
                ),
                "vwma_sma_spread_pct": (
                    vwma_sma_spread_pct
                ),
                "spread_direction": (
                    spread_direction
                ),
                "vwma_direction": (
                    vwma_direction
                ),
                "sma_direction": (
                    sma_direction
                ),
                "volume_ratio": (
                    volume_ratio
                ),
                "volume_percentile_120": (
                    volume_percentile_120
                ),
                "volume_extreme_event": (
                    vwma_volume_extreme_event
                ),
            }

        # HMA context-only hover truth.
        #
        # Derive these series once from full chronological history before
        # presentation-window reduction. They do not alter HMA score truth.
        #
        # All HMA rows expose:
        # - ATR-normalized price distance
        # - canonical 14-bar normalized HMA slope
        #
        # Designated turning-context rows additionally expose:
        # - HMA16 turn + HMA16 14-bar slope trend context
        # - HMA21 turn + HMA55 one-bar direction
        # - HMA55 turn + HMA200 one-bar direction
        #
        # Turn definition:
        #   Up:
        #       HMA[t] > HMA[t-1]
        #       and HMA[t-1] <= HMA[t-2]
        #
        #   Down:
        #       HMA[t] < HMA[t-1]
        #       and HMA[t-1] >= HMA[t-2]
        #
        # Turn Context remains descriptive and does not alter the primary
        # five-state HMA score.
        hma_context_by_display_key: Dict[
            str,
            Dict[str, pd.Series],
        ] = {}

        hma_timing_specs = {
            "HMA_16": {
                "trend_mode": "same_slope",
                "trend_reference_col": "HMA_16",
            },
            "HMA_21": {
                "trend_mode": "slow_hma",
                "trend_reference_col": "HMA_55",
            },
            "HMA_55": {
                "trend_mode": "slow_hma",
                "trend_reference_col": "HMA_200",
            },
        }

        for meta in optionc_meta:
            if meta.get("engine_indicator") != "HMA":
                continue

            display_key = str(
                meta.get("display_key", "")
            )

            param_key = str(
                meta.get("param_key", "")
            )

            try:
                period = int(param_key)
            except (TypeError, ValueError):
                continue

            hma_col = f"HMA_{period}"
            slope_col = (
                f"{hma_col}_slope__linreg_14"
            )
            atr_col = "ATR_14"

            required_cols = [
                "Close",
                hma_col,
                slope_col,
                atr_col,
            ]

            if not all(
                col in df_ind.columns
                for col in required_cols
            ):
                continue

            close = pd.to_numeric(
                df_ind["Close"],
                errors="coerce",
            )

            hma = pd.to_numeric(
                df_ind[hma_col],
                errors="coerce",
            )

            slope = pd.to_numeric(
                df_ind[slope_col],
                errors="coerce",
            )

            atr = (
                pd.to_numeric(
                    df_ind[atr_col],
                    errors="coerce",
                )
                .replace(0.0, np.nan)
            )

            safe_hma = hma.replace(
                0.0,
                np.nan,
            )

            price_distance_atr = (
                close - hma
            ) / atr

            slope_pct_per_bar = (
                slope
                / safe_hma
                * 100.0
            ).replace(
                [np.inf, -np.inf],
                np.nan,
            )

            hma_context: Dict[
                str,
                pd.Series,
            ] = {
                "price_distance_atr": (
                    price_distance_atr
                ),
                "slope_pct_per_bar": (
                    slope_pct_per_bar
                ),
            }

            timing_spec = hma_timing_specs.get(
                display_key
            )

            if timing_spec is not None:
                valid_turn_inputs = (
                    hma.notna()
                    & hma.shift(1).notna()
                    & hma.shift(2).notna()
                )

                turn = pd.Series(
                    pd.NA,
                    index=df_ind.index,
                    dtype="object",
                )

                turn.loc[
                    valid_turn_inputs
                ] = "None"

                turn_up = (
                    valid_turn_inputs
                    & (hma > hma.shift(1))
                    & (
                        hma.shift(1)
                        <= hma.shift(2)
                    )
                )

                turn_down = (
                    valid_turn_inputs
                    & (hma < hma.shift(1))
                    & (
                        hma.shift(1)
                        >= hma.shift(2)
                    )
                )

                turn.loc[
                    turn_up
                ] = "Up"

                turn.loc[
                    turn_down
                ] = "Down"

                trend_context = pd.Series(
                    pd.NA,
                    index=df_ind.index,
                    dtype="object",
                )

                if (
                    timing_spec["trend_mode"]
                    == "same_slope"
                ):
                    valid_trend = (
                        slope_pct_per_bar.notna()
                    )

                    trend_context.loc[
                        valid_trend
                        & (
                            slope_pct_per_bar
                            > 0.0
                        )
                    ] = "Rising"

                    trend_context.loc[
                        valid_trend
                        & (
                            slope_pct_per_bar
                            < 0.0
                        )
                    ] = "Falling"

                    trend_context.loc[
                        valid_trend
                        & (
                            slope_pct_per_bar
                            == 0.0
                        )
                    ] = "Flat"

                else:
                    trend_reference_col = str(
                        timing_spec[
                            "trend_reference_col"
                        ]
                    )

                    if (
                        trend_reference_col
                        in df_ind.columns
                    ):
                        trend_reference = pd.to_numeric(
                            df_ind[
                                trend_reference_col
                            ],
                            errors="coerce",
                        )

                        trend_delta = (
                            trend_reference.diff()
                        )

                        valid_trend = (
                            trend_reference.notna()
                            & trend_reference.shift(1).notna()
                        )

                        trend_context.loc[
                            valid_trend
                            & (
                                trend_delta
                                > 0.0
                            )
                        ] = "Rising"

                        trend_context.loc[
                            valid_trend
                            & (
                                trend_delta
                                < 0.0
                            )
                        ] = "Falling"

                        trend_context.loc[
                            valid_trend
                            & (
                                trend_delta
                                == 0.0
                            )
                        ] = "Flat"

                turn_context = pd.Series(
                    pd.NA,
                    index=df_ind.index,
                    dtype="object",
                )

                turn_context.loc[
                    (turn == "Up")
                    & (
                        trend_context
                        == "Rising"
                    )
                ] = "Bullish Trend-Aligned"

                turn_context.loc[
                    (turn == "Up")
                    & (
                        trend_context
                        == "Falling"
                    )
                ] = "Bullish Counter-Trend"

                turn_context.loc[
                    (turn == "Down")
                    & (
                        trend_context
                        == "Falling"
                    )
                ] = "Bearish Trend-Aligned"

                turn_context.loc[
                    (turn == "Down")
                    & (
                        trend_context
                        == "Rising"
                    )
                ] = "Bearish Counter-Trend"

                hma_context["turn"] = turn
                hma_context[
                    "trend_context"
                ] = trend_context
                hma_context[
                    "turn_context"
                ] = turn_context

            hma_context_by_display_key[
                display_key
            ] = hma_context

        # Display-only full-history predecessor for %B hover opening.
        # The first heatmap date may begin after the calculation history.
        bb_pct_b_prior_by_display_key = {
            meta["display_key"]: df_ind[meta["value_col"]].shift(1)
            for meta in optionc_meta
            if meta["display_key"] in {
                "BB_PCT_B_ST", "BB_PCT_B", "BB_PCT_B_LT"
            }
            and meta["value_col"] in df_ind.columns
        }

        indicators = [m["display_key"] for m in optionc_meta]
        data: Dict[str, Dict[str, Any]] = {}

        for idx, dt in enumerate(window_dates):
            date_key = date_keys[idx]
            row_cells: Dict[str, Any] = {}

            for meta in optionc_meta:
                eng_name = meta["engine_indicator"]
                param_key = meta["param_key"]
                display_key = meta["display_key"]
                value_col = meta["value_col"]

                # Always try to source the raw display value from the indicator dataframe.
                value = None
                if value_col in df_ind.columns and dt in df_ind.index:
                    v = df_ind.loc[dt, value_col]
                    if not pd.isna(v):
                        try:
                            value = float(v)
                        except (TypeError, ValueError):
                            value = None

                score_mode = meta.get("directional_score_mode")

                # BB_BW is explicitly nondirectional. A valid Bandwidth value
                # always maps to Neutral / 0 and must not inherit the parent
                # Bollinger directional score used by %B.
                if score_mode == "neutral":
                    if value is None:
                        continue

                    score_int = 0
                    label = "neutral"

                else:
                    series_dict = scores.get(eng_name, {})
                    score_series = series_dict.get(param_key)

                    # Default path: score-driven row (existing behavior)
                    if score_series is not None and dt in score_series.index:
                        raw_score = score_series.loc[dt]
                        if pd.isna(raw_score):
                            continue

                        try:
                            score_int = int(raw_score)
                        except (TypeError, ValueError):
                            continue

                        label = score_to_label.get(score_int, "neutral")

                    # Display-only fallback: allow rows with raw numeric values
                    # even when semantic score coverage does not exist yet.
                    #
                    # Crossover rows opt out via requires_score=True because they
                    # are event-score rows, not display-only rows. If their score
                    # coverage is missing, they must remain absent rather than
                    # appearing as false neutral cells.
                    elif value is not None and not meta.get("requires_score"):
                        score_int = 0
                        label = "neutral"

                    else:
                        continue


                # Optional typed context for richer hover / downstream UI.
                # Existing numeric extras remain numeric; BB_BW also carries
                # upstream semantic state/direction strings.
                extras: Dict[str, Any] = {}

                if eng_name == "Williams_R":
                    facts = willr_context_by_display_key.get(display_key, {}).get(dt)
                    if isinstance(facts, dict):
                        # Record actual score coverage independently of the
                        # existing display-only Neutral fallback.
                        authoritative_score = None
                        authoritative_series = scores.get(eng_name, {}).get(param_key)
                        if isinstance(authoritative_series, pd.Series):
                            candidate = authoritative_series.get(dt)
                            if np.isscalar(candidate) and pd.notna(candidate):
                                try:
                                    if float(candidate) in (-2, -1, 0, 1, 2):
                                        authoritative_score = int(candidate)
                                except (TypeError, ValueError, OverflowError):
                                    pass
                        extras["willr_evidence"] = dict(
                            facts, authoritative_score=authoritative_score
                        )

                # MFI: transport full-history, date-qualified evidence only.
                # Do not infer an absence of divergence when no price-pivot
                # comparison was evaluated on this date.
                if eng_name == "MFI":
                    divergence_ctx = mfi_divergence_by_display_key.get(
                        display_key, {}
                    )

                    swing_ctx = mfi_failure_swing_by_display_key.get(
                        display_key, {}
                    )
                    standing_ctx = mfi_standing_by_display_key.get(
                        display_key, {}
                    )
                    for source_name, extra_name in (
                        ("historical_percentile", "mfi_historical_percentile"),
                        ("historical_higher_count", "mfi_historical_higher_count"),
                    ):
                        source_series = standing_ctx.get(source_name)
                        if isinstance(source_series, pd.Series):
                            observed = source_series.get(dt)
                            if observed is not None and pd.notna(observed):
                                if np.isfinite(float(observed)):
                                    extras[extra_name] = float(observed)

                    session_ctx = mfi_session_by_display_key.get(
                        display_key, {}
                    )

                    for source_name, extra_name in (
                        ("prior_value", "mfi_prior_value"),
                        ("extreme_duration", "mfi_extreme_duration"),
                        ("price_current", "mfi_price_current"),
                        ("price_prior", "mfi_price_prior"),
                        ("volume_current", "mfi_volume_current"),
                        ("volume_prior", "mfi_volume_prior"),
                        ("volume_ratio", "mfi_volume_ratio"),
                        ("volume_percentile_120", "mfi_volume_percentile_120"),
                        ("typical_price_current", "mfi_typical_price_current"),
                        ("typical_price_prior", "mfi_typical_price_prior"),
                    ):
                        series = session_ctx.get(source_name)
                        if isinstance(series, pd.Series):
                            observed = series.get(dt)
                            if observed is not None and pd.notna(observed):
                                numeric = float(observed)
                                if np.isfinite(numeric):
                                    extras[extra_name] = numeric

                    if "mfi_extreme_duration" in extras:
                        lower_bounds = session_ctx.get(
                            "extreme_duration_at_least"
                        )
                        if isinstance(lower_bounds, pd.Series):
                            extras["mfi_extreme_duration_at_least"] = bool(
                                lower_bounds.get(dt, False)
                            )

                    transitions = session_ctx.get("zone_transition")
                    if isinstance(transitions, pd.Series):
                        transition = transitions.get(dt)
                        if isinstance(transition, str) and transition:
                            extras["mfi_zone_transition"] = transition

                    if "mfi_price_current" in extras:
                        extras["mfi_price_basis"] = session_ctx.get(
                            "price_basis"
                        )

                    direction_series = session_ctx.get("flow_direction")
                    if isinstance(direction_series, pd.Series):
                        direction = direction_series.get(dt)
                        if direction in ("Positive", "Negative", "None"):
                            extras["mfi_flow_direction"] = direction

                    divergence_events = divergence_ctx.get(
                        "events", {}
                    ).get(dt, [])

                    if divergence_events:
                        extras["mfi_divergence_events"] = [
                            dict(record) for record in divergence_events
                        ]

                    divergence_evaluation = divergence_ctx.get(
                        "evaluations", {}
                    ).get(dt)

                    if isinstance(divergence_evaluation, dict):
                        extras["mfi_divergence_evaluations"] = dict(
                            divergence_evaluation
                        )

                    swing_events = swing_ctx.get(
                        "events", {}
                    ).get(dt, [])

                    if swing_events:
                        extras["mfi_failure_swing_events"] = [
                            dict(record) for record in swing_events
                        ]

                    swing_evaluation = swing_ctx.get(
                        "evaluations", {}
                    ).get(dt)

                    if isinstance(swing_evaluation, dict):
                        extras["mfi_failure_swing_evaluation"] = dict(
                            swing_evaluation
                        )

                if eng_name == "ROC":
                    roc_context = roc_context_by_display_key.get(display_key)
                    if roc_context:
                        dated_event = roc_context["events"].get(dt)
                        if isinstance(dated_event, dict):
                            extras.update(dated_event)
                        for context_name, extras_name in (
                            ("prior_roc", "roc_prior_value"),
                            ("current_price", "roc_price_current"),
                            ("prior_price", "roc_price_prior"),
                            ("historical_percentile", "roc_historical_percentile"),
                            ("historical_higher_count", "roc_historical_higher_count"),
                            ("rvol20", "roc_relative_volume_20"),
                        ):
                            source_series = roc_context.get(context_name)
                            if not isinstance(source_series, pd.Series):
                                continue
                            raw_context = source_series.get(dt)
                            if raw_context is not None and pd.notna(raw_context):
                                if np.isfinite(float(raw_context)):
                                    extras[extras_name] = float(raw_context)
                        first_ready = roc_context.get("divergence_ready_from")
                        if first_ready is not None:
                            history_pos = df_ind.index.get_loc(dt)
                            if isinstance(history_pos, (int, np.integer)):
                                extras["roc_divergence_evaluable"] = (
                                    int(history_pos) >= first_ready
                                )

                # CMF: transport true full-history predecessors and the
                # same-index canonical price comparison before display slicing.
                # These facts are hover-only and do not affect scores.
                if eng_name == "CMF" and dt in df_ind.index:
                    history_pos = df_ind.index.get_loc(dt)
                    if isinstance(history_pos, (int, np.integer)):
                        for lag, field in (
                            (1, "cmf_prior_value"),
                            (2, "cmf_prior2_value"),
                            (3, "cmf_prior3_value"),
                            (4, "cmf_prior4_value"),
                        ):
                            prior_pos = history_pos - lag
                            if prior_pos < 0 or value_col not in df_ind.columns:
                                continue
                            prior_raw = df_ind.iloc[prior_pos][value_col]
                            if pd.notna(prior_raw):
                                try:
                                    prior_numeric = float(prior_raw)
                                    if np.isfinite(prior_numeric):
                                        extras[field] = prior_numeric
                                except (TypeError, ValueError):
                                    pass

                        if (
                            isinstance(price_series, pd.Series)
                            and price_series.index.equals(df_ind.index)
                        ):
                            for lag, field in (
                                (0, "cmf_price_current"),
                                (1, "cmf_price_prior"),
                            ):
                                price_pos = history_pos - lag
                                if price_pos < 0:
                                    continue
                                price_raw = price_series.iloc[price_pos]
                                if pd.notna(price_raw):
                                    try:
                                        price_numeric = float(price_raw)
                                        if np.isfinite(price_numeric):
                                            extras[field] = price_numeric
                                    except (TypeError, ValueError):
                                        pass
                            extras["cmf_price_basis"] = (
                                "Adj Close" if "Adj Close" in df_ind.columns
                                else "Close"
                            )

                extra_value_cols = (
                    meta.get("extra_value_cols")
                    if isinstance(meta, dict)
                    else None
                )

                if isinstance(extra_value_cols, dict) and dt in df_ind.index:
                    for k, col in extra_value_cols.items():
                        if col in df_ind.columns:
                            ev = df_ind.loc[dt, col]
                            if not pd.isna(ev):
                                try:
                                    extras[k] = float(ev)
                                except (TypeError, ValueError):
                                    pass

                # BBP Downside Exhaustion factual context.
                #
                # These series were derived on complete chronological history
                # before visible-window reduction. This block only transports
                # the already-computed values into the rolling payload.
                exhaustion_ctx = (
                    bbp_downside_exhaustion_context.get(
                        display_key
                    )
                )

                if isinstance(exhaustion_ctx, dict):
                    for context_key in (
                        "bbp_3bar_decline",
                        "bbp_3bar_consecutive_decline",
                        "bbp_3bar_decline_atr_ratio",
                        "ema_5bar_decline",
                        "ema_5bar_decline_atr_ratio",
                    ):
                        context_series = exhaustion_ctx.get(
                            context_key
                        )

                        if (
                            isinstance(context_series, pd.Series)
                            and dt in context_series.index
                        ):
                            raw_context_value = context_series.loc[dt]

                            if not pd.isna(raw_context_value):
                                try:
                                    extras[context_key] = (
                                        bool(raw_context_value)
                                        if context_key == "bbp_3bar_consecutive_decline"
                                        else float(raw_context_value)
                                    )
                                except (TypeError, ValueError):
                                    pass

                # BBP first-move marker: transported from full-history
                # context, never recomputed from the visible heatmap window.
                if isinstance(exhaustion_ctx, dict):
                    marker_series = exhaustion_ctx.get("bbp_3bar_turn_marker")
                    if isinstance(marker_series, pd.Series) and dt in marker_series.index:
                        marker_value = marker_series.loc[dt]
                        if isinstance(marker_value, str) and marker_value in {
                            "BlueUp", "RedDown", "BlackUp", "BlackDown"
                        }:
                            extras["bbp_3bar_turn_marker"] = marker_value

                # Bollinger Bandwidth semantic context:
                #
                # - Standalone BB_BW rows consume their own full-history context.
                # - %B rows consume the already-computed context from the matching
                #   BB_BW sibling row for hover-only volatility context.
                #
                # No percentile/state/direction logic is recomputed here.
                pct_b_to_bw_key = {
                    "BB_PCT_B_ST": "BB_BW_ST",
                    "BB_PCT_B": "BB_BW",
                    "BB_PCT_B_LT": "BB_BW_LT",
                }

                bw_context_key = pct_b_to_bw_key.get(
                    display_key,
                    display_key,
                )

                bw_ctx = bb_bw_context.get(bw_context_key)

                # %B hover also receives the matching raw Bandwidth value.
                if display_key in pct_b_to_bw_key and dt in df_ind.index:
                    bw_value_cols = {
                        "BB_PCT_B_ST": "BB_BW_10_1_5",
                        "BB_PCT_B": "BB_BW",
                        "BB_PCT_B_LT": "BB_BW_50_2_5",
                    }

                    bw_value_col = bw_value_cols.get(display_key)

                    if (
                        bw_value_col is not None
                        and bw_value_col in df_ind.columns
                    ):
                        raw_bandwidth = df_ind.loc[dt, bw_value_col]

                        if not pd.isna(raw_bandwidth):
                            try:
                                extras["bandwidth_value"] = float(
                                    raw_bandwidth
                                )
                            except (TypeError, ValueError):
                                pass

                if isinstance(bw_ctx, dict):
                    percentile_series = bw_ctx.get("percentile")
                    relative_change_series = bw_ctx.get("relative_change")
                    state_series = bw_ctx.get("volatility_state")
                    direction_series = bw_ctx.get("bandwidth_direction")

                    # Percentile and one-bar relative-change remain owned by
                    # standalone BB_BW rows. %B consumes only the user-facing
                    # Bandwidth value/state/direction sibling context.
                    if display_key.startswith("BB_BW"):
                        if (
                            isinstance(percentile_series, pd.Series)
                            and dt in percentile_series.index
                        ):
                            raw_percentile = percentile_series.loc[dt]
                            if not pd.isna(raw_percentile):
                                extras["bandwidth_percentile"] = float(
                                    raw_percentile
                                )

                        if (
                            isinstance(relative_change_series, pd.Series)
                            and dt in relative_change_series.index
                        ):
                            raw_relative_change = relative_change_series.loc[dt]
                            if not pd.isna(raw_relative_change):
                                extras["bandwidth_relative_change"] = float(
                                    raw_relative_change
                                )

                    if (
                        isinstance(state_series, pd.Series)
                        and dt in state_series.index
                    ):
                        raw_state = state_series.loc[dt]
                        if not pd.isna(raw_state):
                            extras["volatility_state"] = str(raw_state)

                    if (
                        isinstance(direction_series, pd.Series)
                        and dt in direction_series.index
                    ):
                        raw_direction = direction_series.loc[dt]
                        if not pd.isna(raw_direction):
                            extras["bandwidth_direction"] = str(
                                raw_direction
                            )

                    # Display-only evidence is now also available to standalone
                    # BB_BW. No new percentile or event is calculated here.
                    if display_key in pct_b_to_bw_key or display_key.startswith("BB_BW"):
                        for series_key, extra_key in (
                            ("percentile", "bandwidth_percentile"),
                            ("relative_change", "bandwidth_relative_change"),
                            ("delta_1d", "bandwidth_delta_1d"),
                            ("delta_5d", "bandwidth_delta_5d"),
                            ("relative_5d", "bandwidth_relative_5d"),
                            ("direction_streak", "bandwidth_direction_streak"),
                            ("direction_streak_exact", "bandwidth_streak_exact"),
                            ("compression_exit", "bandwidth_compression_exit"),
                        ):
                            series = bw_ctx.get(series_key)
                            if not isinstance(series, pd.Series) or dt not in series.index:
                                continue
                            raw = series.loc[dt]
                            if pd.isna(raw):
                                continue
                            if series_key in ("direction_streak_exact", "compression_exit"):
                                extras[extra_key] = bool(raw)
                            elif series_key == "direction_streak":
                                extras[extra_key] = int(raw)
                            else:
                                numeric = float(raw)
                                if np.isfinite(numeric):
                                    extras[extra_key] = numeric

                # %B-only predecessor: preserves correct Δ/Trend on the
                # first visible date without changing canonical numeric truth.
                bb_prior = bb_pct_b_prior_by_display_key.get(display_key)
                if isinstance(bb_prior, pd.Series) and dt in bb_prior.index:
                    raw_prior = bb_prior.loc[dt]
                    if pd.notna(raw_prior) and np.isfinite(float(raw_prior)):
                        extras["bb_pct_b_prior_value"] = float(raw_prior)

                # Standalone Bandwidth borrows the matching %B classification
                # and numeric reading only as contextual presentation evidence.
                # Never replace the canonical BB_BW Neutral / 0 score.
                bw_to_pct_b_key = {
                    "BB_BW_ST": ("BB_PCT_B_ST", "BB_PCT_B_10_1_5"),
                    "BB_BW": ("BB_PCT_B", "BB_PCT_B"),
                    "BB_BW_LT": ("BB_PCT_B_LT", "BB_PCT_B_50_2_5"),
                }
                pct_b_sibling = bw_to_pct_b_key.get(display_key)
                if pct_b_sibling and dt in df_ind.index:
                    _, pct_b_value_col = pct_b_sibling
                    if pct_b_value_col in df_ind.columns:
                        raw_pct_b = df_ind.loc[dt, pct_b_value_col]
                        if pd.notna(raw_pct_b):
                            try:
                                pct_b_number = float(raw_pct_b)
                                if np.isfinite(pct_b_number):
                                    extras["bb_pct_b_companion_value"] = pct_b_number
                            except (TypeError, ValueError, OverflowError):
                                pass
                    sibling_scores = scores.get("Bollinger", {}).get(param_key)
                    if isinstance(sibling_scores, pd.Series) and dt in sibling_scores.index:
                        raw_sibling_score = sibling_scores.loc[dt]
                        if pd.notna(raw_sibling_score):
                            try:
                                sibling_score = int(raw_sibling_score)
                                if (
                                    float(raw_sibling_score) == sibling_score
                                    and sibling_score in (-2, -1, 0, 1, 2)
                                ):
                                    extras["bb_pct_b_companion_score"] = sibling_score
                            except (TypeError, ValueError, OverflowError):
                                pass

                # Carry the same full-history %B breach evidence into the
                # sibling Bandwidth hover. No new breach classification.
                breach_key = pct_b_sibling[0] if pct_b_sibling else display_key
                breach_ctx = bb_pct_b_breach_context.get(breach_key)
                if isinstance(breach_ctx, dict) and dt in df_ind.index:
                    status_series = breach_ctx.get("status")
                    count_series = breach_ctx.get("count")
                    exact_series = breach_ctx.get("count_exact")
                    if isinstance(status_series, pd.Series):
                        raw_status = status_series.loc[dt]
                        if pd.notna(raw_status):
                            extras["bb_breach_status"] = str(raw_status)
                    if isinstance(count_series, pd.Series):
                        raw_count = count_series.loc[dt]
                        if pd.notna(raw_count):
                            extras["bb_breach_count"] = int(raw_count)
                    if isinstance(exact_series, pd.Series):
                        raw_exact = exact_series.loc[dt]
                        if pd.notna(raw_exact):
                            extras["bb_breach_count_exact"] = bool(raw_exact)

                # Bull/Bear Power — carry the upstream Elder-Ray setup
                # label as typed context only. This does not alter score truth.
                if eng_name == "BullBearPower":
                    # Display-only observations from full chronological history.
                    # They select Rule prose; classification remains upstream-owned.
                    for context_key, history_series in (
                        bbp_rule_history_by_display_key.get(display_key, {}).items()
                    ):
                        observation = history_series.loc[dt]
                        if pd.notna(observation) and np.isfinite(observation):
                            extras[context_key] = float(observation)
                    setup_series = elder_ray_setup_by_display_key.get(
                        display_key
                    )

                    if (
                        isinstance(setup_series, pd.Series)
                        and dt in setup_series.index
                    ):
                        raw_setup = setup_series.loc[dt]

                        if not pd.isna(raw_setup):
                            extras["elder_ray_setup"] = str(
                                raw_setup
                            )

                    divergence_series = (
                        elder_ray_divergence_by_display_key.get(
                            display_key
                        )
                    )

                    if (
                        isinstance(divergence_series, pd.Series)
                        and dt in divergence_series.index
                    ):
                        raw_divergence = divergence_series.loc[dt]

                        if not pd.isna(raw_divergence):
                            extras["elder_ray_divergence"] = str(
                                raw_divergence
                            )

                # ADX display-only metadata. All timing/leadership and two-move
                # observations are based on full history and not recomputed
                # in either Plotly/SCD consumer.
                if eng_name == "ADX":
                    visual = adx_visual_by_display_key.get(display_key, {})
                    if visual:
                        event = visual["events"].get(dt)
                        if isinstance(event, dict):
                            extras.update(event)
                        style = visual["spread_style"].get(dt)
                        leader = visual["leader"].get(dt)
                        if style in ("Widening", "Narrowing") and leader in ("Bulls", "Bears"):
                            extras["adx_visual_spread_style"] = style
                            extras["adx_visual_spread_leader"] = leader

                # STOCH awareness-only divergence metadata. No score, pivot,
                # or event recomputation occurs in the adapter/UI layer.
                if eng_name == "Stochastic":
                    kd_context = stoch_kd_context_by_display_key.get(display_key, {})
                    if kd_context:
                        cross = kd_context["cross"].get(dt)
                        if cross in ("Bullish", "Bearish"):
                            extras["stoch_kd_crossover"] = cross
                        for field, source in (
                            ("stoch_prior_k", "prior_k"),
                            ("stoch_prior_d", "prior_d"),
                        ):
                            prior = kd_context[source].get(dt)
                            if prior is not None and pd.notna(prior):
                                extras[field] = float(prior)

                    event_series = stoch_divergence_by_display_key.get(
                        display_key
                    )
                    if (
                        isinstance(event_series, pd.Series)
                        and dt in event_series.index
                    ):
                        event = event_series.loc[dt]
                        if isinstance(event, dict):
                            extras.update(event)

                # CCI context-only transport.
                #
                # Divergence, supporting pivot evidence, previous-session CCI,
                # and zero-line truth are derived above from full history.
                # Downstream adapter/UI layers must not recalculate events.
                if eng_name == "CCI":
                    prior_series = cci_prior_value_by_display_key.get(display_key)
                    if isinstance(prior_series, pd.Series) and dt in prior_series.index:
                        prior_value = prior_series.loc[dt]
                        if pd.notna(prior_value) and np.isfinite(prior_value):
                            extras["cci_prior_value"] = float(prior_value)

                    divergence_series = (
                        cci_divergence_by_display_key.get(
                            display_key
                        )
                    )

                    if (
                        isinstance(divergence_series, pd.Series)
                        and dt in divergence_series.index
                    ):
                        raw_divergence = divergence_series.loc[dt]

                        if not pd.isna(raw_divergence):
                            extras["cci_divergence"] = str(
                                raw_divergence
                            )
                            if raw_divergence in ("Bullish", "Bearish"):
                                evidence = cci_divergence_evidence_by_display_key.get(
                                    display_key, {}
                                ).get(dt)
                                if isinstance(evidence, dict):
                                    extras.update(evidence)

                    zero_cross_series = (
                        cci_zero_line_crossover_by_display_key.get(
                            display_key
                        )
                    )

                    if (
                        isinstance(zero_cross_series, pd.Series)
                        and dt in zero_cross_series.index
                    ):
                        raw_zero_cross = zero_cross_series.loc[dt]

                        if not pd.isna(raw_zero_cross):
                            extras["cci_zero_line_crossover"] = str(
                                raw_zero_cross
                            )

                # UO staged-reversal context transport.
                #
                # All semantic/event truth is derived upstream on complete
                # chronological history before scoring and before visible-window
                # reduction. The payload carries typed facts only; downstream
                # adapter/UI layers must not recalculate UO semantics.
                if eng_name == "Ultimate_Oscillator":
                    prefix = f"UO_{param_key}"

                    uo_extra_columns = {
                        "uo_semantic_state":
                            f"{prefix}_SEMANTIC_STATE",
                        "uo_zone":
                            f"{prefix}_ZONE",
                        "uo_divergence_direction":
                            f"{prefix}_DIVERGENCE_DIRECTION",
                        "uo_confirmation_status":
                            f"{prefix}_CONFIRMATION_STATUS",
                        "uo_confirmation_level":
                            f"{prefix}_CONFIRMATION_LEVEL",
                        "uo_confirmation_event_date":
                            f"{prefix}_CONFIRMATION_EVENT_DATE",
                        "uo_confirmation_sessions_remaining":
                            f"{prefix}_CONFIRMATION_SESSIONS_REMAINING",
                        "uo_prior_pivot_date":
                            f"{prefix}_PRIOR_PIVOT_DATE",
                        "uo_current_pivot_date":
                            f"{prefix}_CURRENT_PIVOT_DATE",
                        "uo_divergence_event_date":
                            f"{prefix}_DIVERGENCE_EVENT_DATE",
                        "uo_prior_price_pivot":
                            f"{prefix}_PRIOR_PRICE_PIVOT",
                        "uo_current_price_pivot":
                            f"{prefix}_CURRENT_PRICE_PIVOT",
                        "uo_prior_uo_pivot":
                            f"{prefix}_PRIOR_UO_PIVOT",
                        "uo_current_uo_pivot":
                            f"{prefix}_CURRENT_UO_PIVOT",
                        "uo_pressure_bias":
                            f"{prefix}_PRESSURE_BIAS",
                        "uo_centerline_crossover":
                            f"{prefix}_CENTERLINE_CROSSOVER",
                        "uo_pressure_fast":
                            f"{prefix}_PRESSURE_FAST",
                        "uo_pressure_medium":
                            f"{prefix}_PRESSURE_MEDIUM",
                        "uo_pressure_slow":
                            f"{prefix}_PRESSURE_SLOW",
                    }

                    numeric_uo_extra_keys = {
                        "uo_confirmation_level",
                        "uo_confirmation_sessions_remaining",
                        "uo_prior_price_pivot",
                        "uo_current_price_pivot",
                        "uo_prior_uo_pivot",
                        "uo_current_uo_pivot",
                        "uo_pressure_fast",
                        "uo_pressure_medium",
                        "uo_pressure_slow",
                    }

                    date_uo_extra_keys = {
                        "uo_confirmation_event_date",
                        "uo_prior_pivot_date",
                        "uo_current_pivot_date",
                        "uo_divergence_event_date",
                    }

                    for (
                        extra_key,
                        column_name,
                    ) in uo_extra_columns.items():
                        if column_name not in df_ind.columns:
                            continue

                        raw_uo_extra = df_ind.loc[
                            dt,
                            column_name,
                        ]

                        if pd.isna(raw_uo_extra):
                            continue

                        if (
                            extra_key
                            in numeric_uo_extra_keys
                        ):
                            try:
                                extras[
                                    extra_key
                                ] = float(
                                    raw_uo_extra
                                )
                            except (
                                TypeError,
                                ValueError,
                            ):
                                continue

                        elif (
                            extra_key
                            in date_uo_extra_keys
                        ):
                            try:
                                extras[
                                    extra_key
                                ] = pd.Timestamp(
                                    raw_uo_extra
                                ).date().isoformat()
                            except (
                                TypeError,
                                ValueError,
                            ):
                                continue

                        else:
                            extras[
                                extra_key
                            ] = str(
                                raw_uo_extra
                            )

                # VWMA context-only transport.
                #
                # All numeric/directional truth is derived once above from
                # full chronological history. Downstream adapter/UI code owns
                # formatting only and must not recalculate these values.
                if eng_name == "VWMA":
                    vwma_context = (
                        vwma_context_by_display_key.get(
                            display_key,
                            {}
                        )
                    )

                    numeric_context_keys = {
                        "price_distance_atr": (
                            "vwma_price_distance_atr"
                        ),
                        "vwma_sma_spread_abs": (
                            "vwma_sma_spread_abs"
                        ),
                        "vwma_sma_spread_atr": (
                            "vwma_sma_spread_atr"
                        ),
                        "vwma_sma_spread_pct": (
                            "vwma_sma_spread_pct"
                        ),
                        "volume_ratio": (
                            "vwma_volume_ratio"
                        ),
                        "volume_percentile_120": (
                            "volume_percentile_120"
                        ),
                    }

                    for (
                        source_key,
                        extras_key,
                    ) in numeric_context_keys.items():
                        series = vwma_context.get(
                            source_key
                        )

                        if (
                            isinstance(series, pd.Series)
                            and dt in series.index
                        ):
                            raw_context_value = (
                                series.loc[dt]
                            )

                            if not pd.isna(
                                raw_context_value
                            ):
                                extras[
                                    extras_key
                                ] = float(
                                    raw_context_value
                                )

                    text_context_keys = {
                        "spread_direction": (
                            "vwma_sma_spread_direction"
                        ),
                        "vwma_direction": (
                            "vwma_direction"
                        ),
                        "sma_direction": (
                            "sma_direction"
                        ),
                        "volume_extreme_event": (
                            "vwma_volume_extreme_event"
                        ),
                    }

                    for (
                        source_key,
                        extras_key,
                    ) in text_context_keys.items():
                        series = vwma_context.get(
                            source_key
                        )

                        if (
                            isinstance(series, pd.Series)
                            and dt in series.index
                        ):
                            raw_context_value = (
                                series.loc[dt]
                            )

                            if not pd.isna(
                                raw_context_value
                            ):
                                extras[
                                    extras_key
                                ] = str(
                                    raw_context_value
                                )

                    try:
                        extras["vwma_volume_avg_period"] = int(
                            param_key
                        )
                    except (TypeError, ValueError):
                        pass

                # HMA context-only transport.
                #
                # All HMA numeric context and designated turning-context
                # labels were derived above from full chronological history.
                # Downstream adapter/UI code owns formatting only and must
                # not recalculate these values or reinterpret score truth.
                if eng_name == "HMA":
                    hma_context = (
                        hma_context_by_display_key.get(
                            display_key,
                            {}
                        )
                    )

                    numeric_context_keys = {
                        "price_distance_atr": (
                            "hma_price_distance_atr"
                        ),
                        "slope_pct_per_bar": (
                            "hma_slope_pct_per_bar"
                        ),
                    }

                    for (
                        source_key,
                        extras_key,
                    ) in numeric_context_keys.items():
                        series = hma_context.get(
                            source_key
                        )

                        if (
                            isinstance(series, pd.Series)
                            and dt in series.index
                        ):
                            raw_context_value = (
                                series.loc[dt]
                            )

                            if not pd.isna(
                                raw_context_value
                            ):
                                extras[
                                    extras_key
                                ] = float(
                                    raw_context_value
                                )

                    text_context_keys = {
                        "turn": "hma_turn",
                        "trend_context": (
                            "hma_trend_context"
                        ),
                        "turn_context": (
                            "hma_turn_context"
                        ),
                    }

                    for (
                        source_key,
                        extras_key,
                    ) in text_context_keys.items():
                        series = hma_context.get(
                            source_key
                        )

                        if (
                            isinstance(series, pd.Series)
                            and dt in series.index
                        ):
                            raw_context_value = (
                                series.loc[dt]
                            )

                            if not pd.isna(
                                raw_context_value
                            ):
                                extras[
                                    extras_key
                                ] = str(
                                    raw_context_value
                                )

                # MACD-specific payload enrichment:
                # keep histogram as the row value, but expose line/signal for hover.
                if eng_name == "MACD" and dt in df_ind.index:
                    line_col = f"{display_key}_line"
                    signal_col = f"{display_key}_signal"
                    hist_col = f"{display_key}_hist"

                    if line_col in df_ind.columns:
                        raw_line = df_ind.loc[dt, line_col]
                        if not pd.isna(raw_line):
                            try:
                                extras["macd_line"] = float(raw_line)
                            except (TypeError, ValueError):
                                pass

                    if signal_col in df_ind.columns:
                        raw_signal = df_ind.loc[dt, signal_col]
                        if not pd.isna(raw_signal):
                            try:
                                extras["macd_signal"] = float(raw_signal)
                            except (TypeError, ValueError):
                                pass

                    # Preserve full-history predecessor observations before
                    # reducing evidence to the visible heatmap dates.
                    # These are display-only facts, not classification inputs.
                    history_pos = df_ind.index.get_loc(dt)

                    if isinstance(history_pos, (int, np.integer)):
                        history_fields = {
                            "macd_line": line_col,
                            "macd_signal": signal_col,
                            "macd_hist": hist_col,
                        }

                        for lag, prefix in (
                            (1, "macd_prior"),
                            (2, "macd_prior2"),
                        ):
                            prior_pos = history_pos - lag
                            if prior_pos < 0:
                                continue

                            prior_date = df_ind.index[prior_pos]
                            extras[f"{prefix}_date"] = (
                                prior_date.strftime("%Y-%m-%d")
                                if hasattr(prior_date, "strftime")
                                else str(prior_date)
                            )

                            for suffix, col_name in history_fields.items():
                                if col_name not in df_ind.columns:
                                    continue

                                prior_raw = df_ind.iloc[prior_pos][col_name]
                                if not pd.isna(prior_raw):
                                    try:
                                        prior_numeric = float(prior_raw)
                                        if np.isfinite(prior_numeric):
                                            extras[f"{prefix}_{suffix}"] = (
                                                prior_numeric
                                            )
                                    except (TypeError, ValueError):
                                        pass

                if value is not None:
                    hover = f"{display_key} = {value:.2f}, score={score_int} ({label})"
                else:
                    hover = f"{display_key}, score={score_int} ({label})"


                # If extras exist, append them (still readable, no UI changes required)
                if extras:
                    extras_parts = []

                    for k, v in extras.items():
                        # Keep typed internal evidence out of the legacy raw
                        # hover until its approved interpretation is assembled.
                        if k.startswith(("cmf_", "adx_visual_", "mfi_", "willr_")):
                            continue
                        if isinstance(v, (int, float, np.number)):
                            extras_parts.append(
                                f"{k}={float(v):.2f}"
                            )
                        else:
                            extras_parts.append(
                                f"{k}={v}"
                            )

                    if extras_parts:
                        extras_str = ", ".join(extras_parts)
                        hover = f"{hover} | {extras_str}"

                cell = {
                    "score": score_int,
                    "signal": label,
                    "value": value,
                    "hover": hover,
                }
                if extras:
                    cell["extras"] = extras

                row_cells[display_key] = cell

                # (DELETE) TEMP DEBUG — inspect emitted VWMA payload cell
                #if eng_name == "VWMA":
                #    print("VWMA ROW CELL DEBUG:", display_key, date_key, cell)

            if row_cells:
                data[date_key] = row_cells

        # Build + cache the MultiIndex score DataFrame for future Plotly heatmap use.
        # This does not change the returned payload.
        try:
            df_scores = self._build_optionc_scores_multiindex_df(
                scores=scores,
                optionc_meta=optionc_meta,
                last_dates=window_dates,
            )
            if not hasattr(self, "_rolling_df_cache"):
                self._rolling_df_cache = {}
            self._rolling_df_cache[(ticker, "short_term", "optionc_scores")] = df_scores
        except Exception as e:
            logger.warning(f"Rolling DF cache build failed for {ticker}: {e}")

        status = "ok" if data else "empty"

        return {
            "engine": "optionc_rulebook_v1",
            "status": status,
            "ticker": ticker,
            "dates": date_keys, #list(data.keys()),
            "short_term": {
                "indicators": indicators,
                "data": data,
            } if data else None,
            "intermediate_term": None,
            "long_term": None,
            "composite_scores": {
                "short_term": {
                    "momentum": None,
                    "trend": None,
                    "volatility": None,
                    "volume": None,
                    "overall": None,
                },
                "overall": None,
            },
            #"extras": {},
            "extras": {
                "price": {
                    "label": ticker,
                    "values": price_values,
                    "dates": date_keys,  # optional but useful for debugging; safe to include
                }
            },            
        }

    # Patch: MultiIndexDataFrame for Plotly 
    def _build_optionc_scores_multiindex_df(
        self,
        scores: Dict[str, Dict[str, pd.Series]],
        optionc_meta: List[Dict[str, str]],
        last_dates: pd.Index,
    ) -> pd.DataFrame:
        """
        Build a MultiIndex DataFrame of numeric scores for Option C.

        Output:
        index: last_dates
        columns: MultiIndex (engine_indicator, param_key)
        values: numeric score in [-2 .. 2]  
        """
        cols = []
        series_list = []

        for meta in optionc_meta:
            eng = meta["engine_indicator"]
            param = meta["param_key"]

            s = scores.get(eng, {}).get(param)
            if s is None:
                continue

            # align to our rolling window
            s2 = s.reindex(last_dates)

            cols.append((eng, param))
            series_list.append(s2)

        if not series_list:
            return pd.DataFrame(index=last_dates)

        df = pd.concat(series_list, axis=1)
        df.columns = pd.MultiIndex.from_tuples(cols, names=["indicator", "params"])
        return df


    def calculate_technical_indicators(self, ticker: str, save_to_db: bool = False) -> Optional[Dict]:
        """
        Calculate all technical indicators for a given ticker
        
        Args:
            ticker: Stock ticker symbol
            save_to_db: Whether to save calculated indicators to database
            
        Returns:
            Dictionary with technical indicators and signals or None if calculation failed
        """
        logger.info(f"🎯 Calculating technical indicators for {ticker}")


        # Optional parallel path: use new Option-C TA engine when enabled. (12/8/25; GPT+)
        if TI_TILES_USE_RULE_ENGINE:     #if TA_RULES_ENGINE:
            return self._calculate_technical_indicators_optionc(
                ticker=ticker,
                save_to_db=save_to_db,
            )
                
        try:
            # Import pandas-ta-classic
            import pandas_ta_classic as ta
        except ImportError:
            logger.error("pandas-ta-classic not available")
            return None
        
        # Get sufficient OHLCV data (200 periods for 200-day moving averages)
        df = self._get_sufficient_ohlcv_data(ticker, periods_needed=200, save_to_db=save_to_db)
        
        if df is None or len(df) < 50:  # Minimum 50 periods for basic calculations
            logger.error(f"❌ Insufficient data for {ticker}: {len(df) if df is not None else 0} records")
            return {
                'ticker': ticker,
                'error': True,
                'error_message': 'Insufficient OHLCV data for technical analysis',
                'data_source': 'error'
            }
        
        try:
            # Calculate technical indicators using pandas-ta-classic
            indicators = {}
            
            # Get the most recent values (latest trading day)
            latest = df.iloc[-1]
            latest_date = df.index[-1].date()
            
            # 1. RSI (14-period)
            rsi_values = ta.rsi(df['Close'], length=14)
            if not rsi_values.empty:
                latest_rsi = rsi_values.iloc[-1]
                indicators['rsi_14'] = latest_rsi
                indicators['rsi_signal'] = self._generate_rsi_signal(latest_rsi)
            
            # 2. MACD (12,26,9)
            macd_data = ta.macd(df['Close'], fast=12, slow=26, signal=9)
            if not macd_data.empty:
                indicators['macd_value'] = macd_data['MACD_12_26_9'].iloc[-1]
                indicators['macd_signal'] = macd_data['MACDs_12_26_9'].iloc[-1]
                indicators['macd_histogram'] = macd_data['MACDh_12_26_9'].iloc[-1]
                
                # Extract histogram as list for magnitude-filtered signal generation
                histogram_list = macd_data['MACDh_12_26_9'].tolist()
                
                indicators['macd_signal_interpretation'] = self._generate_macd_signal(
                    macd_value=indicators['macd_value'],
                    signal_value=indicators['macd_signal'],
                    fast=12,
                    slow=26,
                    signal_period=9,
                    histogram_data=histogram_list
                )
            
            # 3. Elder Ray Index (Bull/Bear Power)
            eri_data = ta.eri(df['High'], df['Low'], df['Close'], length=13)
            if not eri_data.empty:
                indicators['bull_power'] = eri_data['BULLP_13'].iloc[-1]
                indicators['bear_power'] = eri_data['BEARP_13'].iloc[-1]
                indicators['elder_ray_signal'] = self._generate_elder_ray_signal(
                    indicators['bull_power'], indicators['bear_power']
                )
            
            # 4. ADX (14-period)
            adx_data = ta.adx(df['High'], df['Low'], df['Close'], length=14)
            if not adx_data.empty:
                indicators['adx_value'] = adx_data['ADX_14'].iloc[-1]
                indicators['plus_di'] = adx_data['DMP_14'].iloc[-1]
                indicators['minus_di'] = adx_data['DMN_14'].iloc[-1]
                indicators['adx_signal'] = self._generate_adx_signal(
                    indicators['adx_value'], indicators['plus_di'], indicators['minus_di']
                )
            
            # 5. Stochastic (14,3,3)
            stoch_data = ta.stoch(df['High'], df['Low'], df['Close'], k=14, d=3, smooth_k=3)
            if not stoch_data.empty:
                indicators['stoch_k'] = stoch_data['STOCHk_14_3_3'].iloc[-1]
                indicators['stoch_d'] = stoch_data['STOCHd_14_3_3'].iloc[-1]
                indicators['stoch_signal'] = self._generate_stochastic_signal(
                    indicators['stoch_k'], indicators['stoch_d']
                )
            
            # 6. Key Moving Averages
            ma_periods = [20, 50, 200]
            for period in ma_periods:
                if len(df) >= period:
                    # Simple Moving Average
                    sma_values = ta.sma(df['Close'], length=period)
                    if not sma_values.empty:
                        indicators[f'sma_{period}'] = sma_values.iloc[-1]
                        indicators[f'sma_{period}_signal'] = self._generate_ma_signal(
                            latest['Close'], sma_values.iloc[-1]
                        )
                    
                    # Exponential Moving Average
                    ema_values = ta.ema(df['Close'], length=period)
                    if not ema_values.empty:
                        indicators[f'ema_{period}'] = ema_values.iloc[-1]
                        indicators[f'ema_{period}_signal'] = self._generate_ma_signal(
                            latest['Close'], ema_values.iloc[-1]
                        )
            
            # 7. ATR (Average True Range) for volatility
            atr_values = ta.atr(df['High'], df['Low'], df['Close'], length=14)
            if not atr_values.empty:
                indicators['atr_14'] = atr_values.iloc[-1]
            
            # 8. Williams %R (14-period)
            williams_r_values = ta.willr(df['High'], df['Low'], df['Close'], length=14)
            if not williams_r_values.empty:
                indicators['williams_r'] = williams_r_values.iloc[-1]
                indicators['williams_r_signal'] = self._generate_williams_r_signal(indicators['williams_r'])
            
            # 9. CCI (Commodity Channel Index, 14-period)
            cci_values = ta.cci(df['High'], df['Low'], df['Close'], length=14)
            if not cci_values.empty:
                indicators['cci_14'] = cci_values.iloc[-1]
                indicators['cci_signal'] = self._generate_cci_signal(indicators['cci_14'])
            
            # 10. Ultimate Oscillator
            uo_values = ta.uo(df['High'], df['Low'], df['Close'])
            if not uo_values.empty:
                indicators['ultimate_osc'] = uo_values.iloc[-1]
                indicators['ultimate_osc_signal'] = self._generate_ultimate_osc_signal(indicators['ultimate_osc'])
            
            # 11. ROC (Rate of Change, 12-period)
            roc_values = ta.roc(df['Close'], length=12)
            if not roc_values.empty:
                indicators['roc_12'] = roc_values.iloc[-1]
                indicators['roc_signal'] = self._generate_roc_signal(indicators['roc_12'])
            
            # Add metadata
            indicators.update({
                'ticker': ticker,
                'calculation_date': latest_date.strftime('%Y-%m-%d'),
                'current_price': latest['Close'],
                'data_source': 'database+yfinance',
                'periods_analyzed': len(df),
                'error': False
            })
            
            logger.info(f"✅ Technical indicators calculated for {ticker}: {len([k for k in indicators.keys() if not k.startswith('_')])} indicators")
            
            return indicators
            
        except Exception as e:
            logger.error(f"Error calculating technical indicators for {ticker}: {e}")
            return {
                'ticker': ticker,
                'error': True,
                'error_message': str(e),
                'data_source': 'error'
            }
    
    def _generate_rsi_signal(self, rsi_value: float) -> Dict:
        """Generate RSI signal using corrected logic (35-70 neutral zone)"""
        if rsi_value >= 80:
            return {'signal': 'Strong Sell', 'strength': 'Strong', 'description': 'Extremely overbought'}
        elif rsi_value >= 70:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Overbought, potential selling opportunity'}
        elif rsi_value >= 35:
            return {'signal': 'Neutral', 'strength': 'Weak', 'description': 'Within neutral range'}
        elif rsi_value >= 20:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Oversold, potential buying opportunity'}
        else:
            return {'signal': 'Strong Buy', 'strength': 'Strong', 'description': 'Extremely oversold'}
    
    def _generate_ma_signal(self, current_price: float, ma_value: float) -> Dict:
        """Generate moving average signal using corrected logic (±0.025% neutral zone)"""
        percentage_diff = ((current_price - ma_value) / ma_value) * 100
        
        if percentage_diff >= 0.025:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': f'Price {percentage_diff:+.3f}% above MA'}
        elif percentage_diff <= -0.025:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': f'Price {percentage_diff:+.3f}% below MA'}
        else:
            return {'signal': 'Neutral', 'strength': 'Weak', 'description': f'Price {percentage_diff:+.3f}% near MA'}
    
    def _generate_adx_signal(self, adx_value: float, plus_di: float, minus_di: float) -> Dict:
        """Generate ADX signal using corrected logic (-DI > +DI for sell)"""
        # Trend strength classification
        if adx_value < 25:
            trend_strength = "Weak"
        elif adx_value < 50:
            trend_strength = "Strong"
        else:
            trend_strength = "Very Strong"
        
        # Directional bias (CORRECTED: -DI > +DI for sell)
        if minus_di > plus_di:
            direction = "Sell"
            description = f"{trend_strength} downtrend (-DI > +DI)"
        elif plus_di > minus_di:
            direction = "Buy"
            description = f"{trend_strength} uptrend (+DI > -DI)"
        else:
            direction = "Neutral"
            description = f"{trend_strength} sideways (DI equal)"
        
        # Override for weak trends
        if adx_value < 25:
            direction = "Neutral"
            description = "Weak trend, no clear direction"
            strength = "Weak"
        else:
            strength = "Strong" if adx_value >= 50 else "Moderate"
        
        return {'signal': direction, 'strength': strength, 'description': description}
    
    def _generate_macd_signal(self, macd_value: float, signal_value: float, histogram: float = None, 
                              fast: int = 12, slow: int = 26, signal_period: int = 9,
                              histogram_data: list = None) -> Dict:
        """
        Generate MACD signal interpretation with magnitude filtering.
        
        Uses volatility-normalized magnitude filtering to reduce false signals.
        Only generates buy/sell signals if the histogram magnitude exceeds the threshold.
        
        Args:
            macd_value: Current MACD value
            signal_value: Current signal line value
            histogram: Current MACD histogram (optional for legacy compatibility)
            fast: Fast EMA period (for threshold lookup)
            slow: Slow EMA period (for threshold lookup)
            signal_period: Signal line period (for threshold lookup)
            histogram_data: List of recent histogram values for std calculation (optional)
        
        Returns:
            Dict with 'signal', 'strength', and 'description' keys
        """
        from src.config.signal_thresholds import get_macd_thresholds_by_parameters
        
        # Get thresholds for this MACD parameter set
        thresholds = get_macd_thresholds_by_parameters(fast, slow, signal_period)
        
        if thresholds is None:
            # Fallback for unknown parameter combinations
            logger.warning(f"⚠️ No thresholds found for MACD({fast},{slow},{signal_period}), using simple crossover")
            if macd_value > signal_value:
                return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'MACD above signal line (no magnitude filter available)'}
            elif macd_value < signal_value:
                return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'MACD below signal line (no magnitude filter available)'}
            else:
                return {'signal': 'Neutral', 'strength': 'Weak', 'description': 'MACD at signal line'}
        
        magnitude_multiplier = thresholds.get('magnitude_multiplier', 0.5)
        std_lookback = thresholds.get('histogram_std_lookback', 20)
        
        # Calculate histogram magnitude threshold
        histogram_magnitude = abs(macd_value - signal_value)
        
        if histogram_data is not None and len(histogram_data) >= std_lookback:
            # Use provided histogram data to calculate std
            import numpy as np
            histogram_std = np.std(histogram_data[-std_lookback:])
            magnitude_threshold = magnitude_multiplier * histogram_std
        else:
            # Fallback: use simple magnitude if no histogram data provided
            # This preserves legacy behavior for backward compatibility
            magnitude_threshold = magnitude_multiplier * 0.01  # Small default threshold
            logger.debug(f"Using fallback magnitude threshold for MACD({fast},{slow},{signal_period})")
        
        # Generate signal based on crossover AND magnitude
        if macd_value > signal_value and histogram_magnitude >= magnitude_threshold:
            return {
                'signal': 'Buy',
                'strength': 'Strong' if histogram_magnitude >= magnitude_threshold * 1.5 else 'Moderate',
                'description': f'MACD above signal (magnitude: {histogram_magnitude:.6f})'
            }
        elif macd_value < signal_value and histogram_magnitude >= magnitude_threshold:
            return {
                'signal': 'Sell',
                'strength': 'Strong' if histogram_magnitude >= magnitude_threshold * 1.5 else 'Moderate',
                'description': f'MACD below signal (magnitude: {histogram_magnitude:.6f})'
            }
        else:
            return {
                'signal': 'Neutral',
                'strength': 'Weak',
                'description': f'MACD signal not strong enough (magnitude: {histogram_magnitude:.6f}, threshold: {magnitude_threshold:.6f})'
            }
    
    def _generate_elder_ray_signal(self, bull_power: float, bear_power: float) -> Dict:
        """Generate Elder Ray Index signal interpretation"""
        if bull_power > 0 and bear_power > 0:
            return {'signal': 'Strong Buy', 'strength': 'Strong', 'description': 'Both Bull and Bear power positive'}
        elif bull_power > 0:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Bull power positive'}
        elif bear_power < 0:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Bear power negative'}
        elif bull_power < 0 and bear_power < 0:
            return {'signal': 'Strong Sell', 'strength': 'Strong', 'description': 'Both Bull and Bear power negative'}
        else:
            return {'signal': 'Neutral', 'strength': 'Weak', 'description': 'Mixed Elder Ray signals'}
    
    def _generate_stochastic_signal(self, stoch_k: float, stoch_d: float) -> Dict:
        """Generate Stochastic signal interpretation"""
        if stoch_k >= 80 and stoch_d >= 80:
            return {'signal': 'Sell', 'strength': 'Strong', 'description': 'Stochastic overbought'}
        elif stoch_k <= 20 and stoch_d <= 20:
            return {'signal': 'Buy', 'strength': 'Strong', 'description': 'Stochastic oversold'}
        elif stoch_k > stoch_d:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': '%K above %D'}
        elif stoch_k < stoch_d:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': '%K below %D'}
        else:
            return {'signal': 'Neutral', 'strength': 'Weak', 'description': 'Stochastic neutral'}
    
    def _generate_williams_r_signal(self, williams_r_value: float) -> Dict:
        """Generate Williams %R signal using corrected logic"""
        if williams_r_value > -20:
            return {'signal': 'Sell', 'strength': 'Strong', 'description': 'Overbought territory above -20'}
        elif williams_r_value < -80:
            return {'signal': 'Buy', 'strength': 'Strong', 'description': 'Oversold territory below -80'}
        elif williams_r_value > -50:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Bearish bias above -50'}
        else:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Bullish bias below -50'}
    
    def _generate_cci_signal(self, cci_value: float) -> Dict:
        """Generate CCI signal using corrected logic"""
        if cci_value > 100:
            return {'signal': 'Buy', 'strength': 'Strong', 'description': 'Strong upward deviation, bullish bias'}
        elif cci_value < -100:
            return {'signal': 'Sell', 'strength': 'Strong', 'description': 'Strong downward deviation, bearish bias'}
        elif cci_value > 0:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Above zero, bullish bias'}
        else:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Below zero, bearish bias'}
    
    def _generate_ultimate_osc_signal(self, uo_value: float) -> Dict:
        """Generate Ultimate Oscillator signal using corrected logic"""
        if uo_value > 70:
            return {'signal': 'Sell', 'strength': 'Strong', 'description': 'Overbought, potential sell signal'}
        elif uo_value < 30:
            return {'signal': 'Buy', 'strength': 'Strong', 'description': 'Oversold, potential buy signal'}
        elif uo_value > 50:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Above midpoint, bullish bias'}
        else:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Below midpoint, bearish bias'}
    
    def _generate_roc_signal(self, roc_value: float) -> Dict:
        """Generate ROC signal using corrected logic"""
        if roc_value > 5:
            return {'signal': 'Strong Buy', 'strength': 'Strong', 'description': 'Strong positive momentum'}
        elif roc_value > 0:
            return {'signal': 'Buy', 'strength': 'Moderate', 'description': 'Price increasing, bullish momentum'}
        elif roc_value < -5:
            return {'signal': 'Strong Sell', 'strength': 'Strong', 'description': 'Strong negative momentum'}
        elif roc_value < 0:
            return {'signal': 'Sell', 'strength': 'Moderate', 'description': 'Price decreasing, bearish momentum'}
        else:
            return {'signal': 'Neutral', 'strength': 'Weak', 'description': 'No significant momentum'}
    
    
    def _get_price_extremes_from_db(self, ticker: str, period: str) -> Optional[Dict]:
        """Get cached price extremes from database with staleness check"""
        try:
            from .performance import get_last_completed_trading_day
            
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            query = f"""
            SELECT high_price, low_price, high_date, low_date,
                   level_minus_5pct, level_minus_10pct, level_minus_15pct,
                   level_minus_20pct, level_minus_33pct, updated_at
            FROM {self.extremes_table}
            WHERE ticker = ? AND period = ?
            """
            
            cursor.execute(query, (ticker, period))
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return None
            
            # Check staleness
            updated_at = datetime.strptime(result[9], '%Y-%m-%d %H:%M:%S').date()
            last_complete_day = get_last_completed_trading_day()

            # Normalize to date for a safe comparison (get_last_completed_trading_day may return datetime)
            if isinstance(last_complete_day, datetime):
                last_complete_day = last_complete_day.date()
            elif isinstance(last_complete_day, pd.Timestamp):
                last_complete_day = last_complete_day.date()

            if updated_at < last_complete_day:
                logger.info(f"Cached {period} extremes for {ticker} are stale (updated: {updated_at})")
                return None
            
            return {
                'high_price': result[0],
                'low_price': result[1],
                'high_date': result[2],
                'low_date': result[3],
                'level_minus_5pct': result[4],
                'level_minus_10pct': result[5],
                'level_minus_15pct': result[6],
                'level_minus_20pct': result[7],
                'level_minus_33pct': result[8],
                'updated_at': result[9]
            }
            
        except Exception as e:
            logger.error(f"Error getting price extremes from DB for {ticker} {period}: {e}")
            return None
    
    def _calculate_price_extremes(self, ticker: str, period: str, start_date: datetime.date, 
                                   close_based: bool = True, save_to_db: bool = True,) -> Optional[Dict]:
        """Calculate high/low extremes for a period"""
        try:
            # Fetch OHLCV data
            ohlcv_data = self._get_sufficient_ohlcv_data(ticker, periods_needed=200, save_to_db=save_to_db)
            if ohlcv_data is None or ohlcv_data.empty:
                return None
            
            # Filter data from start_date to present
            ohlcv_data.index = pd.to_datetime(ohlcv_data.index)

            # Align tz-awareness between index and bound
            idx = ohlcv_data.index
            start_ts = pd.Timestamp(start_date)

            # Align tz-awareness between index and bound (yfinance often returns tz-aware index)
            if getattr(idx, "tz", None) is not None:
                if start_ts.tzinfo is None:
                    start_ts = start_ts.tz_localize(idx.tz)
                else:
                    start_ts = start_ts.tz_convert(idx.tz)
            else:
                # Index is tz-naive; ensure bound is tz-naive
                if start_ts.tzinfo is not None:
                    start_ts = start_ts.tz_convert(None).tz_localize(None)

            period_data = ohlcv_data[idx >= start_ts].copy()

            if period_data.empty:
                logger.warning(f"No data available for {ticker} from {start_date}")
                return None
            
            # Calculate high/low based on close_based flag
            if close_based:
                high_price = period_data['Close'].max()
                low_price = period_data['Close'].min()
                high_date = period_data['Close'].idxmax().date()
                low_date = period_data['Close'].idxmin().date()
            else:
                high_price = period_data['High'].max()
                low_price = period_data['Low'].min()
                high_date = period_data['High'].idxmax().date()
                low_date = period_data['Low'].idxmin().date()
            
            # Calculate breakdown levels
            breakdown_levels = {
                'level_minus_5pct': high_price * 0.95,
                'level_minus_10pct': high_price * 0.90,
                'level_minus_15pct': high_price * 0.85,
                'level_minus_20pct': high_price * 0.80,
                'level_minus_33pct': high_price * 0.67
            }
            
            return {
                'high_price': high_price,
                'low_price': low_price,
                'high_date': high_date.strftime('%Y-%m-%d'),
                'low_date': low_date.strftime('%Y-%m-%d'),
                **breakdown_levels
            }
            
        except Exception as e:
            logger.error(f"Error calculating price extremes for {ticker} {period}: {e}")
            return None
    
    def _save_price_extremes_to_db(self, ticker: str, period: str, extremes_data: Dict) -> bool:
        """Save price extremes to database"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            query = f"""
            INSERT OR REPLACE INTO {self.extremes_table}
            (ticker, period, high_price, low_price, high_date, low_date,
             level_minus_5pct, level_minus_10pct, level_minus_15pct,
             level_minus_20pct, level_minus_33pct, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """
            
            cursor.execute(query, (
                ticker,
                period,
                extremes_data['high_price'],
                extremes_data['low_price'],
                extremes_data['high_date'],
                extremes_data['low_date'],
                extremes_data['level_minus_5pct'],
                extremes_data['level_minus_10pct'],
                extremes_data['level_minus_15pct'],
                extremes_data['level_minus_20pct'],
                extremes_data['level_minus_33pct']
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ Price extremes saved for {ticker} {period}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving price extremes for {ticker} {period}: {e}")
            return False
    
    def calculate_52_week_analysis(self, ticker: str, user_52w_high: Optional[float] = None, save_to_db: bool = True) -> Dict:
        """
        Calculate 52-week high/low analysis with 6 periods
        
        Args:
            ticker: Stock ticker symbol
            user_52w_high: Optional user-inputted intraday high for '52w' period
        
        Returns:
            Dict with all 6 periods and their breakdown levels
        """
        try:
            from .performance import get_trading_day_target, get_last_completed_trading_day
            
            last_complete_day = get_last_completed_trading_day()
            
            # Define all 6 periods with their start dates
            periods_config = {
                '52w_close': ('1y', True),   # Close-based calculation (use '1y' not '52w')
                '6m': ('6m', True),
                '3m': ('3m', True),
                '1m': ('1m', True),
                'ytd': ('ytd', True)
            }
            
            results = {}
            
            # Calculate all close-based periods first
            for period, (period_key, close_based) in periods_config.items():
                # Check cache first
                cached = self._get_price_extremes_from_db(ticker, period)
                if cached:
                    results[period] = cached
                    continue
                
                # Calculate if not cached or stale
                start_date = get_trading_day_target(period_key)
                extremes = self._calculate_price_extremes(ticker, period, start_date, close_based=True, save_to_db=save_to_db)
                
                if extremes:
                    self._save_price_extremes_to_db(ticker, period, extremes)
                    results[period] = extremes
            
            # Handle '52w' period with user override logic
            # First calculate intraday-based 52w high
            start_date_52w = get_trading_day_target('1y')  # Use '1y' for 52-week period
            intraday_extremes = self._calculate_price_extremes(ticker, '52w', start_date_52w, close_based=False, save_to_db=save_to_db)
            
            if intraday_extremes:
                intraday_high = intraday_extremes['high_price']
                
                # Get close-based high for validation (if available)
                close_based_high = results.get('52w_close', {}).get('high_price', 0)
                
                # Validation: user input must exceed close-based high
                if user_52w_high and close_based_high:
                    if user_52w_high <= close_based_high:
                        return {
                            'error': True,
                            'message': f'Custom high (${user_52w_high:.2f}) must exceed 52W closing high (${close_based_high:.2f})'
                        }
                    final_52w_high = max(intraday_high, user_52w_high)
                else:
                    # No validation if no user input or no 52w_close available
                    final_52w_high = max(intraday_high, user_52w_high) if user_52w_high else intraday_high
                
                # Use intraday low for consistency
                final_extremes = {
                    'high_price': final_52w_high,
                    'low_price': intraday_extremes['low_price'],
                    'high_date': intraday_extremes['high_date'],
                    'low_date': intraday_extremes['low_date'],
                    'level_minus_5pct': final_52w_high * 0.95,
                    'level_minus_10pct': final_52w_high * 0.90,
                    'level_minus_15pct': final_52w_high * 0.85,
                    'level_minus_20pct': final_52w_high * 0.80,
                    'level_minus_33pct': final_52w_high * 0.67
                }
                
                self._save_price_extremes_to_db(ticker, '52w', final_extremes)
                results['52w'] = final_extremes
            
            return {'success': True, 'periods': results}
            
        except Exception as e:
            logger.error(f"Error calculating 52-week analysis for {ticker}: {e}")
            return {'success': False, 'error': str(e)}
    
    def calculate_comprehensive_analysis(self, ticker: str, save_to_db: bool = True, rolling_days: int = 10,) -> Dict:
        """
        Calculate comprehensive technical analysis for Dashboard 1
        
        This is the main method called by the UI. It orchestrates all component
        calculations and returns a properly structured dictionary for display.
        
        Args:
            ticker: Stock ticker symbol
            save_to_db: Whether to save calculated data to database
            
        Returns:
            Dictionary with comprehensive analysis data structured for UI:
            {
                'ticker': str,
                'error': bool,
                'timestamp': str,
                'moving_averages': dict,      # Phase 2 implementation
                'technical_indicators': dict,  # Reformatted from calculate_technical_indicators()
                'price_extremes': dict,        # Phase 3 implementation
                'pivot_points': dict,          # Phase 4 implementation
                'rolling_signals': dict        # Phase 5 implementation (future)
            }
        """
        logger.info(f"🎯 Starting comprehensive technical analysis for {ticker}")
        
        try:
            # Get basic technical indicators (existing method)
            tech_indicators = self.calculate_technical_indicators(ticker, save_to_db=save_to_db)
            
            if tech_indicators.get('error'):
                # Return error structure matching UI expectations
                return {
                    'ticker': ticker,
                    'error': True,
                    'message': tech_indicators.get('error_message', 'Technical indicator calculation failed'),
                    'timestamp': datetime.now().isoformat()
                }
            
            rolling_signals: Dict[str, Any] = {
                "status": "not_implemented",
                "message": "Rolling signal heatmap - Phase 5 (future)",
            }

            try:
                # Phase III: Rolling heatmap inputs are UI-only and must never be persisted.
                rolling_signals = self.build_rolling_heatmap_signals(
                    ticker=ticker,
                    window_days=int(rolling_days),
                    anchor_mode="asof",
                    anchor_date=None,
                    cache_enabled=False,
                )
            except Exception as e:
                logger.error(f"Error building rolling signals for {ticker}: {e}")
                rolling_signals = {"status": "error", "message": str(e)}
                            
            # Prepare comprehensive analysis structure
            analysis_data = {
                'ticker': ticker,
                'error': False,
                'timestamp': datetime.now().isoformat(),
                'current_price': tech_indicators.get('current_price'),
                'calculation_date': tech_indicators.get('calculation_date'),
                
                # Phase 2: Moving Averages
                'moving_averages': self._calculate_moving_averages(ticker, save_to_db=save_to_db),
                
                # Reformat technical indicators for UI consumption
                'technical_indicators': self._format_technical_indicators(tech_indicators),
                
                # Phase 3: 52-Week High Analysis    
                'price_extremes': self.calculate_52_week_analysis(ticker, save_to_db=save_to_db),           
                                                
                # Phase 4: Pivot Points (placeholder for now)
                'pivot_points': self.calculate_pivot_points(
                    ticker=ticker,
                    target_date=None,
                    save_to_db=save_to_db,
                    ),

                # Phase 5: Rolling Signals 
                'rolling_signals': rolling_signals
            }
            
            logger.info(f"✅ Comprehensive analysis complete for {ticker}")
            return analysis_data
            
        except Exception as e:
            logger.error(f"❌ Error in comprehensive analysis for {ticker}: {e}")
            return {
                'ticker': ticker,
                'error': True,
                'message': f'Comprehensive analysis failed: {str(e)}',
                'timestamp': datetime.now().isoformat()
            }
    
    def build_rolling_heatmap_signals(
        self,
        *,
        ticker: str,
        window_days: int,
        anchor_mode: str = "asof",
        anchor_date: Any | None = None,
        cache_enabled: bool = False,
        base_buffer_days: int | None = None,
    ) -> Dict[str, Any]:
        """
        Phase III UI-only rolling heatmap builder.
        - Never persists (save_to_db=False).
        - Optional in-session cache (per ticker) to support fast browsing.
        """

        window_days = int(window_days)
        buffer_days = int(base_buffer_days) if base_buffer_days is not None else max(3 * window_days, 120)

        # Initialize cache container on-demand (session-only, in-memory)
        if not hasattr(self, "_rh_session_cache"):
            self._rh_session_cache = {}

        cache_key = ticker.upper().strip()

        df_ind = None
        scores = None

        if cache_enabled:
            cached = self._rh_session_cache.get(cache_key) or {}
            df_ind = cached.get("df_ind")
            scores = cached.get("scores")

        # Compute if cache miss (or cache disabled)
        if df_ind is None or scores is None:
            ohlcv_request = {
                "mode": "rolling_heatmap_scenario_b",
                "window_days": window_days,
                "anchor_mode": anchor_mode,
                "anchor_date": anchor_date,
                "historical_buffer_days": 435,
            }

            df_ind = self.calculate_optionc_indicators(
                ticker=ticker,
                save_to_db=False,
                ohlcv_request=ohlcv_request,
            )
            if df_ind is None or df_ind.empty:
                return {"status": "empty", "ticker": ticker, "dates": [], "short_term": None, "extras": {}}

            # The Rolling Signal Heatmap builds its payload from this df_ind.
            # Populate canonical UO staged-reversal context on this exact
            # dataframe before _build_optionc_rolling_signals() transports it.
            optionc_meta = self._get_optionc_meta()
            self._build_uo_semantic_context(
                df_ind=df_ind,
                optionc_meta=optionc_meta,
            )

            scores = self.calculate_rule_engine_signals_optionc(
                ticker=ticker,
                feature_scope="heatmap",
                use_meta_coverage=True,
                save_to_db=False,  # UI-only: never persist
                ohlcv_request=ohlcv_request,
            )

            if cache_enabled:
                # Cache the full computed objects (they already include more history than buffer_days in practice)
                self._rh_session_cache[cache_key] = {"df_ind": df_ind, "scores": scores}

        # Build the payload for the requested window/anchor
        return self._build_optionc_rolling_signals(
            ticker=ticker,
            df_ind=df_ind,
            scores=scores,
            days=window_days,
            anchor_mode=anchor_mode,
            anchor_date=anchor_date,
        )

    def _format_technical_indicators(self, raw_indicators: Dict) -> Dict:
        """
        Reformat technical indicators from calculate_technical_indicators() for UI display
        
        Args:
            raw_indicators: Raw dictionary from calculate_technical_indicators()
            
        Returns:
            Formatted dictionary suitable for technical indicators table display
        """
        # Extract relevant indicators with their signals
        formatted = {
            'rsi_14': {
                'value': raw_indicators.get('rsi_14'),
                'signal': raw_indicators.get('rsi_signal', {})
            },
            'macd': {
                'value': raw_indicators.get('macd_value'),
                'signal_line': raw_indicators.get('macd_signal'),
                'histogram': raw_indicators.get('macd_histogram'),
                'signal': raw_indicators.get('macd_signal_interpretation', {})
            },
            'stochastic': {
                'k': raw_indicators.get('stoch_k'),
                'd': raw_indicators.get('stoch_d'),
                'signal': raw_indicators.get('stoch_signal', {})
            },
            'adx': {
                'value': raw_indicators.get('adx_value'),
                'plus_di': raw_indicators.get('plus_di'),
                'minus_di': raw_indicators.get('minus_di'),
                'signal': raw_indicators.get('adx_signal', {})
            },
            'elder_ray': {
                'bull_power': raw_indicators.get('bull_power'),
                'bear_power': raw_indicators.get('bear_power'),
                'signal': raw_indicators.get('elder_ray_signal', {})
            },
            'atr_14': {
                'value': raw_indicators.get('atr_14'),
                'signal': {'signal': 'N/A', 'description': 'Volatility measure only'}
            },
            'williams_r': {
                'value': raw_indicators.get('williams_r'),
                'signal': raw_indicators.get('williams_r_signal', {})
            },
            'cci_14': {
                'value': raw_indicators.get('cci_14'),
                'signal': raw_indicators.get('cci_signal', {})
            },
            'ultimate_osc': {
                'value': raw_indicators.get('ultimate_osc'),
                'signal': raw_indicators.get('ultimate_osc_signal', {})
            },
            'roc_12': {
                'value': raw_indicators.get('roc_12'),
                'signal': raw_indicators.get('roc_signal', {})
            }
        }
        
        return formatted
    
    def _calculate_moving_averages(self, ticker: str, save_to_db: bool = True) -> Dict:
        """
        Calculate comprehensive moving averages analysis.

        Display periods:
        - SMA: 5, 9, 10, 20, 21, 50, 100, 200, 250
        - EMA: 5, 9, 10, 20, 21, 50, 100, 200
        - Bidirectional percentages: MA/P0 and P0/MA
        - Signals: Buy/Sell/Neutral (±0.025% threshold)
        
        Args:
            ticker: Stock ticker symbol
            save_to_db: Whether to save data to database
            
        Returns:
            Dictionary with comprehensive moving averages data for 8x8 table
        """
        logger.info(f"📊 Calculating comprehensive moving averages for {ticker}")
        
        try:
            import pandas_ta_classic as ta
        except ImportError:
            logger.error("pandas-ta-classic not available")
            return {
                'error': True,
                'message': 'pandas-ta-classic library required for moving averages'
            }
        
        # SMA(250) requires at least 250 observations.
        df = self._get_sufficient_ohlcv_data(
            ticker,
            periods_needed=250,
            save_to_db=save_to_db,
        )

        if df is None or len(df) < 250:
            available_records = len(df) if df is not None else 0

            logger.error(
                f"Insufficient data for {ticker}: "
                f"{available_records} records"
            )

            return {
                'error': True,
                'message': (
                    "Insufficient data for moving averages: "
                    f"need 250 periods, have {available_records}"
                ),
            }
        
        try:
            # Current price - fetch through the existing
            # yfinance/session-cache path.
            current_price = (
                self.performance_calculator.get_current_price(ticker)
            )
            price_metadata = (
                self.performance_calculator
                .get_current_price_metadata(ticker)
            )

            current_date = pd.Timestamp(df.index[-1])

            if current_date.tzinfo is not None:
                current_date = current_date.tz_localize(None)

            # Fallback to the last available OHLCV close if the
            # current-price helper fails. This path has a reliable
            # effective date but no proven intraday market timestamp.
            if current_price is None:
                current_price = float(df['Close'].iloc[-1])
                price_metadata = {
                    'price_source': 'technical_ohlcv_last_close',
                    'effective_timestamp': None,
                    'effective_date': (
                        current_date.date().isoformat()
                    ),
                    'fetched_at': None,
                }

                logger.warning(
                    f"⚠️ Using last database close for {ticker}: "
                    f"${current_price:.2f}"
                )

            effective_date = (
                price_metadata.get('effective_date')
                or current_date.date().isoformat()
            )

            sma_periods = [
                5,
                9,
                10,
                20,
                21,
                50,
                100,
                200,
                250,
            ]
            ema_periods = [
                5,
                9,
                10,
                20,
                21,
                50,
                100,
                200,
            ]
            periods = list(
                dict.fromkeys(sma_periods + ema_periods)
            )

            ma_data = {
                'ticker': ticker,
                'current_price': current_price,

                # Existing fields retained for compatibility.
                'calculation_date': (
                    current_date.strftime('%Y-%m-%d')
                ),
                'timestamp': current_date.isoformat(),

                # Price-specific provenance for display.
                'price_source': price_metadata.get(
                    'price_source'
                ),
                'price_effective_date': effective_date,
                'price_effective_timestamp': (
                    price_metadata.get('effective_timestamp')
                ),
                'price_fetched_at': price_metadata.get(
                    'fetched_at'
                ),

                'error': False,
                'periods': {}
            }

            # Calculate only the MA types authorized for each period.
            for period in periods:
                if len(df) < period:
                    logger.warning(
                        f"Skipping MA{period} - insufficient data"
                    )
                    continue

                period_payload = {}

                if period in sma_periods:
                    sma_series = ta.sma(
                        df['Close'],
                        length=period,
                    )

                    if (
                        sma_series is not None
                        and not sma_series.empty
                        and pd.notna(sma_series.iloc[-1])
                    ):
                        sma_value = float(sma_series.iloc[-1])
                        sma_vs_price = (
                            (sma_value - current_price)
                            / current_price
                        ) * 100
                        price_vs_sma = (
                            (current_price - sma_value)
                            / sma_value
                        ) * 100

                        period_payload['sma'] = {
                            'value': sma_value,
                            'ma_vs_price': sma_vs_price,
                            'price_vs_ma': price_vs_sma,
                            'signal': self._generate_ma_signal(
                                current_price,
                                sma_value,
                            ),
                        }
                    else:
                        logger.warning(
                            f"Failed to calculate SMA({period})"
                        )

                if period in ema_periods:
                    ema_series = ta.ema(
                        df['Close'],
                        length=period,
                    )

                    if (
                        ema_series is not None
                        and not ema_series.empty
                        and pd.notna(ema_series.iloc[-1])
                    ):
                        ema_value = float(ema_series.iloc[-1])
                        ema_vs_price = (
                            (ema_value - current_price)
                            / current_price
                        ) * 100
                        price_vs_ema = (
                            (current_price - ema_value)
                            / ema_value
                        ) * 100

                        period_payload['ema'] = {
                            'value': ema_value,
                            'ma_vs_price': ema_vs_price,
                            'price_vs_ma': price_vs_ema,
                            'signal': self._generate_ma_signal(
                                current_price,
                                ema_value,
                            ),
                        }
                    else:
                        logger.warning(
                            f"Failed to calculate EMA({period})"
                        )

                if period_payload:
                    ma_data['periods'][f'MA{period}'] = (
                        period_payload
                    )
            
            logger.info(f"✅ Calculated moving averages for {len(ma_data['periods'])} periods")
            return ma_data
            
        except Exception as e:
            logger.error(f"Error calculating moving averages for {ticker}: {e}")
            return {
                'error': True,
                'message': f'Moving averages calculation failed: {str(e)}'
            }
    
    def calculate_technical_analysis_for_group(self, tickers: List[str], save_to_db: bool = True) -> List[Dict]:
        """
        Calculate technical analysis for a group of tickers
        
        Args:
            tickers: List of ticker symbols
            save_to_db: Whether to save calculated indicators to database
            
        Returns:
            List of dictionaries with technical analysis for each ticker
        """
        logger.info(f"🎯 Calculating technical analysis for {len(tickers)} tickers")
        results = []
        
        for i, ticker in enumerate(tickers, 1):
            logger.info(f"📊 Processing technical analysis for {ticker} ({i}/{len(tickers)})...")
            technical_data = self.calculate_technical_indicators(ticker, save_to_db=save_to_db)
            results.append(technical_data)
        
        # Log summary
        successful_count = len([r for r in results if not r.get('error', False)])
        error_count = len([r for r in results if r.get('error', False)])
        
        logger.info(f"📊 Technical analysis complete:")
        logger.info(f"   - Successful calculations: {successful_count} tickers")
        logger.info(f"   - Errors: {error_count} tickers")
        
        return results
    
    # ===== PIVOT POINTS ANALYSIS METHODS =====

    def _get_pivot_ohlc(self, ticker: str, target_date: date) -> Optional[Dict]:
        """
        Get High, Low, Close, Open for pivot calculations (database-first approach)

        Args:
            ticker: Stock ticker symbol
            target_date: Date to fetch OHLC data for

        Returns:
            Dict with OHLC values or None if data unavailable
        """
        # ---- Patch P2: normalize any accidental datetime/timestamp inputs
        if isinstance(target_date, datetime):
            target_date = target_date.date()
        elif isinstance(target_date, pd.Timestamp):
            target_date = target_date.date()

        try:
            # Try database first
            conn = self._get_database_connection()
            if conn:
                query = f"""
                SELECT Open, High, Low, Close
                FROM {self.daily_prices_table}
                WHERE Ticker = ? AND Date = ?
                """

                date_str = target_date.strftime('%Y-%m-%d')
                cursor = conn.cursor()
                cursor.execute(query, (ticker, date_str))
                result = cursor.fetchone()
                conn.close()

                if result:
                    logger.info(f"✅ Found OHLC data in database for {ticker} on {date_str}")
                    return {
                        'open': result[0],
                        'high': result[1],
                        'low': result[2],
                        'close': result[3],
                        'date': target_date
                    }

            # Fallback to yfinance if not in database
            logger.info(f"📡 Fetching OHLC from yfinance for {ticker} on {target_date}")

            # Get data with buffer to ensure we have the target date
            start_date = datetime.combine(target_date - timedelta(days=5), datetime.min.time())
            end_date = datetime.combine(target_date + timedelta(days=1), datetime.min.time())

            hist_data = self._fetch_ohlcv_data_from_yfinance(
                ticker,
                start_date,
                end_date,
                save_to_db=False
            )

            if hist_data is not None and not hist_data.empty:
                # Robust date match regardless of tz-awareness:
                # yfinance often returns a tz-aware index; comparing by .date avoids tz mismatch.
                idx_dates = pd.Index(hist_data.index.date)
                matches = hist_data.loc[idx_dates == target_date]

                if not matches.empty:
                    # If multiple rows match (unlikely with daily data), take the first
                    row = matches.iloc[0]
                    return {
                        'open': float(row['Open']),
                        'high': float(row['High']),
                        'low': float(row['Low']),
                        'close': float(row['Close']),
                        'date': target_date
                    }

            logger.warning(f"⚠️ No OHLC data found for {ticker} on {target_date}")
            return None

        except Exception as e:
            logger.error(f"Error fetching OHLC for {ticker} on {target_date}: {e}")
            return None

#    # ===== PIVOT POINTS ANALYSIS METHODS =====
#    
#    def _get_pivot_ohlc(self, ticker: str, target_date: date) -> Optional[Dict]:
#        """
#        Get High, Low, Close, Open for pivot calculations (database-first approach)
#        
#        Args:
#            ticker: Stock ticker symbol
#            target_date: Date to fetch OHLC data for
#            
#        Returns:
#            Dict with OHLC values or None if data unavailable
#        """
#        # ---- Patch P2: normalize any accidental datetime/timestamp inputs
#        if isinstance(target_date, datetime):
#            target_date = target_date.date()
#        elif isinstance(target_date, pd.Timestamp):
#            target_date = target_date.date()
#
#        try:
#            # Try database first
#            conn = self._get_database_connection()
#            if conn:
#                query = f"""
#                SELECT Open, High, Low, Close
#                FROM {self.daily_prices_table}
#                WHERE Ticker = ? AND Date = ?
#                """
#                
#                date_str = target_date.strftime('%Y-%m-%d')
#                cursor = conn.cursor()
#                cursor.execute(query, (ticker, date_str))
#                result = cursor.fetchone()
#                conn.close()
#                
#                if result:
#                    logger.info(f"✅ Found OHLC data in database for {ticker} on {date_str}")
#                    return {
#                        'open': result[0],
#                        'high': result[1],
#                        'low': result[2],
#                        'close': result[3],
#                        'date': target_date
#                    }
#            
#            # Fallback to yfinance if not in database
#            logger.info(f"📡 Fetching OHLC from yfinance for {ticker} on {target_date}")
#            
#            # Get data with buffer to ensure we have the target date
#            start_date = target_date - timedelta(days=5)
#            end_date = target_date + timedelta(days=1)
#            
#            hist_data = self._fetch_ohlcv_data_from_yfinance(ticker, start_date, end_date, save_to_db=False)
#            
#            if hist_data is not None and not hist_data.empty:
#                # Find the exact date
#                target_datetime = pd.Timestamp(target_date)
#                if target_datetime in hist_data.index:
#                    row = hist_data.loc[target_datetime]
#                    return {
#                        'open': row['Open'],
#                        'high': row['High'],
#                        'low': row['Low'],
#                        'close': row['Close'],
#                        'date': target_date
#                    }
#            
#            logger.warning(f"⚠️ No OHLC data found for {ticker} on {target_date}")
#            return None
#            
#        except Exception as e:
#            logger.error(f"Error fetching OHLC for {ticker} on {target_date}: {e}")
#            return None
    
    def _calculate_classic_pivot(self, high: float, low: float, close: float) -> Dict:
        """
        Calculate Classic Pivot Points
        
        Formula:
            PP = (H + L + C) / 3
            R1 = 2*PP - L
            R2 = PP + (H - L)
            R3 = H + 2*(PP - L)
            S1 = 2*PP - H
            S2 = PP - (H - L)
            S3 = L - 2*(H - PP)
        
        Args:
            high: High price
            low: Low price
            close: Close price
            
        Returns:
            Dict with pivot point and resistance/support levels
        """
        try:
            # Calculate pivot point
            pp = (high + low + close) / 3
            
            # Calculate resistance levels
            r1 = 2 * pp - low
            r2 = pp + (high - low)
            r3 = high + 2 * (pp - low)
            
            # Calculate support levels
            s1 = 2 * pp - high
            s2 = pp - (high - low)
            s3 = low - 2 * (high - pp)
            
            return {
                'pivot': pp,
                'r1': r1,
                'r2': r2,
                'r3': r3,
                's1': s1,
                's2': s2,
                's3': s3
            }
            
        except Exception as e:
            logger.error(f"Error calculating classic pivot: {e}")
            return None
    
    def _calculate_fibonacci_pivot(self, high: float, low: float, close: float) -> Dict:
        """
        Calculate Fibonacci Pivot Points
        
        Formula:
            PP = (H + L + C) / 3
            R1 = PP + 0.382 * (H - L)
            R2 = PP + 0.618 * (H - L)
            R3 = PP + 1.000 * (H - L)
            S1 = PP - 0.382 * (H - L)
            S2 = PP - 0.618 * (H - L)
            S3 = PP - 1.000 * (H - L)
        
        Args:
            high: High price
            low: Low price
            close: Close price
            
        Returns:
            Dict with pivot point and resistance/support levels
        """
        try:
            # Calculate pivot point
            pp = (high + low + close) / 3
            
            # Calculate range
            range_hl = high - low
            
            # Calculate resistance levels using Fibonacci ratios
            r1 = pp + 0.382 * range_hl
            r2 = pp + 0.618 * range_hl
            r3 = pp + 1.000 * range_hl
            
            # Calculate support levels using Fibonacci ratios
            s1 = pp - 0.382 * range_hl
            s2 = pp - 0.618 * range_hl
            s3 = pp - 1.000 * range_hl
            
            return {
                'pivot': pp,
                'r1': r1,
                'r2': r2,
                'r3': r3,
                's1': s1,
                's2': s2,
                's3': s3
            }
            
        except Exception as e:
            logger.error(f"Error calculating fibonacci pivot: {e}")
            return None
    
    def _calculate_camarilla_pivot(self, high: float, low: float, close: float) -> Dict:
        """
        Calculate Camarilla Pivot Points
        
        Formula:
            PP = (H + L + C) / 3
            R1 = C + (H - L) * 1.1/12
            R2 = C + (H - L) * 1.1/6
            R3 = C + (H - L) * 1.1/4
            S1 = C - (H - L) * 1.1/12
            S2 = C - (H - L) * 1.1/6
            S3 = C - (H - L) * 1.1/4
        
        Args:
            high: High price
            low: Low price
            close: Close price
            
        Returns:
            Dict with pivot point and resistance/support levels
        """
        try:
            # Calculate pivot point (same as Classic)
            pp = (high + low + close) / 3
            
            # Calculate range
            range_hl = high - low
            
            # Calculate resistance levels using Camarilla multipliers
            r1 = close + range_hl * 1.1/12
            r2 = close + range_hl * 1.1/6
            r3 = close + range_hl * 1.1/4
            
            # Calculate support levels using Camarilla multipliers
            s1 = close - range_hl * 1.1/12
            s2 = close - range_hl * 1.1/6
            s3 = close - range_hl * 1.1/4
            
            return {
                'pivot': pp,
                'r1': r1,
                'r2': r2,
                'r3': r3,
                's1': s1,
                's2': s2,
                's3': s3
            }
            
        except Exception as e:
            logger.error(f"Error calculating camarilla pivot: {e}")
            return None
    
    def _calculate_woodys_pivot(self, high: float, low: float, close: float, open_price: float) -> Dict:
        """
        Calculate Woody's Pivot Points
        
        Formula:
            PP = (H + L + 2*C) / 4
            R1 = 2*PP - L
            R2 = PP + (H - L)
            R3 = H + 2*(PP - L)
            S1 = 2*PP - H
            S2 = PP - (H - L)
            S3 = L - 2*(H - PP)
        
        Args:
            high: High price
            low: Low price
            close: Close price
            open_price: Open price (used in Woody's calculation)
            
        Returns:
            Dict with pivot point and resistance/support levels
        """
        try:
            # Calculate pivot point (Woody's formula weights close more heavily)
            pp = (high + low + 2 * close) / 4
            
            # Calculate resistance levels (same as Classic but using Woody's PP)
            r1 = 2 * pp - low
            r2 = pp + (high - low)
            r3 = high + 2 * (pp - low)
            
            # Calculate support levels (same as Classic but using Woody's PP)
            s1 = 2 * pp - high
            s2 = pp - (high - low)
            s3 = low - 2 * (high - pp)
            
            return {
                'pivot': pp,
                'r1': r1,
                'r2': r2,
                'r3': r3,
                's1': s1,
                's2': s2,
                's3': s3
            }
            
        except Exception as e:
            logger.error(f"Error calculating woody's pivot: {e}")
            return None
    
    def _get_pivot_points_from_db(self, ticker: str, target_date: date) -> Optional[Dict]:
        """
        Fetch cached pivot points from database
        
        Args:
            ticker: Stock ticker symbol
            target_date: Date for pivot points
            
        Returns:
            Dict with all 4 pivot types or None if not cached
        """
        try:
            conn = self._get_database_connection()
            if not conn:
                return None
            
            query = f"""
            SELECT pivot_type, pivot, r1, r2, r3, s1, s2, s3
            FROM {self.pivot_table}
            WHERE ticker = ? AND date = ?
            """
            
            date_str = target_date.strftime('%Y-%m-%d')
            cursor = conn.cursor()
            cursor.execute(query, (ticker, date_str))
            results = cursor.fetchall()
            conn.close()
            
            if not results:
                return None
            
            # Organize by pivot type
            pivots = {}
            for row in results:
                pivot_type = row[0]
                pivots[pivot_type] = {
                    'pivot': row[1],
                    'r1': row[2],
                    'r2': row[3],
                    'r3': row[4],
                    's1': row[5],
                    's2': row[6],
                    's3': row[7]
                }
            
            logger.info(f"✅ Found cached pivot points for {ticker} on {date_str}")
            return pivots
            
        except Exception as e:
            logger.error(f"Error fetching pivot points from database: {e}")
            return None
    
    def _save_pivot_points_to_db(self, ticker: str, calc_date: date, pivots_data: Dict) -> bool:
        """
        Save all pivot types to pivot_points_daily table
        
        Args:
            ticker: Stock ticker symbol
            calc_date: Date the pivots were calculated for
            pivots_data: Dict with all pivot types and their levels
            
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            conn = self._get_database_connection()
            if not conn:
                logger.warning("Database not available for saving pivot points")
                return False
            
            date_str = calc_date.strftime('%Y-%m-%d')
            cursor = conn.cursor()
            
            # Save each pivot type
            for pivot_type, levels in pivots_data.items():
                query = f"""
                INSERT OR REPLACE INTO {self.pivot_table}
                (ticker, date, pivot_type, pivot, r1, r2, r3, s1, s2, s3)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                
                cursor.execute(query, (
                    ticker,
                    date_str,
                    pivot_type,
                    levels['pivot'],
                    levels['r1'],
                    levels['r2'],
                    levels['r3'],
                    levels['s1'],
                    levels['s2'],
                    levels['s3']
                ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ Saved {len(pivots_data)} pivot types to database for {ticker} on {date_str}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving pivot points to database: {e}")
            return False

    def calculate_pivot_points(
        self,
        ticker: str,
        target_date: Optional[date] = None,
        save_to_db: bool = True
    ) -> Dict:
        """
        Calculate all 4 pivot point types for a ticker

        Uses previous trading day's OHLC by default. Implements database-first pattern:
        1. Check database for cached pivots
        2. If missing, fetch OHLC data (database -> yfinance fallback)
        3. Calculate all pivot types
        4. Save to database if enabled

        Args:
            ticker: Stock ticker symbol
            target_date: Date for pivot calculation (default: yesterday's trading day)
            save_to_db: Whether to save calculated pivots to database

        Returns:
            Dict with all 4 pivot types and calculation metadata:
            {
                'ticker': str,
                'calculation_date': str,
                'ohlc_date': str,
                'classic': {...},
                'fibonacci': {...},
                'camarilla': {...},
                'woodys': {...},
                'error': bool
            }
        """
        logger.info(f"📍 Calculating pivot points for {ticker}")

        try:
            # Determine target date (previous trading day if not specified)
            if target_date is None:
                from .performance import get_last_completed_trading_day
                last_trading_day = get_last_completed_trading_day()

                # Use previous trading day (pivots calculated from yesterday's OHLC)
                target_date = last_trading_day - timedelta(days=1)

                # Ensure it's a trading day
                from .performance import is_us_trading_day
                while not is_us_trading_day(target_date):
                    target_date -= timedelta(days=1)

                logger.info(f"Using previous trading day: {target_date}")

            # ---- Patch P1: normalize target_date to a pure date (avoid timestamp mismatch)
            # Do this BEFORE DB cache lookup so key types are consistent.
            if isinstance(target_date, datetime):
                target_date = target_date.date()
            elif isinstance(target_date, pd.Timestamp):
                target_date = target_date.date()

            # Check database cache first
            cached_pivots = self._get_pivot_points_from_db(ticker, target_date)
            if cached_pivots:
                logger.info(f"✅ Using cached pivot points for {ticker}")
                return {
                    'ticker': ticker,
                    'calculation_date': datetime.now().strftime('%Y-%m-%d'),
                    'ohlc_date': target_date.strftime('%Y-%m-%d'),
                    'classic': cached_pivots.get('classic'),
                    'fibonacci': cached_pivots.get('fibonacci'),
                    'camarilla': cached_pivots.get('camarilla'),
                    'woodys': cached_pivots.get('woodys'),
                    'error': False,
                    'source': 'database_cache'
                }

            # Fetch OHLC data for target date
            ohlc_data = self._get_pivot_ohlc(ticker, target_date)

            if not ohlc_data:
                return {
                    'ticker': ticker,
                    'error': True,
                    'message': f'Unable to fetch OHLC data for {ticker} on {target_date}'
                }

            # Calculate all pivot types
            pivots_data = {}

            # Classic Pivot
            classic = self._calculate_classic_pivot(
                ohlc_data['high'],
                ohlc_data['low'],
                ohlc_data['close']
            )
            if classic:
                pivots_data['classic'] = classic

            # Fibonacci Pivot
            fibonacci = self._calculate_fibonacci_pivot(
                ohlc_data['high'],
                ohlc_data['low'],
                ohlc_data['close']
            )
            if fibonacci:
                pivots_data['fibonacci'] = fibonacci

            # Camarilla Pivot
            camarilla = self._calculate_camarilla_pivot(
                ohlc_data['high'],
                ohlc_data['low'],
                ohlc_data['close']
            )
            if camarilla:
                pivots_data['camarilla'] = camarilla

            # Woody's Pivot
            woodys = self._calculate_woodys_pivot(
                ohlc_data['high'],
                ohlc_data['low'],
                ohlc_data['close'],
                ohlc_data['open']
            )
            if woodys:
                pivots_data['woodys'] = woodys

            # Save to database if enabled
            if save_to_db and pivots_data:
                self._save_pivot_points_to_db(ticker, target_date, pivots_data)

            logger.info(f"✅ Calculated {len(pivots_data)} pivot types for {ticker}")

            return {
                'ticker': ticker,
                'calculation_date': datetime.now().strftime('%Y-%m-%d'),
                'ohlc_date': target_date.strftime('%Y-%m-%d'),
                'classic': pivots_data.get('classic'),
                'fibonacci': pivots_data.get('fibonacci'),
                'camarilla': pivots_data.get('camarilla'),
                'woodys': pivots_data.get('woodys'),
                'error': False,
                'source': 'calculated'
            }

        except Exception as e:
            logger.error(f"Error calculating pivot points for {ticker}: {e}")
            return {
                'ticker': ticker,
                'error': True,
                'message': str(e)
            }

#    def calculate_pivot_points(self, ticker: str, target_date: Optional[date] = None, 
#                               save_to_db: bool = True) -> Dict:
#        """
#        Calculate all 4 pivot point types for a ticker
#        
#        Uses previous trading day's OHLC by default. Implements database-first pattern:
#        1. Check database for cached pivots
#        2. If missing, fetch OHLC data (database -> yfinance fallback)
#        3. Calculate all pivot types
#        4. Save to database if enabled
#        
#        Args:
#            ticker: Stock ticker symbol
#            target_date: Date for pivot calculation (default: yesterday's trading day)
#            save_to_db: Whether to save calculated pivots to database
#            
#        Returns:
#            Dict with all 4 pivot types and calculation metadata:
#            {
#                'ticker': str,
#                'calculation_date': str,
#                'ohlc_date': str,
#                'classic': {...},
#                'fibonacci': {...},
#                'camarilla': {...},
#                'woodys': {...},
#                'error': bool
#            }
#        """
#        logger.info(f"📍 Calculating pivot points for {ticker}")
#        
#        try:
#            # Determine target date (previous trading day if not specified)
#            if target_date is None:
#                from .performance import get_last_completed_trading_day
#                last_trading_day = get_last_completed_trading_day()
#                
#                # Use previous trading day (pivots calculated from yesterday's OHLC)
#                target_date = last_trading_day - timedelta(days=1)
#                
#                # Ensure it's a trading day
#                from .performance import is_us_trading_day
#                while not is_us_trading_day(target_date):
#                    target_date -= timedelta(days=1)
#                
#                logger.info(f"Using previous trading day: {target_date}")
#            
#            # Check database cache first
#            cached_pivots = self._get_pivot_points_from_db(ticker, target_date)
#            if cached_pivots:
#                logger.info(f"✅ Using cached pivot points for {ticker}")
#                return {
#                    'ticker': ticker,
#                    'calculation_date': datetime.now().strftime('%Y-%m-%d'),
#                    'ohlc_date': target_date.strftime('%Y-%m-%d'),
#                    'classic': cached_pivots.get('classic'),
#                    'fibonacci': cached_pivots.get('fibonacci'),
#                    'camarilla': cached_pivots.get('camarilla'),
#                    'woodys': cached_pivots.get('woodys'),
#                    'error': False,
#                    'source': 'database_cache'
#                }
#            # ---- Patch P1: normalize target_date to a pure date (avoid timestamp mismatch)
#            if isinstance(target_date, datetime):
#                target_date = target_date.date()
#            elif isinstance(target_date, pd.Timestamp):
#                target_date = target_date.date()
#            
#            # Fetch OHLC data for target date
#            ohlc_data = self._get_pivot_ohlc(ticker, target_date)
#            
#            if not ohlc_data:
#                return {
#                    'ticker': ticker,
#                    'error': True,
#                    'message': f'Unable to fetch OHLC data for {ticker} on {target_date}'
#                }
#            
#            # Calculate all pivot types
#            pivots_data = {}
#            
#            # Classic Pivot
#            classic = self._calculate_classic_pivot(
#                ohlc_data['high'], 
#                ohlc_data['low'], 
#                ohlc_data['close']
#            )
#            if classic:
#                pivots_data['classic'] = classic
#            
#            # Fibonacci Pivot
#            fibonacci = self._calculate_fibonacci_pivot(
#                ohlc_data['high'],
#                ohlc_data['low'],
#                ohlc_data['close']
#            )
#            if fibonacci:
#                pivots_data['fibonacci'] = fibonacci
#            
#            # Camarilla Pivot
#            camarilla = self._calculate_camarilla_pivot(
#                ohlc_data['high'],
#                ohlc_data['low'],
#                ohlc_data['close']
#            )
#            if camarilla:
#                pivots_data['camarilla'] = camarilla
#            
#            # Woody's Pivot
#            woodys = self._calculate_woodys_pivot(
#                ohlc_data['high'],
#                ohlc_data['low'],
#                ohlc_data['close'],
#                ohlc_data['open']
#            )
#            if woodys:
#                pivots_data['woodys'] = woodys
#            
#            # Save to database if enabled
#            if save_to_db and pivots_data:
#                self._save_pivot_points_to_db(ticker, target_date, pivots_data)
#            
#            logger.info(f"✅ Calculated {len(pivots_data)} pivot types for {ticker}")
#            
#            return {
#                'ticker': ticker,
#                'calculation_date': datetime.now().strftime('%Y-%m-%d'),
#                'ohlc_date': target_date.strftime('%Y-%m-%d'),
#                'classic': pivots_data.get('classic'),
#                'fibonacci': pivots_data.get('fibonacci'),
#                'camarilla': pivots_data.get('camarilla'),
#                'woodys': pivots_data.get('woodys'),
#                'error': False,
#                'source': 'calculated'
#            }
#            
#        except Exception as e:
#            logger.error(f"Error calculating pivot points for {ticker}: {e}")
#            return {
#                'ticker': ticker,
#                'error': True,
#                'message': str(e)
#            }


# Factory function for backward compatibility
def get_technical_calculator() -> DatabaseIntegratedTechnicalCalculator:
    """Factory function to get a database-integrated technical analysis calculator instance"""
    return DatabaseIntegratedTechnicalCalculator()


# Convenience function for single ticker analysis
def calculate_technical_analysis(ticker: str, save_to_db: bool = False) -> Dict:
    """
    Quick function to calculate technical analysis for a single ticker
    
    Args:
        ticker: Stock ticker symbol
        save_to_db: Whether to save indicators to database
        
    Returns:
        Technical analysis data dictionary
    """
    calculator = DatabaseIntegratedTechnicalCalculator()
    return calculator.calculate_technical_indicators(ticker, save_to_db=save_to_db)

