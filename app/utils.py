def validate_tenant_input(tenant_input: str) -> bool:
    """Return True if input is non-empty and alphanumeric."""
    if not tenant_input:
        return False
    return tenant_input.isalnum()
