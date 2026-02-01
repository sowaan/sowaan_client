import frappe # type: ignore
from datetime import date
from frappe.utils import validate_email_address # type: ignore

from frappe.desk.page.setup_wizard.setup_wizard import setup_complete # type: ignore
from erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts import ( # type: ignore
    get_charts_for_country,
)

from erpnext.setup.setup_wizard.operations.taxes_setup import setup_taxes_and_charges # type: ignore


# ------------------------------------------------------------
# Dates
# ------------------------------------------------------------

def get_current_fiscal_year_dates():
    today = date.today()
    return date(today.year, 1, 1), date(today.year, 12, 31)


# ------------------------------------------------------------
# Setup Wizard (single source of truth)
# ------------------------------------------------------------

def run_setup_wizard(company_name, abbr, country, currency, user_email):
    """
    Executes ERPNext Setup Wizard programmatically.
    This creates:
    - Company
    - COA
    - Fiscal Year
    - Default taxes & accounts
    """
    DEFAULT_PASSWORD = "Abc@12345"

    if frappe.db.exists("Company", company_name):
        return frappe.get_doc("Company", company_name)

    start_date, end_date = get_current_fiscal_year_dates()
    coa = pick_country_coa(country)

    args = {
        "company_name": company_name,
        "company_abbr": abbr,
        "country": country,
        "currency": currency,
        "chart_of_accounts": coa,
        "timezone": "Asia/Riyadh",
        "language": "english",
        # "email": user_email or "admin@example.com",
        "full_name": "Operations User",
        # "password": DEFAULT_PASSWORD,
        "fy_start_date": start_date,
        "fy_end_date": end_date,
    }

    frappe.logger("provisioning").info(
        f"Running setup_complete for {company_name} using COA: {coa}"
    )

    setup_complete(args)

    return frappe.get_doc("Company", company_name)


# ------------------------------------------------------------
# Chart of Accounts selection
# ------------------------------------------------------------

def pick_country_coa(country):
    """
    Pick the most appropriate COA for a country.

    Priority:
    1) Exact country-specific COA
    2) Standard with Numbers
    3) Standard
    """

    charts = get_charts_for_country(country, with_standard=False)

    frappe.logger("provisioning").info(
        f"Country-specific COAs for '{country}': {charts}"
    )

    if len(charts) == 1:
        return charts[0]

    for chart in charts:
        if country.lower() in chart.lower():
            return chart

    charts = get_charts_for_country(country, with_standard=True)
    if "Standard with Numbers" in charts:
        return "Standard with Numbers"

    return "Standard"

