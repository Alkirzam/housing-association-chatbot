import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import validate_tenancy, register_tenant, report_issue, get_all_reports

def test_validate_tenancy():
    valid_tenancy = "123456"
    result = validate_tenancy(valid_tenancy)
    assert isinstance(result, bool), "validate_tenancy should return a boolean."

def test_register_tenant():
    tenant_info = {
        "tenancy_number": "T999",
        "name": "John Doe",
        "address": "123 Main St",
        "postcode": "12345",
        "phone": "1234567890",
        "email": "john@example.com"
    }
    # Assume register_tenant returns a tuple: (success_flag, message)
    success, message = register_tenant(tenant_info)
    assert isinstance(success, bool), "The success flag should be a boolean."
    assert isinstance(message, str), "The message should be a string."

def test_report_issue():
    tenancy = "T123"
    description = "Leaking faucet"
    photos = ["/path/to/photo.jpg"]
    # Assume report_issue returns (success_flag, issue_id)
    success, issue_id = report_issue(tenancy, description, photos)
    assert isinstance(success, bool), "report_issue should return a boolean for success."
    if success:
        # Accept issue_id as either a string or an integer.
        assert isinstance(issue_id, (str, int)), "Issue ID should be a string or an integer when report is successful."

def test_get_all_reports():
    tenancy = "T123"
    reports = get_all_reports(tenancy)
    assert isinstance(reports, list), "get_all_reports should return a list."
