"""Apps whose page talks to the database, as AI app builders write them."""

import pytest

from kavach.launch import _around
from kavach.policy import Policy
from kavach.scan import read_project, scan

PAGE = {"src/db.ts": "import { createClient } from '@supabase/supabase-js'"}
MAKE = "create table public.users (id uuid, email text);\n"
LOCK = 'alter table "public"."users" enable row level security;\n'
OWN = "create policy a on users for all using (auth.uid() = id);\n"
KEY = "const k = process.env.NEXT_PUBLIC_"


def found(files):
    rules = ("KV-SCAN-50", "KV-SCAN-51")
    return [
        (f.rule[-2:], f.line) for f in scan(files, Policy(name="t")).findings if f.rule in rules
    ]


@pytest.mark.parametrize(
    "files, expected",
    [
        ({**PAGE, "m/1.sql": "-- users\n" + MAKE}, [("50", 2)]),
        ({**PAGE, "m/1.sql": MAKE + "-- " + LOCK}, [("50", 1)]),
        ({**PAGE, "m/1.sql": MAKE + LOCK + "create policy a on users using (true);"}, [("50", 3)]),
        ({"supabase/migrations/1.sql": MAKE}, [("50", 1)]),
        ({"firestore.rules": "// all\nallow read, write: if true;"}, [("50", 2)]),
        ({"a.tsx": KEY + "SUPABASE_SERVICE_ROLE_KEY"}, [("51", 1)]),
        ({"a.tsx": KEY + "OPENAI_API_KEY"}, [("51", 1)]),
        ({"a.ts": "new OpenAI({ apiKey, dangerouslyAllowBrowser: true })"}, [("51", 1)]),
    ],
)
def test_an_open_door_is_found(files, expected):
    assert found(files) == expected


@pytest.mark.parametrize(
    "files",
    [
        {**PAGE, "m/1.sql": MAKE, "m/2.sql": LOCK + OWN},
        {**PAGE, "m/1.sql": MAKE + LOCK + "create policy a on users for select using (true);"},
        {**PAGE, "m/1.sql": MAKE + LOCK + "create policy a on users to service_role using (true);"},
        {**PAGE, "m/1.sql": "create table private.jobs (id int);"},
        {**PAGE, "m/1.sql": MAKE + "drop table users;"},
        {"db/1.sql": MAKE},  # a server's own database
        {"firestore.rules": "allow read;\nallow write: if request.auth.uid == userId;"},
        {"a.tsx": KEY + "SUPABASE_ANON_KEY"},
        {"a.tsx": KEY + "OPENAI_MODEL"},
        {".env.example": "NEXT_PUBLIC_OPENAI_API_KEY="},
    ],
)
def test_a_closed_one_is_not(files):
    assert not found(files)


def test_kavach_run_warns_about_it(tmp_path):
    (tmp_path / "supabase").mkdir()
    (tmp_path / "supabase" / "1.sql").write_text(MAKE)
    assert "supabase/1.sql" in read_project(tmp_path)
    said = _around(tmp_path)
    assert said[0] == "Fix this first. supabase/1.sql:1: The table users has no row level security"
    assert "kavach scan" in said[1]
