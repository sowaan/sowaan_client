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
    
    # --------------------------------------------------
    # Extract arguments safely
    # --------------------------------------------------
    company_name = kwargs.get("company_name")
    abbr = kwargs.get("abbr")
    country = kwargs.get("country")
    currency = kwargs.get("currency")
    user_email = kwargs.get("user_email")
    user_password = kwargs.get("user_password")
    package = kwargs.get("package")
    branding = kwargs.get("branding")

    frappe.logger("provisioning").info(
        f"[BOOTSTRAP] branding payload received: {bool(kwargs.get('branding'))}"
    )
    frappe.logger("provisioning").info(
        f"[BOOTSTRAP] branding keys: {list((kwargs.get('branding') or {}).keys())}"
    )

    if not company_name or not abbr:
        frappe.throw("Missing required company details")

    frappe.set_user("Administrator")

    # --------------------------------------------------
    # Idempotency: Company already exists
    # --------------------------------------------------
    if frappe.db.exists("Company", company_name):
        return {
            "company": company_name,
            "status": "already_exists",
        }

    # --------------------------------------------------
    # Setup Wizard
    # --------------------------------------------------
    company = run_setup_wizard(
        company_name=company_name,
        abbr=abbr,
        country=country,
        currency=currency,
        user_email=user_email,
    )

    # --------------------------------------------------
    # User creation
    # --------------------------------------------------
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

    # --------------------------------------------------
    # System setup
    # --------------------------------------------------
    ensure_warehouse_types()
    ensure_default_taxes(company, country)
    ensure_tax_categories(company, country)

    # --------------------------------------------------
    # Branding (failsafe)
    # --------------------------------------------------
    if branding:
        try:
            apply_branding(company, branding)
        except Exception:
            frappe.logger("provisioning").exception(
                "Branding failed — continuing without branding"
            )
            

    frappe.db.commit()

    frappe.logger("provisioning").info(
        f"Provisioned company {company_name} with package {package}"
    )

    # --------------------------------------------------
    # Return to provisioning layer
    # --------------------------------------------------
    return {
        "company": company.name,
        "user_email": user_email,
    }


