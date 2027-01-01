from mcp_gateway import catalog


def test_every_endpoint_is_read_only_and_under_external_api():
    for kind in catalog.APPS.values():
        for ep in kind.endpoints:
            assert ep.path.startswith("/external/api/")
            assert ep.method in ("GET", "POST")
            if ep.method == "POST":
                # Only the two search endpoints take a body; both change nothing.
                assert ep.capability in (catalog.ZONE_QUERY, catalog.LOG_USAGE)


def test_routing_table_matches_the_apps():
    assert catalog.apps_with(catalog.EXECUTIVE_SUMMARY) == [
        "4tlog",
        "4thealth-plus",
        "chkhealth",
        "f5health",
    ]
    assert catalog.apps_with(catalog.ZONE_QUERY) == ["4thealth", "4thealth-plus"]
    assert catalog.apps_with(catalog.LOG_USAGE) == ["4tlog"]
    assert catalog.endpoint("4thealth", catalog.EXECUTIVE_SUMMARY) is None
    assert catalog.endpoint("nope", catalog.EXECUTIVE_SUMMARY) is None
