import frappe

# ------------------------------------------------------------
# Warehouses
# ------------------------------------------------------------

def ensure_warehouse_types():
    required_types = [
        "Stores",
        "Work In Progress",
        "Finished Goods",
        "Transit",
    ]

    for wt in required_types:
        if not frappe.db.exists("Warehouse Type", wt):
            frappe.get_doc({
                "doctype": "Warehouse Type",
                "name": wt,
                "warehouse_type_name": wt,
            }).insert(ignore_permissions=True)

