import polars as pl

import rtflite as rtf


def test_nested_page_by_spanning_rows_long_text():
    """
    Test that multiple page_by columns create nested spanning rows with the full width
    of the table, which are one line like in r2rtf.
    """
    long_text = "Subgroup " * 10
    df = pl.DataFrame(
        {
            "Group1": ["G1"] * 20,
            "Group2": [long_text] * 10 + ["Other Subgroup"] * 10,
            "ID": [f"{i:03d}" for i in range(20)],
            "Value": ["Value"] * 20,
        }
    )
    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(nrow=11),
        rtf_body=rtf.RTFBody(page_by=["Group1", "Group2"]),
    )
    output = document.rtf_encode()

    width = f"\\cellx{round(document.rtf_page.col_width * 1440)}\n"
    label = output.index(long_text)
    row = output[output.rindex("\\trowd", 0, label) : label]
    assert row.count("\\cellx") == 1
    assert width in row

    # Like in r2rtf, there is space for the column header, the labels of the first
    # row, and labels that are repeated at the top of a page
    first_page = output.split("\\page{")[0]
    assert "{\\f0 005}" in first_page
    assert "{\\f0 006}" not in first_page


def test_nested_page_by_rtf_structure():
    """
    Test that nested page_by columns result in multiple spanning rows in the RTF output.
    """
    df = pl.DataFrame(
        {
            "Group1": ["G1", "G1"],
            "Group2": ["Sub1", "Sub2"],
            "ID": ["001", "002"],
            "Value": ["V1", "V2"],
        }
    )

    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(orientation="portrait"),
        rtf_body=rtf.RTFBody(
            page_by=["Group1", "Group2"],
            col_rel_width=[1, 1],
        ),
    )

    rtf_output = document.rtf_encode()

    # We expect:
    # 1. Spanning row for "G1"
    # 2. Spanning row for "Sub1"
    # 3. Data row for "001"
    # 4. Spanning row for "Sub2" (since it changes)
    # 5. Data row for "002"

    # Check for "G1"
    assert "G1" in rtf_output

    # Check for "Sub1"
    assert "Sub1" in rtf_output

    # Check for "Sub2"
    assert "Sub2" in rtf_output

    # Check that "G1" and "Sub1" are NOT joined
    assert "G1 | Sub1" not in rtf_output
    assert "G1, Sub1" not in rtf_output

    # Check order
    g1_index = rtf_output.find("G1")
    sub1_index = rtf_output.find("Sub1")
    assert g1_index < sub1_index

    # And "Sub1" before "001"
    val1_index = rtf_output.find("001")
    assert sub1_index < val1_index

    # And "Sub2" after "001" (new group)
    sub2_index = rtf_output.find("Sub2")
    assert val1_index < sub2_index

    # CRITICAL CHECK: "G1" should NOT be repeated before "Sub2"
    # because "G1" value didn't change.
    # We search for "G1" AFTER "001". It should NOT be found
    # (or at least not as a header).
    # Note: "G1" might appear in the first header, so we need to be careful.
    # We can check the count. "G1" should appear ONCE (for the first group).
    # Unless it's a new page, but here it's a small table.
    assert rtf_output.count("G1") == 1, (
        "Group1 header should not be repeated when value is unchanged"
    )
