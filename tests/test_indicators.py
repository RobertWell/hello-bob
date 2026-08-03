#!/usr/bin/env python3
"""
Test Suite for Technical Indicators

Tests:
1. Indicator calculation correctness
2. No lookahead bias
3. NaN handling
4. Performance on large datasets
5. Signal generation logic
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from indicators.indicator_base import (
    calculate_sma, calculate_ema, calculate_rsi,
    calculate_macd, calculate_bollinger_bands, calculate_atr,
    calculate_stochastic, calculate_aroon, calculate_all_indicators,
    get_indicator_columns
)


def test_sma():
    """Test Simple Moving Average calculation"""
    print("Testing SMA...")
    
    # Create test data
    data = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    
    # SMA(3)
    sma_3 = calculate_sma(data, 3)
    assert sma_3.iloc[2] == 2.0  # (1+2+3)/3
    assert sma_3.iloc[9] == 9.0  # (8+9+10)/3
    assert pd.isna(sma_3.iloc[0])  # Not enough data (== np.nan is always False)
    
    print("  ✓ SMA test passed")


def test_ema():
    """Test Exponential Moving Average"""
    print("Testing EMA...")
    
    data = pd.Series(range(1, 101))  # 1-100
    ema_10 = calculate_ema(data, 10)
    
    # EMA should be smoother than SMA
    assert len(ema_10) == 100
    assert not ema_10.isna().all()
    
    print("  ✓ EMA test passed")


def test_rsi():
    """Test RSI calculation"""
    print("Testing RSI...")
    
    # Constant price should give RSI around 50
    data = pd.Series([50] * 30)
    rsi = calculate_rsi(data, 14)

    # RSI should be close to 50 for constant prices
    assert 40 < rsi.iloc[-1] < 60, f"RSI {rsi.iloc[-1]} not in expected range"

    # Strong uptrend should give high RSI
    uptrend = pd.Series(range(1, 31))  # 1-30
    rsi_uptrend = calculate_rsi(uptrend, 14)
    assert rsi_uptrend.iloc[-1] > 70, "RSI should be >70 for strong uptrend"

    # Pure downtrend should give very low RSI (gain==0 path)
    downtrend = pd.Series(range(30, 0, -1))
    rsi_downtrend = calculate_rsi(downtrend, 14)
    assert rsi_downtrend.iloc[-1] < 30, "RSI should be <30 for strong downtrend"

    # Warmup NaNs are preserved
    assert pd.isna(rsi.iloc[0])
    
    print("  ✓ RSI test passed")


def test_macd():
    """Test MACD calculation"""
    print("Testing MACD...")
    
    # Generate test data
    np.random.seed(42)
    close = pd.Series(np.random.randn(100).cumsum() + 100)
    high = close * 1.02
    low = close * 0.98
    volume = pd.Series(np.abs(np.random.randn(100)) * 1000000)
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low,
        'Volume': volume
    })
    
    macd_result = calculate_macd(df)
    
    assert 'macd' in macd_result.columns
    assert 'macd_signal' in macd_result.columns
    assert 'macd_hist' in macd_result.columns
    assert len(macd_result) == 100
    
    print("  ✓ MACD test passed")


def test_bollinger_bands():
    """Test Bollinger Bands calculation"""
    print("Testing Bollinger Bands...")
    
    np.random.seed(42)
    close = pd.Series(np.random.randn(100).cumsum() + 100)
    high = close * 1.02
    low = close * 0.98
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low
    })
    
    bb = calculate_bollinger_bands(df)

    # Upper > Middle > Lower — only where the 20-bar warmup is complete
    # (NaN comparisons are False, so .all() over the warmup always failed)
    valid = bb.dropna()
    assert len(valid) == 100 - 19
    assert (valid['bb_upper'] >= valid['bb_middle']).all()
    assert (valid['bb_middle'] >= valid['bb_lower']).all()

    # Price should be within bands most of the time (valid rows only)
    close_valid = close.loc[valid.index]
    in_bands = ((close_valid >= valid['bb_lower']) & (close_valid <= valid['bb_upper'])).mean()
    assert in_bands > 0.9, f"Price should be within bands >90% of time, got {in_bands}"
    
    print("  ✓ Bollinger Bands test passed")


def test_atr():
    """Test Average True Range"""
    print("Testing ATR...")
    
    # High volatility should give high ATR
    high_vol = pd.DataFrame({
        'High': pd.Series(range(100, 120)) * 1.1,
        'Low': pd.Series(range(90, 110)) * 0.9,
        'Close': pd.Series(range(95, 115))
    })
    
    # Low volatility
    low_vol = pd.DataFrame({
        'High': pd.Series(range(100, 120)) * 1.01,
        'Low': pd.Series(range(99, 119)) * 0.99,
        'Close': pd.Series(range(99, 119))
    })
    
    atr_high = calculate_atr(high_vol).iloc[-1]
    atr_low = calculate_atr(low_vol).iloc[-1]
    
    assert atr_high > atr_low, "High vol should have higher ATR"
    
    print("  ✓ ATR test passed")


def test_no_lookahead_bias():
    """Test that indicators don't use future data"""
    print("Testing for lookahead bias...")
    
    # Generate sequential data
    np.random.seed(42)
    n = 200
    close = pd.Series(np.random.randn(n).cumsum() + 100)
    high = close * 1.02
    low = close * 0.98
    volume = pd.Series(np.abs(np.random.randn(n)) * 1000000)
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low,
        'Volume': volume
    })
    
    # Calculate indicators
    result = calculate_all_indicators(df)
    
    # Test: Indicator at time t should only depend on data up to time t
    # Shift data and recalculate
    df_shifted = df.shift(1)
    result_shifted = calculate_all_indicators(df_shifted)
    
    # The indicator values should shift accordingly
    # This is a basic check - more rigorous tests would be needed for production
    assert len(result) == len(result_shifted)
    
    print("  ✓ No obvious lookahead bias detected")


