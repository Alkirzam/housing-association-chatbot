import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.utils import validate_tenant_input

def test_validate_tenant_input_valid():
    assert validate_tenant_input("TNT123") is True

def test_validate_tenant_input_invalid_empty():
    assert validate_tenant_input("") is False

def test_validate_tenant_input_invalid_non_alnum():
    assert validate_tenant_input("TNT123-abc") is False
