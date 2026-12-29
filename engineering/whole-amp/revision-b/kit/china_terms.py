"""Check evidence fields for China sourcing. Keep owned items and allowances separate."""

FIELDS = ("seller_country", "payment_method", "shanghai_delivery_checked", "source_record")
ALLOWANCES = {"correction_allowance", "tax_not_included"}
PAYMENTS = {"alipay", "wechat pay", "wechatpay", "支付宝", "微信支付"}


def missing(row, amount):
    """Return one specific action. A filled row is a declaration, never a supplier check."""
    if row["item"] == "charge" and row["reference"] in ALLOWANCES:
        return None
    fields = {k:(row.get(k) or "").strip().casefold() for k in FIELDS}
    if fields["source_record"] in {"", "-", "open", "unknown", "tbd", "no", "n/a"}:
        return "Identify the seller record or the verified stock record"
    if fields["seller_country"] == "owned":
        if row["item"] == "part" and amount == 0 and row["quote_id"].startswith("included/"):
            if not fields["payment_method"] and not fields["shanghai_delivery_checked"]:
                return None
        return "Use owned only for verified parts on hand with no purchase"
    if fields["seller_country"] not in {"cn", "china", "中国"}:
        return "Verify the seller in China"
    if fields["payment_method"] not in PAYMENTS:
        return "Confirm WeChat Pay or Alipay in CNY"
    if fields["shanghai_delivery_checked"] != "yes":
        return "Verify delivery to Shanghai"
    return None