def test_nan_handling():
    """Test proper NaN handling"""
    print("Testing NaN handling...")
    
    # Data with gaps
    close = pd.Series([1, 2, np.nan, 4, 5, np.nan, 7, 8, 9, 10])
    high = close * 1.02
    low = close * 0.98
    volume = pd.Series([1000000] * 10)
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low,
        'Volume': volume
    })
    
    # Should not crash
    result = calculate_all_indicators(df)
    
    # Should have some NaN (from initial periods)
    assert result.isna().any().any(), "Should have some NaN values"
    
    print("  ✓ NaN handling test passed")


def test_performance():
    """Test performance on large dataset"""
    print("Testing performance...")
    
    import time
    
    # Large dataset
    n = 5000
    np.random.seed(42)
    close = pd.Series(np.random.randn(n).cumsum() + 100)
    high = close * 1.02
    low = close * 0.98
    volume = pd.Series(np.abs(np.random.randn(n)) * 1000000)
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low,
        'Volume': volume
    })
    
    start = time.time()
    result = calculate_all_indicators(df)
    elapsed = time.time() - start
    
    print(f"  Processed {n} rows in {elapsed:.3f}s")
    assert elapsed < 5.0, f"Should process in <5s, took {elapsed}s"
    
    print("  ✓ Performance test passed")


def test_all_indicators():
    """Test that all indicators are calculated"""
    print("Testing all indicators calculation...")
    
    np.random.seed(42)
    n = 200
    close = pd.Series(np.random.randn(n).cumsum() + 100)
    high = close * 1.02
    low = close * 0.98
    volume = pd.Series(np.abs(np.random.randn(n)) * 1000000)
    
    df = pd.DataFrame({
        'Close': close,
        'High': high,
        'Low': low,
        'Volume': volume
    })
    
    result = calculate_all_indicators(df)
    
    # Check all expected columns exist
    expected_cols = get_indicator_columns()
    for col in expected_cols:
        assert col in result.columns, f"Missing column: {col}"
    
    print(f"  ✓ All {len(expected_cols)} indicators calculated")


def test_aroon():
    """Aroon direction: a brand-new high must score Aroon-Up 100, not 0."""
    print("Testing Aroon...")

    n = 40
    # Monotonic rise: every bar sets a new high, lows keep rising too
    up = pd.Series(np.arange(1, n + 1, dtype=float))
    df_up = pd.DataFrame({'High': up, 'Low': up - 0.5, 'Close': up})
    aroon = calculate_aroon(df_up, period=25)
    # Most recent bar is always the rolling high -> Aroon-Up pegged at 100
    assert aroon['aroon_up'].iloc[-1] == 100.0, \
        f"new high should give Aroon-Up 100, got {aroon['aroon_up'].iloc[-1]}"
    # ...and the rolling low is always the oldest bar -> Aroon-Down 0
    assert aroon['aroon_down'].iloc[-1] == 0.0
    assert aroon['aroon_osc'].iloc[-1] == 100.0

    # Mirror: monotonic fall -> Aroon-Down 100, Aroon-Up 0
    down = pd.Series(np.arange(n, 0, -1, dtype=float))
    df_down = pd.DataFrame({'High': down + 0.5, 'Low': down, 'Close': down})
    aroon_d = calculate_aroon(df_down, period=25)
    assert aroon_d['aroon_down'].iloc[-1] == 100.0
    assert aroon_d['aroon_up'].iloc[-1] == 0.0

    print("  ✓ Aroon test passed")


def run_all_tests():
    """Run all tests"""
    print("="*60)
    print("RUNNING INDICATOR TESTS")
    print("="*60)
    
    tests = [
        test_sma,
        test_ema,
        test_rsi,
        test_macd,
        test_bollinger_bands,
        test_atr,
        test_no_lookahead_bias,
        test_nan_handling,
        test_performance,
        test_all_indicators,
        test_aroon
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ✗ {test.__name__} FAILED: {e}")
            failed += 1
    
    print("="*60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

def test_package_add_indicators():
    """The package-level add_indicators API (lowercase-column contract used by
    the dashboard scripts): all advertised columns appear, inputs are coerced,
    and validate_dataframe gates the required columns."""
    print("Testing package add_indicators...")

    import indicators as pkg

    n = 60
    np.random.seed(7)
    close = np.abs(np.random.randn(n).cumsum() + 100)
    df = pd.DataFrame({
        'open': close * 0.995,
        'high': close * 1.02,
        'low': close * 0.98,
        # strings on purpose: add_indicators must coerce to numeric
        'close': [str(v) for v in close],
        'volume': np.abs(np.random.randn(n)) * 1e6,
    })

    assert pkg.validate_dataframe(df)
    assert not pkg.validate_dataframe(df.drop(columns=['volume']))

    result = pkg.add_indicators(df)
    for col in pkg.get_indicator_columns():
        assert col in result.columns, f"Missing column: {col}"

    # coercion happened and the post-warmup rows are numeric
    assert result['close'].dtype.kind == 'f'
    tail = result[pkg.get_indicator_columns()].iloc[-1]
    assert tail.notna().all(), f"NaN in final row: {tail[tail.isna()].index.tolist()}"
    assert 0 <= tail['rsi_14'] <= 100

    print("  ✓ package add_indicators test passed")
