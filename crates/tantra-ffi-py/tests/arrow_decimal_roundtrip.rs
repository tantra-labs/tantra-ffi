//! Exact Decimal -> Arrow `Decimal128(38, 8)` mantissa conversion (gap 0008).
//!
//! No `proptest` dependency is available in the lockfile, so the property is
//! checked over a deterministic pseudo-random sweep plus boundary values.

use rust_decimal::Decimal;
use tantra_ffi_py::arrow_bridge::decimal_to_scaled_i128;

/// xorshift64: deterministic, dependency-free.
fn next(state: &mut u64) -> u64 {
    let mut x = *state;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *state = x;
    x
}

#[test]
fn scale_le_8_roundtrips_exactly() {
    let mut st = 0x9E37_79B9_7F4A_7C15_u64;
    for _ in 0..20_000 {
        let hi = next(&mut st) as i128;
        let lo = next(&mut st) as i128;
        // Up to ~96-bit signed mantissas, scales 0..=8.
        let m = ((hi << 32) ^ lo) % (1_i128 << 95);
        let scale = (next(&mut st) % 9) as u32;
        let d = Decimal::from_i128_with_scale(m, scale);
        let got = decimal_to_scaled_i128(&d, "x").expect("scale <= 8 converts");
        assert_eq!(got, m * 10_i128.pow(8 - scale), "mantissa for {d}");
    }
}

#[test]
fn boundaries_convert() {
    for d in [Decimal::ZERO, Decimal::MAX, Decimal::MIN] {
        let got = decimal_to_scaled_i128(&d, "x").unwrap();
        assert_eq!(got, d.mantissa() * 10_i128.pow(8 - d.scale().min(8)));
    }
    let d: Decimal = "-0.00000001".parse().unwrap();
    assert_eq!(decimal_to_scaled_i128(&d, "x").unwrap(), -1);
}

#[test]
fn trailing_zeros_beyond_scale_8_are_exact() {
    let d: Decimal = "1.500000000".parse().unwrap(); // scale 9, exact at 8
    assert_eq!(decimal_to_scaled_i128(&d, "x").unwrap(), 150_000_000);
}

#[test]
fn nine_fractional_digits_error_naming_column() {
    let d: Decimal = "0.000000001".parse().unwrap();
    let e = decimal_to_scaled_i128(&d, "volume")
        .unwrap_err()
        .to_string();
    assert!(e.contains("volume") && e.contains("fractional"), "{e}");
    let d: Decimal = "1.123456789".parse().unwrap();
    assert!(decimal_to_scaled_i128(&d, "price").is_err());
}
