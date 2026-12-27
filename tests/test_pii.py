import time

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


R = "7hQ2mZt9LrXw4KpV8sNb3YcD6fGj1TaE"


@pytest.mark.parametrize(
    ("before", "secret", "after"),
    [
        # Keys with a format of their own, in two pieces so that scanners don't report them
        ("", "sk-proj-" + R, ""),
        ("", "sk" + "_live_" + R[:24], ""),
        ("", "xoxb" + "-1234567890-" + R, ""),
        ("", "glpat" + "-" + R[:20], ""),
        ("", "ghs_" + "a1B2" * 9, ""),
        ("", "npm_" + "a1B2" * 9, ""),
        ("", "dop" + "_v1_" + R + R, ""),
        ("", "https://hooks.slack.com" + "/services/T0000/B0000/" + R[:24], ""),
        ("Bearer ", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abcdefghijk123", ""),
        ("Authorization: Bearer ", "abcdef1234567890abcdef12", ""),
        # A password inside an address
        ("DATABASE_URL=postgres://app:", "hunter2pw", "@db.example.com/app"),
        ("redis://:", "s3cretpw", "@h:6379"),
        ("amqp://admin:", "admin", "@rabbitmq:5672"),
        # The name beside it gives it away
        ('aws_secret_access_key = "', "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", '"'),
        ("export DB_PASSWORD=", "correct-horse", "\n"),
        ('DB_PASSWORD="', "my pass phrase", '"'),
        ("DB_PASS='", "p$ss(w)rd;1", "'"),
        ("     3\tAPI_KEY=", "abcd1234efgh", "\n"),
        ("     3→  password: ", "hunter2pw9", "\n"),
        ("password: ", "hunter2pw9", "  # prod"),
        ('  "password": "', "hunter2pw", '",'),
        ("apiKey: '", "abcd1234efgh", "',"),
        ("db.password=", "hunter2pw9", ""),
    ],
)
def test_hides_only_the_secret_part(before, secret, after):
    vault = Vault(["secret", "email"])
    assert vault.mask(before + secret + after) == f"{before}<SECRET_1>{after}"
    assert vault.restore("<SECRET_1>") == secret


@pytest.mark.parametrize(
    "text",
    [
        'class="sk-loading-indicator-container-wide"',
        "sk-circle-fade-dot-12-animation-delay",
        "MAX_TOKENS=4096",
        "TOKEN_URL=https://a.example/12345678",
        "API_KEY=os.environ['X1234567']",
        "API_KEY=${KEY_12345678}",
        "API_KEY = settings.key1234",
        "password: ${{ secrets.DB1 }}",
        "token: Uint8Array",
        "password: str",
        '"password": "Your password"',
        "tokenType: 'Bearer12345'",
        "https://a.example:8080/x@1",
        "git@github.com:a/b",
        "postgres://postgres:postgres@localhost:5432/app",
    ],
)
def test_ordinary_code_is_not_a_secret(text):
    assert Vault(["secret"]).mask(text) == text


@pytest.mark.parametrize(
    "piece", ["A", "API_", "PASSWORD=", "password: ", "a://b:c", "eyJa", "sk-", "a+", "\n", " "]
)
def test_long_text_cannot_stall_it(piece):
    start = time.perf_counter()
    find((piece * 100_000)[:100_000], ["secret", *ALL])
    assert time.perf_counter() - start < 3


@pytest.mark.parametrize("line", ["SUPABASE_KEY=eyabc123def456", "AZURE_KEY=9f8e7d6c5b4a39281706"])
def test_any_key_in_an_env_file_is_hidden(line):
    assert line.split("=")[1] not in Vault(["secret"]).mask(line)


@pytest.mark.parametrize("line", ["SORT_KEY=created_at", "FOREIGN_KEY=user_name"])
def test_a_key_that_is_only_a_name_stays(line):
    assert Vault(["secret"]).mask(line) == line


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Your OTP is 482913. Don't share it.", "482913"),
        ("482 913 is your verification code", "482 913"),
        ("mera OTP 4821 hai", "4821"),
        ("मेरा ओटीपी ४८२९१३ है", "४८२९१३"),
        ("আমার ওটিপি 482913", "482913"),
        ("என் ஓடிபி 482913", "482913"),
        ("నా ఓటీపీ 482913", "482913"),
        ("CVV: 123", "123"),
        ("my UPI PIN is 4821", "4821"),
    ],
)
def test_one_time_codes_are_found_in_indian_languages(text, code):
    assert [text[m.start : m.end] for m in find(text, ["otp"])] == [code]


@pytest.mark.parametrize(
    "text",
    [
        "My PIN code is 560001",
        "The OTP is valid for 10 minutes",
        "The OTP is valid for 100 seconds",
        "I never got an OTP. My order is 482913",
        "Pay 4821 rupees without an OTP",
        "otp = pyotp.TOTP(key).now()",
        "GST rose in 2026",
    ],
)
def test_other_numbers_are_not_one_time_codes(text):
    assert find(text, ["otp"]) == []


@pytest.mark.parametrize(
    "text, value, kind",
    [
        ("मेरा MPIN एक दो शून्य तीन है", "एक दो शून्य तीन", "otp"),
        ("OTP is nine three nine four, please", "nine three nine four", "otp"),
        ("CVV ૭૪૩", "૭૪૩", "otp"),
        ("society ka gate code 4391 hai", "4391", "otp"),
        ("நெட் கடவுச்சொல்: GangaMonsoon$72", "GangaMonsoon$72", "secret"),
        ("password is capital D i y a hash 5 8 9", "capital D i y a hash 5 8 9", "secret"),
        ("Open https://a.example/reset?token=LRBn0R65WIbG0up3u0BS now", "https://", "secret"),
    ],
)
def test_codes_that_people_say_or_type(text, value, kind):
    (found,) = find(text, ["otp", "secret"])
    assert found.kind == kind and text[found.start : found.end].startswith(value)


def test_a_corrected_code_is_hidden_as_well():
    found = find("PIN 4821... no sorry, 4812", ["otp"])
    assert [(m.start, m.end) for m in found] == [(4, 8), (22, 26)]


@pytest.mark.parametrize(
    "text",
    [
        "const password = document.getElementById('login-password').value;",
        "password: process.env.DB_PASSWORD, host: process.env.DB_HOST2",
        '<input type="password" className="w-full p-2" />',
        "Use OTP. Order number 482913 is on its way",
        "पिनकोड 582791 के पते पर",
        "Your password must have 8 letters",
        "The door code is broken since 2019-04-01",
    ],
)
def test_code_and_ordinary_talk_are_left_alone(text):
    assert find(text, ["otp", "secret"]) == []


@pytest.mark.parametrize(
    "piece", ["https://a?", "otp ", "pin 4821 sorry ", "password a b ", "pin - "]
)
def test_a_long_text_takes_little_time(piece):
    start = time.perf_counter()
    find(piece * (100_000 // len(piece)), ["otp", "secret"])
    assert time.perf_counter() - start < 5


def _shared():
    import json
    from pathlib import Path

    file = Path(__file__).with_name("private.json")
    return json.loads(file.read_text("utf-8"))["cases"]


@pytest.mark.parametrize(("text", "kinds"), _shared())
def test_python_and_the_browser_extension_agree(text, kinds):
    every = ("secret", "aadhaar", "pan", "phone", "email", "card", "ssn", "iban")
    assert list(dict.fromkeys(m.kind for m in find(text, every))) == kinds
