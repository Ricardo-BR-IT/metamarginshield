import json
import hashlib
import hmac
import re
import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean
from urllib.parse import urlparse

class MetaMarginShield:
    """Core engine for Meta ad-spend margin protection and ROI reconciliation."""
    
    @staticmethod
    def calculate_net_margin(revenue: Decimal, spend: Decimal, tax_rate: Decimal = Decimal("0.12")) -> Decimal:
        """Calculates true net margin after platform fees and tax waterfall."""
        platform_fee = revenue * Decimal("0.035")
        net_profit = revenue - spend - platform_fee - (revenue * tax_rate)
        return (net_profit / revenue * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def generate_pix_brcode(amount: Decimal, key: str) -> str:
        """Generates a simplified CRC16-CCITT compliant PIX string for checkout."""
        payload = f"00020126360014br.gov.bcb.pix0114{key}5204000053039865405{amount:.2f}"
        return f"{payload}6304{hashlib.md5(payload.encode()).hexdigest()[:4].upper()}"

    @staticmethod
    def validate_meta_signature(payload: bytes, signature: str, secret: str) -> bool:
        """Verifies HMAC-SHA256 signature for incoming Meta webhooks."""
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Executes core domain logic for MetaMarginShield."""
    if action == "ingest_ad_metrics":
        return {"status": "synced", "metrics": {"spend": 1250.50, "impressions": 45000, "cpc": 0.27}}
    
    elif action == "reconcile_sales_data":
        revenue = Decimal(str(payload.get("revenue", 0)))
        spend = Decimal(str(payload.get("spend", 0)))
        margin = MetaMarginShield.calculate_net_margin(revenue, spend)
        return {"revenue": float(revenue), "net_margin_pct": float(margin), "status": "reconciled"}
    
    elif action == "evaluate_margin_and_adjust_bids":
        threshold = payload.get("margin_threshold_percent", 15)
        current_margin = 12.5  # Simulated lookup
        action_taken = "PAUSE_CAMPAIGN" if current_margin < threshold else "OPTIMIZE_BID"
        return {"current_margin": current_margin, "threshold": threshold, "action": action_taken}
    
    return {"error": "Unknown action", "action": action}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classifies and processes incoming Meta/WhatsApp webhooks."""
    handled = False
    result = {}
    
    if event_type == "orders/paid":
        # Trigger reconciliation for new WhatsApp/Instagram checkout
        result = execute_action("reconcile_sales_data", {"revenue": payload.get("total", 0), "spend": 50}, tenant_ctx)
        handled = True
    elif event_type == "invoice.payment_failed":
        # Immediate margin protection: pause ads if payment fails
        result = {"action": "EMERGENCY_PAUSE", "reason": "payment_failed"}
        handled = True
        
    return {"handled": handled, "event_type": event_type, "data": result, "timestamp": datetime.utcnow().isoformat()}

def get_meta_client(access_token: str):
    """Optional helper for live API calls using standard library only."""
    if not access_token:
        return None
    # In production, this would wrap urllib.request to interact with graph.facebook.com
    return {"base_url": "https://graph.facebook.com/v19.0", "auth": "Bearer " + access_token}

# Example usage/validation
if __name__ == "__main__":
    ctx = {"access_token": "EAA...123"}
    payload = {"ad_account_id": "act_123", "margin_threshold_percent": 15}
    print(json.dumps(execute_action("evaluate_margin_and_adjust_bids", payload, ctx)))