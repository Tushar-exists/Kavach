import pytest

from kavach.pii import Vault, find, luhn_ok, verhoeff_ok

ALL = ["aadhaar", "pan", "phone", "email", "card"]
AADHAAR = "2345 6789 0124"  # made up; only the checksum is valid


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        (f"mera aadhaar {AADHAAR} hai", "aadhaar"),
        ("मेरा आधार २३४५ ६७८९ ०१२४ है", "aadhaar"),
        ("PAN is ABCPE1234F", "pan"),
        ("call +91 98765 43210", "phone"),
        ("call 9876543210", "phone"),
        ("write to asha.rao@example.co.in", "email"),
        ("card 4111 1111 1111 1111", "card"),
    ],
)
def test_finds(text, kind):
    assert [m.kind for m in find(text, ALL)] == [kind]


@pytest.mark.parametrize(
    "text",
    [
        "order 2345 6789 0123",
        "card 4111 1111 1111 1112",
        "OTP 482913",
        "ref 12345678901234567890",
        "Rs 5,00,000 by 12-05-2027",
    ],
)
def test_ignores_other_numbers(text):
    assert find(text, ALL) == []


def test_checksums():
    assert verhoeff_ok("2363")
    assert not verhoeff_ok("2364")
    assert luhn_ok("79927398713")


def test_same_value_gets_same_placeholder_and_comes_back():
    vault = Vault(ALL)
    masked = vault.mask("9876543210, again +91 98765 43210, other 9123456789")
    assert masked == "<PHONE_1>, again <PHONE_1>, other <PHONE_2>"
    assert vault.restore("Calling <PHONE_2>") == "Calling 9123456789"
