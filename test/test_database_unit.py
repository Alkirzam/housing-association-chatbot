import sys
import os
# Prepend the project root directory so that the app package is found.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import init_db, register_tenant, get_tenant_records, report_issue

def test_get_tenant_records_valid():
    # Initialize the database (creates tables if needed)
    init_db()
    # Create a tenant record (if not already there)
    tenant_info = {
        "tenancy_number": "TNT001",
        "name": "Test Tenant",
        "address": "123 Test Street",
        "postcode": "00000",
        "phone": "1234567890",
        "email": "test@example.com"
    }
    # Note: If the tenant already exists, register_tenant may return an error,
    # but for our test we assume that TNT001 will be present.
    register_tenant(tenant_info)
    
    # Retrieve tenant records
    records = get_tenant_records("TNT001")
    assert records is not None, "Expected tenant records for TNT001 but got None"
    tenant = records.get("tenant")
    assert tenant is not None, "Tenant data not found in records"
    assert tenant["tenancy_number"] == "TNT001", "Tenant tenancy_number should be TNT001"

def test_report_issue_success():
    # Initialize database and ensure tenant exists
    init_db()
    tenant_info = {
        "tenancy_number": "TNT001",
        "name": "Test Tenant",
        "address": "123 Test Street",
        "postcode": "00000",
        "phone": "1234567890",
        "email": "test@example.com"
    }
    register_tenant(tenant_info)
    
    # Report an issue for tenant TNT001.
    success, issue_id = report_issue("TNT001", "Leaky faucet", ["/path/to/photo.jpg"])
    assert success is True, "report_issue should return True on success"
    # issue_id might be a string or integer.
    assert isinstance(issue_id, (str, int)), f"Issue ID expected to be a str or int, got {type(issue_id)}"
