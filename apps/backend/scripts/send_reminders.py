"""Preview or send due in-app reminders using a server-only Supabase key."""

import argparse
import json

from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError, supabase_error
from apps.backend.app.services.supabase import SupabaseGateway


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--send",
        action="store_true",
        help="Create in-app notifications; default is a read-only preview.",
    )
    parser.add_argument(
        "--limit", type=int, default=500, choices=range(1, 501), metavar="1-500"
    )
    args = parser.parse_args(argv)
    try:
        with SupabaseGateway(Settings.load()).client(admin=True) as client:
            result = (
                client.rpc(
                    "send_business_reminders",
                    {"p_send": args.send, "p_limit": args.limit},
                )
                .execute()
                .data
            )
        print(json.dumps(result, ensure_ascii=True))
        return 0
    except Exception as error:  # noqa: BLE001 - Do not expose SDK credentials/errors in worker logs.
        safe = (
            error
            if isinstance(error, AppError)
            else supabase_error(error, migration="014_business_completion.sql")
        )
        print(safe.message)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
