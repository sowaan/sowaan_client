import frappe
from frappe.utils import validate_email_address


# ------------------------------------------------------------
# Users
# ------------------------------------------------------------

def ensure_default_business_user(company, package, email=None, user_password=None):
    user_email = get_user_email(company, email)

    if frappe.db.exists("User", user_email):
        user = frappe.get_doc("User", user_email)
    else:
        user = frappe.get_doc({
            "doctype": "User",
            "email": user_email,
            "first_name": "Operations",
            "last_name": "User",
            "enabled": 1,
            "send_welcome_email": 0,
            "new_password": user_password,
        }).insert(ignore_permissions=True)

    assign_roles(user, package)
    assign_module_profile(user, package)
    set_user_defaults(user, company)
    restrict_user_to_company(user, company)

    user.save(ignore_permissions=True)
    return user



def get_user_email(company, provided_email=None):
    if provided_email:
        try:
            validate_email_address(provided_email.strip().lower(), throw=True)
            return provided_email.strip().lower()
        except Exception:
            pass

    return f"ops@{company.abbr.lower()}.local"


def assign_roles(user, package):
    from sowaan_client.constants.packages import PACKAGE_FEATURES

    config = PACKAGE_FEATURES.get(package)
    if not config:
        frappe.throw(f"Invalid package: {package}")

    roles = config.get("roles", [])

    existing = {r.role for r in user.roles}
    for role in roles:
        if role not in existing:
            user.append("roles", {"role": role})


def set_user_defaults(user, company):
    frappe.defaults.set_user_default("company", company.name, user=user.name)


def restrict_user_to_company(user, company):
    if frappe.db.exists(
        "User Permission",
        {"user": user.name, "allow": "Company", "for_value": company.name},
    ):
        return

    frappe.get_doc({
        "doctype": "User Permission",
        "user": user.name,
        "allow": "Company",
        "for_value": company.name,
        "apply_to_all_doctypes": 1,
    }).insert(ignore_permissions=True)

#--------------------------------------------------------------------------
# MODULE PROFILES
#--------------------------------------------------------------------------
def ensure_module_profile(package):
    from sowaan_client.constants.packages import PACKAGE_FEATURES

    config = PACKAGE_FEATURES.get(package)
    if not config:
        frappe.throw(f"Invalid package: {package}")

    profile_name = f"{package}_PROFILE"

    if frappe.db.exists("Module Profile", profile_name):
        return profile_name

    allowed_modules = set(config.get("modules", []))

    SYSTEM_MODULES = {
        "Setup",
        # "Core",
        # "Desk",
        # "Email",
        # "Workflow",
        # "Custom",
        # "Integrations",
    }

    doc = frappe.get_doc({
        "doctype": "Module Profile",
        "module_profile_name": profile_name,
    })

    all_modules = frappe.get_all("Module Def", pluck="module_name")

    for module in all_modules:
        if module in SYSTEM_MODULES:
            continue

        if module not in allowed_modules:
            doc.append("block_modules", {
                "module": module
            })

    doc.insert(ignore_permissions=True)
    return profile_name


def assign_module_profile(user, package):
    profile = ensure_module_profile(package)

    user.module_profile = profile
    user.save(ignore_permissions=True)
