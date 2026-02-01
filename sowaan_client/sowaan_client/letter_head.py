import frappe  # type: ignore
import requests

import base64


def apply_branding(company, branding):
    if not branding or branding.get("create_letterhead") is False:
        return

    create_letterhead = branding.get("create_letterhead", False)
    letterhead_name = f"{company.abbr} Letterhead"

    logo_url = branding.get("logo_file_url")
    header_url = branding.get("header_file_url")
    footer_url = branding.get("footer_file_url")

    # 1️⃣ Upload files (idempotent)
    logo_file = (
        # fetch_and_attach_file("company_logo.png", logo_url, "Company", company.name)
        ensure_file("company_logo.png", logo_url, "Company", company.name)
        if logo_url else None
    )

    header_file = (
        ensure_file("letterhead_header.png", header_url, "Company", company.name)
        if header_url else None
    )

    footer_file = (
        ensure_file("letterhead_footer.png", footer_url, "Company", company.name)
        if footer_url else None
    )

    if not create_letterhead:
        frappe.logger("provisioning").info(
            "[BRANDING] Letterhead creation disabled by settings"
        )
        return
    
    # 2️⃣ Build HTML safely
    header_html = build_header_html(company, logo_file, header_file)
    footer_html = build_footer_html(company, footer_file)

    # 3️⃣ Create / update letterhead
    ensure_letterhead(company, letterhead_name, header_html, footer_html)

def fetch_and_attach_file(file_url, doctype, docname, filename):
    data = frappe.call(
        "sowaan_cloud.api.files.get_file_content",
        file_url=file_url,
    )

    content = base64.b64decode(data["content_b64"])

    file = frappe.get_doc({
        "doctype": "File",
        "file_name": filename,
        "content": content,
        "attached_to_doctype": doctype,
        "attached_to_name": docname,
        "is_private": data.get("is_private", 0),
    }).insert(ignore_permissions=True)

    return file.file_url

def ensure_file(file_name, file_url, doctype, docname):
    if not file_url:
        return None

    existing = frappe.get_value(
        "File",
        {
            "attached_to_doctype": doctype,
            "attached_to_name": docname,
            "file_name": file_name,
        },
        ["name", "file_url"],
        as_dict=True,
    )

    if existing:
        return existing.file_url

    resp = requests.get(file_url, timeout=15)
    resp.raise_for_status()

    file = frappe.get_doc({
        "doctype": "File",
        "file_name": file_name,
        "content": resp.content,
        "attached_to_doctype": doctype,
        "attached_to_name": docname,
        "is_private": 0,
    }).insert(ignore_permissions=True)

    return file.file_url

def build_header_html(company, logo_url=None, header_image_url=None):
    parts = ['<div style="width:100%; display:flex; align-items:center;">']

    if header_image_url:
        parts.append(
            f'<img src="{header_image_url}" style="width:100%; max-height:120px;">'
        )
    else:
        if logo_url:
            parts.append(
                f'<img src="{logo_url}" style="max-height:70px;">'
            )
        else:
            parts.append(f"<h3>{company.company_name}</h3>")

    parts.append("</div><hr>")
    return "".join(parts)

def build_footer_html(company, footer_image_url=None):
    if footer_image_url:
        return (
            f'<hr><div style="text-align:center;">'
            f'<img src="{footer_image_url}" style="width:100%; max-height:80px;">'
            f'</div>'
        )

    return (
        f"<hr><div style='font-size:9px; text-align:center;'>"
        f"{company.company_name}"
        f"</div>"
    )

def ensure_letterhead(company, name, header_html, footer_html):
    if frappe.db.exists("Letter Head", name):
        lh = frappe.get_doc("Letter Head", name)
    else:
        lh = frappe.get_doc({
            "doctype": "Letter Head",
            "letter_head_name": name,
        })

    lh.content = header_html
    lh.footer = footer_html or ""
    lh.is_default = 1
    lh.save(ignore_permissions=True)

    frappe.db.set_value(
        "Company",
        company.name,
        "default_letter_head",
        name,
    )
