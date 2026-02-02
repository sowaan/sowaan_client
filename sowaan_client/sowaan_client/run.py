import frappe   # type: ignore

from sowaan_client.sowaan_client.setup import run_setup_wizard
from sowaan_client.sowaan_client.users import ensure_default_business_user
# from sowaan_client.sowaan_client.modules import enable_modules_for_company
from sowaan_client.sowaan_client.warehouses import ensure_warehouse_types
from sowaan_client.sowaan_client.taxes import (
    ensure_default_taxes,
    ensure_tax_categories,
)
from sowaan_client.sowaan_client.letter_head import apply_branding
import base64
import json

@frappe.whitelist()
def bootstrap_site(**kwargs):
    if "kwargs_b64" in kwargs:
        decoded = base64.b64decode(kwargs["kwargs_b64"]).decode()
        kwargs = json.loads(decoded)

    company_name = kwargs.get("company_name")
    abbr = kwargs.get("abbr")
    country = kwargs.get("country")
    currency = kwargs.get("currency")
    user_email = kwargs.get("user_email")
    user_password = kwargs.get("user_password")
    package = kwargs.get("package")
    branding = kwargs.get("branding")

    required = {
        "company_name": company_name,
        "abbr": abbr,
        "country": country,
        "currency": currency,
        "package": package,
    }

    missing = [k for k, v in required.items() if not v]
    if missing:
        frappe.throw(f"Missing required fields: {', '.join(missing)}")

    frappe.set_user("Administrator")

    if frappe.db.exists("Company", company_name):
        return {
            "company": company_name,
            "status": "already_exists",
        }

    company = run_setup_wizard(
        company_name=company_name,
        abbr=abbr,
        country=country,
        currency=currency,
        user_email=user_email,
    )

    generated_password = None
    if not user_password:
        generated_password = frappe.generate_hash(length=12)
        user_password = generated_password

    ensure_default_business_user(
        company,
        package,
        user_email,
        user_password=user_password,
    )

    ensure_warehouse_types()
    ensure_default_taxes(company, country)
    ensure_tax_categories(company, country)

    if branding:
        try:
            apply_branding(company, branding)
        except Exception:
            frappe.logger("provisioning").exception(
                "Branding failed — continuing without branding"
            )

    frappe.db.commit()

    response = {
        "company": company.name,
        "user_email": user_email,
    }

    if generated_password:
        response.update({
            "temporary_password": generated_password,
            "force_password_change": True,
        })

    return response
