import frappe

# ============================================================
# DEFAULT TAXES
# ============================================================

def has_default_taxes(company):
    return (
        frappe.db.exists(
            "Sales Taxes and Charges Template",
            {"company": company.name},
        )
        or frappe.db.exists(
            "Purchase Taxes and Charges Template",
            {"company": company.name},
        )
    )


def ensure_default_taxes(company, country):
    """
    Ensure country-specific taxes exist.
    ERPNext-first, custom fallback second.
    """

    # 1️⃣ Let ERPNext win if taxes already exist
    if has_default_taxes(company):
        return

    profile = get_country_tax_profile(country)
    if not profile:
        return

    tax_account = ensure_tax_account(company, profile)

    ensure_tax_template(
        company,
        profile,
        tax_account,
        "Sales Taxes and Charges Template",
    )

    ensure_tax_template(
        company,
        profile,
        tax_account,
        "Purchase Taxes and Charges Template",
    )


def ensure_tax_account(company, profile):
    """Create tax account if missing."""

    existing = frappe.db.get_value(
        "Account",
        {
            "company": company.name,
            "account_name": profile["account_name"],
        },
        "name",
    )

    if existing:
        return frappe.get_doc("Account", existing)

    parent_account = frappe.db.get_value(
        "Account",
        {
            "company": company.name,
            "account_type": "Tax",
            "is_group": 1,
        },
        "name",
    )

    if not parent_account:
        parent_account = frappe.db.get_value(
            "Account",
            {"company": company.name, "is_group": 1},
            "name",
        )

    return frappe.get_doc({
        "doctype": "Account",
        "account_name": profile["account_name"],
        "company": company.name,
        "parent_account": parent_account,
        "account_type": profile["account_type"],
        "is_group": 0,
    }).insert(ignore_permissions=True)


def ensure_tax_template(company, profile, tax_account, doctype):
    """Create Sales/Purchase Tax Template if missing."""

    name = f"{profile['tax_name']} - {company.abbr}"

    if frappe.db.exists(doctype, name):
        return

    frappe.get_doc({
        "doctype": doctype,
        "title": profile["tax_name"],
        "company": company.name,
        "is_default": 1,
        "taxes": [{
            "charge_type": "On Net Total",
            "account_head": tax_account.name,
            "rate": profile["rate"],
            "description": profile["tax_name"],
        }],
    }).insert(ignore_permissions=True)


def get_country_tax_profile(country):
    """Single source of truth for tax profile."""

    profiles = {
        "Saudi Arabia": {
            "rate": 15,
            "tax_name": "VAT 15%",
            "account_name": "VAT 15%",
            "account_type": "Tax",
        },
    }

    return profiles.get(country)

# ============================================================
# TAX CATEGORIES
# ============================================================

def get_country_tax_categories(country):
    return {
        "Saudi Arabia": [
            {"name": "Standard VAT", "rate": 15, "default": 1},
            {"name": "Zero Rated", "rate": 0, "default": 0},
            {"name": "Exempt", "rate": 0, "default": 0},
        ],
    }.get(country, [])


def ensure_tax_category(company, category):
    name = f"{category['name']} - {company.abbr}"

    if frappe.db.exists("Tax Category", name):
        return frappe.get_doc("Tax Category", name)

    return frappe.get_doc({
        "doctype": "Tax Category",
        "title": category["name"],
        "company": company.name,
        "is_default": category["default"],
    }).insert(ignore_permissions=True)


def template_has_rate(template_name, rate, child_doctype):
    taxes = frappe.get_all(
        child_doctype,
        filters={"parent": template_name},
        fields=["rate"],
    )
    return any(float(t.rate) == float(rate) for t in taxes)


def ensure_tax_categories(company, country):
    categories = get_country_tax_categories(country)
    if not categories:
        return

    sales_templates = frappe.get_all(
        "Sales Taxes and Charges Template",
        filters={"company": company.name},
        fields=["name"],
    )

    purchase_templates = frappe.get_all(
        "Purchase Taxes and Charges Template",
        filters={"company": company.name},
        fields=["name"],
    )

    for cat in categories:
        tax_category = ensure_tax_category(company, cat)

        for st in sales_templates:
            if template_has_rate(st.name, cat["rate"], "Sales Taxes and Charges"):
                frappe.db.set_value(
                    "Sales Taxes and Charges Template",
                    st.name,
                    "tax_category",
                    tax_category.name,
                )

        for pt in purchase_templates:
            if template_has_rate(pt.name, cat["rate"], "Purchase Taxes and Charges"):
                frappe.db.set_value(
                    "Purchase Taxes and Charges Template",
                    pt.name,
                    "tax_category",
                    tax_category.name,
                )

# ============================================================
# ITEM TAX TEMPLATES
# ============================================================

def ensure_item_tax_template(company, profile):
    """Create Item Tax Template for VAT."""

    name = f"{profile['tax_name']} - {company.abbr}"

    if frappe.db.exists("Item Tax Template", name):
        return

    tax_account = frappe.db.get_value(
        "Account",
        {
            "company": company.name,
            "account_name": profile["account_name"],
        },
        "name",
    )

    if not tax_account:
        return

    frappe.get_doc({
        "doctype": "Item Tax Template",
        "name": name,
        "company": company.name,
        "taxes": [{
            "tax_type": tax_account,
            "tax_rate": profile["rate"],
        }],
    }).insert(ignore_permissions=True)


def ensure_item_tax_templates(company, country):
    profile = get_country_tax_profile(country)
    if profile:
        ensure_item_tax_template(company, profile)
