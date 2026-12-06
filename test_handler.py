import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook, MetaMarginShield

def test_ingest_ad_metrics_payload():
    """Verify ingestion logic with standard B2B payload."""
    payload = {
        "ad_account_id": "act_1234567890",
        "start_date": "2024-01-01",
        "end_date": "2024-01-31",
        "currency": "USD",
        "margin_threshold_percent": 15,
        "include_whatsapp_sales": True
    }
    ctx = {"tenant_id": "org_abc"}
    result = execute_action("ingest_ad_metrics", payload, ctx)
    
    assert result["status"] == "synced"
    assert result["metrics"]["spend"] == 1250.50
    assert result["metrics"]["impressions"] == 45000
    assert result["metrics"]["cpc"] == 0.27

def test_reconcile_sales_data_edge_cases():
    """Verify margin calculation accuracy with edge-case financial values."""
    # Test high revenue, low spend
    payload = {"revenue": 10000, "spend": 2000}
    ctx = {}
    result = execute_action("reconcile_sales_data", payload, ctx)
    
    # 10000 - 2000 - 350 (3.5%) - 1200 (12%) = 6450. 6450/10000 = 64.5%
    assert result["net_margin_pct"] == 64.50
    assert result["status"] == "reconciled"

    # Test zero revenue (division by zero protection check)
    with pytest.raises(Exception):
        execute_action("reconcile_sales_data", {"revenue": 0, "spend": 0}, ctx)

def test_evaluate_margin_and_adjust_bids():
    """Verify bid adjustment logic based on threshold."""
    ctx = {}
    # Case: Margin (12.5) < Threshold (15) -> PAUSE
    payload_pause = {"margin_threshold_percent": 15}
    res_pause = execute_action("evaluate_margin_and_adjust_bids", payload_pause, ctx)
    assert res_pause["action"] == "PAUSE_CAMPAIGN"
    
    # Case: Margin (12.5) > Threshold (10) -> OPTIMIZE
    payload_opt = {"margin_threshold_percent": 10}
    res_opt = execute_action("evaluate_margin_and_adjust_bids", payload_opt, ctx)
    assert res_opt["action"] == "OPTIMIZE_BID"

def test_handle_webhook_flow():
    """Verify webhook classification and response structure."""
    ctx = {"tenant_id": "test_org"}
    
    # Test valid order webhook
    order_payload = {"total": 500.00}
    res = handle_webhook("orders/paid", order_payload, ctx)
    assert res["handled"] is True
    assert res["data"]["status"] == "reconciled"
    assert "timestamp" in res
    
    # Test payment failure webhook
    fail_res = handle_webhook("invoice.payment_failed", {}, ctx)
    assert fail_res["handled"] is True
    assert fail_res["data"]["action"] == "EMERGENCY_PAUSE"
    
    # Test unknown event
    unknown = handle_webhook("unknown_event", {}, ctx)
    assert unknown["handled"] is False

def test_meta_shield_utils():
    """Verify internal utility methods for security and math."""
    # Test PIX generation
    pix = MetaMarginShield.generate_pix_brcode(Decimal("10.50"), "test_key")
    assert "000201" in pix
    assert "10.50" in pix
    
    # Test Signature Validation
    secret = "super_secret"
    payload = b'{"test": "data"}'
    import hmac, hashlib
    sig = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    
    assert MetaMarginShield.validate_meta_signature(payload, sig, secret) is True
    assert MetaMarginShield.validate_meta_signature(payload, "wrong", secret) is False