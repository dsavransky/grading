"""Command-line tools for managing Qualtrics surveys.

Provides the ``surveytools`` console script, which can schedule reminder
distributions for every existing distribution of a named Qualtrics survey.

Example:
    Schedule two reminders for all distributions of survey "HW1 Self-Grading"::

        surveytools "HW1 Self-Grading" -s "HW1 Self-Grading" \\
            -r "2026-12-05 09:00:00,2026-12-06 09:00:00" \\
            -d "December 7" -m "HW1 Self-Grading"

"""

import argparse
import sys
from datetime import datetime

from cornellGrading.cornellQualtrics import cornellQualtrics


def main():
    """Parse command-line arguments and run the requested survey actions.

    Returns:
        None

    """
    parser = argparse.ArgumentParser(
        description="Qualtrics survey tools: schedule reminder distributions."
    )
    parser.add_argument("surveyName", type=str, help="Exact Qualtrics survey name.")
    parser.add_argument(
        "-l",
        "--libraryId",
        type=str,
        default=None,
        help="Qualtrics library id. Defaults to the user's personal library.",
    )
    parser.add_argument(
        "-d",
        "--duedate",
        type=str,
        default=None,
        help="Due date string for the reminder message. Requires -m.",
    )
    parser.add_argument(
        "-s",
        "--subject",
        type=str,
        default=None,
        help="Reminder email subject. Required with -r.",
    )
    parser.add_argument(
        "-m",
        "--message",
        type=str,
        default=None,
        help="Reminder message description (e.g., assignment name).",
    )
    parser.add_argument(
        "-f",
        "--from",
        dest="fromName",
        type=str,
        default="A Survey Robot",
        help='Sender display name. Defaults to "A Survey Robot".',
    )
    parser.add_argument(
        "-t",
        "--replyto",
        type=str,
        default="no-reply@cornell.edu",
        help="Reply-to email address. Defaults to no-reply@cornell.edu.",
    )
    parser.add_argument(
        "-r",
        "--reminders",
        type=str,
        default=None,
        help=(
            'Comma-separated reminder datetimes in format "YYYY-MM-DD hh:mm:ss" '
            "(US/Eastern). Requires -s."
        ),
    )
    args = parser.parse_args()

    # validate inputs before connecting to Qualtrics
    if args.reminders is not None and args.subject is None:
        parser.error("-s/--subject must be set when -r/--reminders is set.")
    if args.duedate is not None and args.message is None:
        parser.error("-m/--message must be set when -d/--duedate is set.")

    reminderdates = None
    if args.reminders is not None:
        datefmt = "%Y-%m-%d %H:%M:%S"
        entries = [entry.strip() for entry in args.reminders.split(",")]
        parsed = []
        malformed = []
        for entry in entries:
            try:
                parsed.append((datetime.strptime(entry, datefmt), entry))
            except ValueError:
                malformed.append(entry)
        if malformed:
            parser.error(
                "Malformed reminder datetime(s) (expected YYYY-MM-DD hh:mm:ss): "
                + ", ".join(f'"{entry}"' for entry in malformed)
            )
        reminderdates = [entry for _, entry in sorted(parsed)]

    c = cornellQualtrics()
    libraryId = args.libraryId if args.libraryId is not None else c.libraryId

    if reminderdates is not None:
        surveyId = c.getSurveyId(args.surveyName)
        distributionIds = c.getSurveyDistributions(surveyId)
        if not distributionIds:
            print(f"No distributions found for survey {args.surveyName}.")
            sys.exit(0)

        if args.duedate is not None:
            remindmsgid = c.gen_reminder(args.message, libraryId, duedate=args.duedate)
        else:
            remindmsgid = c.gen_reminder(
                "Generic Reminder Message", libraryId, duedate=None
            )

        for distributionId in distributionIds:
            c.gen_reminders(
                reminderdates,
                distributionId,
                libraryId,
                remindmsgid,
                args.subject,
                replyTo=args.replyto,
                fromName=args.fromName,
            )


if __name__ == "__main__":
    main()
