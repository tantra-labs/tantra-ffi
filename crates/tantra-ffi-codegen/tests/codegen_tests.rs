//! Integration tests for `tantra-ffi-codegen`.
//!
//! These tests pin the public contract of the generated artifacts: the JSON
//! Schema document, the Python type stubs, and the `write_all` file-writing
//! entry point.

use std::fs;
use std::time::{SystemTime, UNIX_EPOCH};

use tantra_ffi_codegen::{SCHEMA_VERSION, domain_schema, pyi_stubs, write_all};

#[test]
fn domain_schema_has_definitions() {
    let schema = domain_schema();
    let obj = schema.as_object().expect("domain_schema must be an object");
    assert_eq!(obj["$schema"], "http://json-schema.org/draft-07/schema#");
    assert_eq!(obj["schema_version"], SCHEMA_VERSION);

    let definitions = obj["definitions"]
        .as_object()
        .expect("definitions must be an object");
    for key in [
        "OrderRequest",
        "Bar",
        "Tick",
        "Decision",
        "FillReport",
        "Money",
        "Instrument",
        "InstrumentId",
        "MarketCapBucket",
    ] {
        assert!(
            definitions.contains_key(key),
            "definitions is missing {key}"
        );
    }
}

/// Plan 0006 / gap 0012: the v12 research contracts ship in core + research schemas.
#[test]
fn domain_schema_has_v12_research_contracts() {
    let schema = domain_schema();
    let definitions = schema["definitions"]
        .as_object()
        .expect("definitions must be an object");
    for key in [
        "CashFlowSchedule",
        "CashFlowEvent",
        "OptionsCapitalCheck",
        "FeeEstimateRequest",
    ] {
        assert!(
            definitions.contains_key(key),
            "definitions is missing {key}"
        );
    }

    let research = tantra_research::schema::research_schema();
    let research_defs = research["definitions"]
        .as_object()
        .expect("research definitions must be an object");
    for key in [
        "ClassificationFilter",
        "RelativeTo",
        "RelativeStat",
        "ScreenerScanRequest",
        "ScreenerScanResponse",
        "ScreenerFilterGroup",
        "ScreenerFilterPredicate",
        "MetricDefinition",
        "ResearchDossier",
        "VerificationReceipt",
        "PortfolioImpactDelta",
        "PayoffCurveSpec",
        "CandidateTradeSpec",
        "CashFlowProjectionSummary",
    ] {
        assert!(
            research_defs.contains_key(key),
            "research definitions is missing {key}"
        );
    }
}

#[test]
fn committed_domain_schema_matches_generator() {
    let mut expected =
        serde_json::to_string_pretty(&domain_schema()).expect("domain_schema must serialize");
    expected.push('\n');
    let committed = include_str!("../../../schema/domain_schema.json");
    assert_eq!(
        committed, expected,
        "tantra-ffi/schema/domain_schema.json drifted from tantra_core::schema::domain_schema(); run `make -C tantra-ffi codegen`"
    );
}

#[test]
fn pyi_matches_contract() {
    let stubs = pyi_stubs();
    for needle in [
        "class Price:",
        "class RiskEngine:",
        "class StrategyRunner:",
        "def bars_to_stream",
        "class OrderRequest:",
        "class Decision:",
    ] {
        assert!(stubs.contains(needle), "pyi stubs are missing: {needle}");
    }
}

#[test]
fn write_all_writes_files() {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock before Unix epoch")
        .as_nanos();
    let root = std::env::temp_dir().join(format!(
        "tantra-codegen-test-{}-{nanos}",
        std::process::id()
    ));
    let schema_dir = root.join("schema");
    let pyi_dir = root.join("pyi");

    let paths = write_all(&schema_dir, &pyi_dir).expect("write_all must succeed");
    assert_eq!(paths.len(), 2, "expected exactly 2 written paths");
    assert_eq!(paths[0], schema_dir.join("domain_schema.json"));
    assert_eq!(paths[1], pyi_dir.join("_tantra.pyi"));
    assert!(
        !schema_dir.join("openapi.json").exists(),
        "openapi.json must not be emitted by tantra-ffi-codegen"
    );

    for path in &paths {
        let contents = fs::read_to_string(path).unwrap_or_else(|err| {
            panic!("written path {} must be readable: {err}", path.display())
        });
        assert!(
            !contents.is_empty(),
            "written path {} must be non-empty",
            path.display()
        );
    }

    fs::remove_dir_all(&root).expect("temp dir cleanup must succeed");
}
